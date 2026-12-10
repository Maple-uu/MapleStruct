"""Controlled egress for research tools (Phase 03.2): a local filtering forward proxy enforced at connect time.

Why a proxy: URL/hostname checks (url_policy) cannot see what the network stack actually connects to — redirects,
sub-resources, WebSockets, service workers, DNS answers that change between check and connect (rebinding). Every
outbound connection of a research run (the browser and Python's own fetches) therefore goes through this guard:

  client ──CONNECT host:443──▶ guard: policy(host, port) → resolve ONCE → every address public? → connect to that
                                       checked address (pinned) → blind TCP relay (TLS stays end-to-end, the client
                                       verifies the server certificate; the guard never terminates TLS)

* Fail-closed: any parse error, resolver error, policy miss, limit or upstream error → 403/502 and close. There is no
  fallback path; callers refuse to run when the guard cannot start.
* Production policy: https/wss only (CONNECT to port 443); plain http, ws and other ports are denied.
* Addresses: IPv4/IPv6 must be globally routable (`ipaddress.is_global`), not multicast, and any IPv4 embedded in IPv6
  (mapped, 6to4, Teredo, NAT64 64:ff9b::/96 and /48) is checked as IPv4. Names like localhost/*.internal are refused
  before resolution.
* Each request is one connection: plain-http requests are forwarded with `Connection: close`, so a kept-alive client
  cannot reuse an approved socket for another host (all bytes go to the one checked address anyway).
* Browser side (tools/js/capture.mjs): `--proxy-server=<guard>` with `<-loopback>` (loopback is NOT bypassed),
  `--host-resolver-rules=MAP * ~NOTFOUND` (the browser cannot resolve names itself, so anything that tried to bypass
  the proxy fails DNS), QUIC disabled, WebRTC restricted to proxied transports, renderer sandbox on.

Built on the standard library only (asyncio + ipaddress + socket). Test seams: `resolver` and `connector` can be
replaced, so the isolation tests run against synthetic local servers without touching real private networks.
"""
from __future__ import annotations

import asyncio
import http.client
import ipaddress
import json
import socket
import ssl
import threading
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from .url_policy import BLOCKED_HOSTS, check_url

NAT64 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))


def address_problem(ip) -> str | None:
    """Why an address must not be contacted (None = public). Embedded IPv4 is unwrapped and checked."""
    ip = ipaddress.ip_address(ip)
    if ip.version == 6:
        emb = ip.ipv4_mapped or ip.sixtofour
        if ip.teredo:
            for part in ip.teredo:
                if (why := address_problem(part)):
                    return f"teredo-embedded {part}: {why}"
            return "teredo tunnel address"
        if any(ip in n for n in NAT64):
            emb = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if emb is not None:
            why = address_problem(emb)
            return f"embedded {emb}: {why}" if why else None
        if ip.scope_id:
            return "scoped IPv6 address"
    if ip.is_multicast:
        return "multicast"
    if ip.is_loopback:
        return "loopback"
    if ip.is_link_local:
        return "link-local"
    if ip.is_unspecified:
        return "unspecified"
    if ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10"):
        return "carrier-grade NAT"
    if not ip.is_global:
        return "not globally routable (private/reserved/documentation)"
    return None


def name_problem(host: str) -> str | None:
    h = host.rstrip(".").lower()
    if not h or len(h) > 253:
        return "bad host"
    if h in BLOCKED_HOSTS or h.endswith((".localhost", ".local", ".internal", ".home.arpa", ".lan")):
        return f"blocked name {h}"
    if h.replace(".", "").isdigit() or h.startswith("0x") or any(c in h for c in "%/\\@ "):
        return "encoded or malformed host"
    return None


@dataclass
class Policy:
    """What the guard may connect to. `schemes` maps scheme → allowed ports (CONNECT counts as https)."""
    schemes: dict = field(default_factory=lambda: {"https": {443}})
    allow_domains: set | None = None
    max_connections: int = 4000
    max_concurrent: int = 32
    max_bytes: int = 400_000_000
    idle_timeout: float = 30.0
    connect_timeout: float = 15.0

    def check(self, scheme: str, host: str, port: int) -> str | None:
        try:
            ipaddress.ip_address(host)
            literal = True
        except ValueError:
            literal = False
        if not literal and (why := name_problem(host)):
            return why
        if scheme not in self.schemes:
            return f"scheme {scheme} not allowed"
        if port not in self.schemes[scheme]:
            return f"port {port} not allowed for {scheme}"
        if self.allow_domains is not None and not literal and not any(
                host == d or host.endswith("." + d) for d in self.allow_domains):
            return f"host {host} not in allowlist"
        return None


def system_resolver(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(i[4][0] for i in infos))


async def system_connector(ip: str, port: int, timeout: float):
    return await asyncio.wait_for(asyncio.open_connection(ip, port), timeout)


class Guard:
    """Run with `with Guard() as g:`; `g.url` is the proxy URL, `g.events` the decision log."""

    def __init__(self, policy: Policy | None = None, resolver=system_resolver, connector=system_connector):
        self.policy = policy or Policy()
        self.resolver, self.connector = resolver, connector
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._bytes = 0
        self._count = 0
        self._loop = None
        self._server = None
        self._thread = None
        self._sem = None
        self.host, self.port = "127.0.0.1", None

    # -- lifecycle -------------------------------------------------------------------------------------------------
    def start(self) -> "Guard":
        ready, err = threading.Event(), []

        def run():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._sem = asyncio.Semaphore(self.policy.max_concurrent)
            try:
                self._server = self._loop.run_until_complete(asyncio.start_server(self._handle, self.host, 0))
                self.port = self._server.sockets[0].getsockname()[1]
            except Exception as e:  # noqa: BLE001 — reported to the caller, who must not proceed
                err.append(e)
                self._loop.close()
                ready.set()
                return
            ready.set()
            try:
                self._loop.run_forever()
            finally:
                self._loop.close()

        self._thread = threading.Thread(target=run, name="ade-netguard", daemon=True)
        self._thread.start()
        if not ready.wait(10) or err or not self.port:
            raise RuntimeError(f"network guard failed to start: {err[0] if err else 'timeout'}")
        return self

    def stop(self) -> None:
        if self._loop and self._server:
            async def close():
                self._server.close()
                await self._server.wait_closed()
            try:
                asyncio.run_coroutine_threadsafe(close(), self._loop).result(5)
            except Exception:  # noqa: BLE001
                pass
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(5)

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def summary(self) -> dict:
        ev = list(self.events)
        return {"connections": len(ev), "allowed": sum(e["decision"] == "allow" for e in ev),
                "denied": sum(e["decision"] == "deny" for e in ev), "bytes": self._bytes,
                "allowedHosts": sorted({e["host"] for e in ev if e["decision"] == "allow"}),
                "deniedSamples": [e for e in ev if e["decision"] == "deny"][:20]}

    # -- decisions -------------------------------------------------------------------------------------------------
    def _log(self, **e) -> dict:
        e["t"] = round(time.time(), 3)
        with self._lock:
            self.events.append(e)
        return e

    def decide(self, scheme: str, host: str, port: int) -> tuple[str | None, str]:
        """→ (pinned address or None, reason). Resolves at most once; all answers must be public."""
        host = host.strip("[]").rstrip(".").lower()
        with self._lock:
            self._count += 1
            over = self._count > self.policy.max_connections
        if over:
            return None, "connection budget exhausted"
        if _is_ip(host):   # literal address: report the address problem first (more informative than the port)
            try:
                bad = address_problem(host)
            except ValueError:
                bad = "unparseable address"
            if bad:
                return None, f"{host}: {bad}"
        if (why := self.policy.check(scheme, host, port)):
            return None, why
        try:
            addrs = [host] if _is_ip(host) else self.resolver(host, port)
        except Exception as e:  # noqa: BLE001
            return None, f"resolve failed: {type(e).__name__}"
        if not addrs:
            return None, "no addresses"
        for a in addrs:
            try:
                why = address_problem(a)
            except ValueError:
                why = "unparseable address"
            if why:
                return None, f"{a}: {why}"
        return addrs[0], "ok"

    # -- protocol --------------------------------------------------------------------------------------------------
    async def _handle(self, reader, writer):
        async with self._sem:
            try:
                await self._serve(reader, writer)
            except Exception:  # noqa: BLE001 — any failure closes the connection (fail-closed)
                pass
            finally:
                try:
                    writer.close()
                except Exception:  # noqa: BLE001
                    pass

    async def _serve(self, reader, writer):
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError):
            return
        if len(head) > 16384:
            return await self._reply(writer, 431, "request head too large")
        try:
            line, *hdrs = head.decode("latin-1").split("\r\n")
            method, target, version = line.split(" ")
        except ValueError:
            return await self._reply(writer, 400, "malformed request line")
        if method == "CONNECT":
            host, sep, port = target.rpartition(":")
            if not sep or not port.isdigit():
                return await self._reply(writer, 400, "bad CONNECT target")
            scheme, port, rest = "https", int(port), b""
        else:
            u = urlsplit(target)
            if u.scheme not in ("http",) or not u.hostname:
                self._log(method=method, scheme=u.scheme or "?", host=u.hostname or "", port=0, decision="deny",
                          reason="only absolute http URLs or CONNECT are accepted")
                return await self._reply(writer, 400, "only absolute http URLs or CONNECT are accepted")
            try:
                host, port = u.hostname, u.port or 80
            except ValueError:
                return await self._reply(writer, 400, "bad port")
            scheme = "ws" if any(h.lower().startswith("upgrade:") and "websocket" in h.lower() for h in hdrs) else "http"
            path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            keep = [h for h in hdrs if h and not h.lower().startswith(("proxy-", "connection:", "keep-alive:"))]
            upgrade = scheme == "ws"
            rest = (f"{method} {path} {version}\r\n" + "\r\n".join(keep) +
                    ("\r\nConnection: Upgrade" if upgrade else "\r\nConnection: close") + "\r\n\r\n").encode("latin-1")
        loop = asyncio.get_running_loop()
        ip, reason = await loop.run_in_executor(None, self.decide, scheme, host, port)
        ev = self._log(method=method, scheme=scheme, host=host.strip("[]").lower(), port=port, ip=ip,
                       decision="allow" if ip else "deny", reason=reason)
        if not ip:
            return await self._reply(writer, 403, reason)
        try:
            up_r, up_w = await self.connector(ip, port, self.policy.connect_timeout)
        except Exception as e:  # noqa: BLE001
            ev["upstream"] = f"connect failed: {type(e).__name__}"
            return await self._reply(writer, 502, "upstream connect failed")
        if method == "CONNECT":
            writer.write(b"HTTP/1.1 200 Connection Established\r\nProxy-Agent: ade-netguard\r\n\r\n")
            await writer.drain()
        else:
            up_w.write(rest)
            await up_w.drain()
        await asyncio.gather(self._pipe(reader, up_w), self._pipe(up_r, writer), return_exceptions=True)
        try:
            up_w.close()
        except Exception:  # noqa: BLE001
            pass

    async def _pipe(self, r, w):
        try:
            while True:
                chunk = await asyncio.wait_for(r.read(65536), self.policy.idle_timeout)
                if not chunk:
                    break
                with self._lock:
                    self._bytes += len(chunk)
                    over = self._bytes > self.policy.max_bytes
                if over:
                    break
                w.write(chunk)
                await w.drain()
        finally:
            try:
                w.close()
            except Exception:  # noqa: BLE001
                pass

    @staticmethod
    async def _reply(writer, code: int, reason: str):
        body = json.dumps({"ade-netguard": "denied" if code == 403 else "error", "reason": reason}).encode()
        writer.write(f"HTTP/1.1 {code} {http.client.responses.get(code, 'Error')}\r\nContent-Type: application/json\r\n"
                     f"Content-Length: {len(body)}\r\nConnection: close\r\nX-ADE-Guard: {code}\r\n\r\n".encode() + body)
        try:
            await writer.drain()
        except Exception:  # noqa: BLE001
            pass


def _is_ip(h: str) -> bool:
    try:
        ipaddress.ip_address(h.split("%")[0])
        return True
    except ValueError:
        return False


class GuardDenied(Exception):
    pass


def get(url: str, guard: Guard, limit: int = 2_000_000, max_redirects: int = 5, timeout: float = 30,
        headers: dict | None = None, context: ssl.SSLContext | None = None) -> tuple[int, bytes, str]:
    """HTTPS GET through the guard (CONNECT tunnel, TLS verified against the target host name).
    Redirects are followed manually and every hop is re-checked by url_policy and by the guard.
    Returns (status, body, final_url). No environment/registry proxy settings are consulted."""
    ctx = context or ssl.create_default_context()
    for _ in range(max_redirects + 1):
        ok, why = check_url(url)
        if not ok:
            raise GuardDenied(f"{url}: {why}")
        u = urlsplit(url)
        conn = http.client.HTTPSConnection(guard.host, guard.port, timeout=timeout, context=ctx)
        conn.set_tunnel(u.hostname, u.port or 443)
        try:
            conn.request("GET", (u.path or "/") + (f"?{u.query}" if u.query else ""),
                         headers={"User-Agent": "ADE-research", "Accept": "*/*", **(headers or {})})
            r = conn.getresponse()
        except OSError as e:
            msg = str(e)
            if "403" in msg:
                raise GuardDenied(f"{url}: refused by network guard") from None
            raise
        try:
            if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
                url = urljoin(url, r.getheader("Location"))
                continue
            body = r.read(limit + 1)
            if len(body) > limit:
                raise ValueError("response too large")
            return r.status, body, url
        finally:
            conn.close()
    raise GuardDenied("too many redirects")
