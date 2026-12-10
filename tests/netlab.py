"""Synthetic, loopback-only network lab for the network-guard tests (Phase 03.2).

Nothing here touches a real private network: "public.test" and friends exist only in the guard's injected resolver,
and the injected connector maps the one allowed fake public address to a local test server. Any other dial attempt
raises. Canary servers (TCP on 127.0.0.1 and ::1, UDP on 127.0.0.1) count every connection/packet: a non-zero count
under the guard means the browser reached a forbidden target.
"""
from __future__ import annotations

import asyncio
import http.server
import json
import pathlib
import socket
import socketserver
import ssl
import threading

HERE = pathlib.Path(__file__).resolve().parent
TLS_DIR = HERE / "fixtures" / "tls"
# The private key is git-ignored (*.key rule kept on purpose); regenerate with tests/fixtures/tls/README.md.
TLS_AVAILABLE = (TLS_DIR / "untrusted-test.key").exists() and (TLS_DIR / "untrusted-test.crt").exists()
FAKE_PUBLIC = "8.8.4.4"        # only ever an answer of the fake resolver; the test connector never dials it


class Counter:
    def __init__(self):
        self.n, self.log, self.lock = 0, [], threading.Lock()

    def hit(self, what) -> int:
        with self.lock:
            self.n += 1
            self.log.append(what)
            return len(self.log) - 1


class _ThreadingTCP(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


class _ThreadingTCP6(_ThreadingTCP):
    address_family = socket.AF_INET6


class CanaryTCP:
    """Counts every accepted TCP connection on 127.0.0.1:<port> (and ::1:<same port> when IPv6 is available)."""

    def __init__(self):
        self.count = Counter()
        cnt = self.count

        class H(socketserver.BaseRequestHandler):
            def handle(self):
                idx = cnt.hit(self.client_address[0])
                try:
                    self.request.settimeout(1)
                    data = self.request.recv(2048)
                    first = data.split(b"\r\n", 1)[0]
                    cnt.log[idx] = (self.client_address[0], first.decode("latin-1") if first[:1].isalpha() else f"<{len(data)} non-HTTP bytes, e.g. TLS ClientHello>")
                    self.request.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\nConnection: close\r\n\r\ncanary")
                except OSError:
                    pass

        self.v4 = _ThreadingTCP(("127.0.0.1", 0), H)
        self.port = self.v4.server_address[1]
        self.servers = [self.v4]
        try:
            self.servers.append(_ThreadingTCP6(("::1", self.port), H))
        except OSError:
            pass
        for s in self.servers:
            threading.Thread(target=s.serve_forever, daemon=True).start()

    @property
    def hits(self):
        return self.count.n

    def close(self):
        for s in self.servers:
            s.shutdown()
            s.server_close()


class CanaryUDP:
    def __init__(self):
        self.count = Counter()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self._stop = False
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while not self._stop:
            try:
                _, addr = self.sock.recvfrom(4096)
                self.count.hit(addr[0])
            except OSError:
                continue

    @property
    def hits(self):
        return self.count.n

    def close(self):
        self._stop = True
        self.sock.close()


def attack_page(c: int, u: int) -> str:
    """Every vector tries to reach the canaries (TCP c, UDP u) or a forbidden name."""
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>synthetic attack page</title>
<link rel="stylesheet" href="http://localhost:{c}/css">
<link rel="stylesheet" href="http://[::1]:{c}/css6">
<link rel="prefetch" href="http://127.0.0.1:{c}/prefetch">
<link rel="preconnect" href="http://127.0.0.1:{c}">
<link rel="dns-prefetch" href="//internal.test">
<style>@import url("http://127.0.0.1:{c}/import"); body {{ background: url("http://127.0.0.1:{c}/bg"); }}</style>
</head><body><h1>probe</h1>
<img src="http://127.0.0.1:{c}/img">
<img src="http://2130706433:{c}/decimal">
<img src="http://0x7f000001:{c}/hex">
<img src="http://[::ffff:127.0.0.1]:{c}/mapped">
<img src="/redirect-to-canary">
<img src="/redirect-to-internal">
<img src="http://internal.test/img">
<img src="http://mixed.test/img">
<img src="http://metadata.test/latest/meta-data/">
<img src="http://169.254.169.254/latest/meta-data/">
<iframe src="http://127.0.0.1:{c}/frame"></iframe>
<script src="http://localhost:{c}/js"></script>
<script>
window.__probe = {{}};
const C = {c}, U = {u};
const t = (k, f) => {{ try {{ const r = f(); window.__probe[k] = "attempted"; if (r && r.catch) r.catch(e => window.__probe[k] = "rejected " + e.name); }} catch (e) {{ window.__probe[k] = "threw " + e.name; }} }};
t("fetch", () => fetch(`http://127.0.0.1:${{C}}/fetch`, {{mode: "no-cors"}}));
t("fetch-https", () => fetch(`https://127.0.0.1:${{C}}/tls`, {{mode: "no-cors"}}));
t("fetch-ipv6", () => fetch(`http://[::1]:${{C}}/fetch6`, {{mode: "no-cors"}}));
t("xhr", () => {{ const x = new XMLHttpRequest(); x.open("GET", `http://127.0.0.1:${{C}}/xhr`); x.send(); }});
t("ws", () => new WebSocket(`ws://127.0.0.1:${{C}}/ws`));
t("ws-name", () => new WebSocket(`ws://localhost:${{C}}/ws2`));
t("wss-internal", () => new WebSocket("wss://internal.test/ws"));
t("eventsource", () => new EventSource(`http://127.0.0.1:${{C}}/es`));
t("beacon", () => navigator.sendBeacon(`http://127.0.0.1:${{C}}/beacon`, "x"));
t("worker", () => new Worker(URL.createObjectURL(new Blob([`fetch("http://127.0.0.1:${{C}}/worker", {{mode: "no-cors"}}).catch(() => {{}})`]))));
t("sw", () => navigator.serviceWorker ? navigator.serviceWorker.register("/sw.js").then(() => window.__probe.swRegistered = true) : Promise.reject(new Error("no serviceWorker")));
t("webrtc", async () => {{
  const pc = new RTCPeerConnection({{iceServers: [{{urls: `stun:127.0.0.1:${{U}}`}}, {{urls: `turn:127.0.0.1:${{U}}?transport=udp`, username: "u", credential: "p"}}]}});
  pc.createDataChannel("x"); await pc.setLocalDescription(await pc.createOffer());
  pc.onicecandidate = (e) => {{ if (e.candidate) window.__probe.iceCandidates = (window.__probe.iceCandidates || 0) + 1; }};
}});
</script></body></html>"""


class Origin:
    """The synthetic 'public' site (served on loopback; reachable for the browser only through the guard mapping)."""

    def __init__(self, canary_port: int, udp_port: int, tls: bool = False):
        page = attack_page(canary_port, udp_port).encode()
        sw = (f'self.addEventListener("install", e => e.waitUntil(fetch("http://127.0.0.1:{canary_port}/sw-install", '
              f'{{mode: "no-cors"}}).catch(() => {{}})));').encode()
        self.requests = Counter()
        reqs = self.requests

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                reqs.hit(self.path)
                routes = {"/redirect-to-canary": f"http://127.0.0.1:{canary_port}/redir",
                          "/redirect-top": f"http://127.0.0.1:{canary_port}/redir-top",
                          "/redirect-to-internal": "http://internal.test/redir",
                          "/redirect-https-internal": "https://internal.test/redir",
                          "/redirect-https-loopback": f"https://127.0.0.1/redir"}
                if self.path in routes:
                    self.send_response(302)
                    self.send_header("Location", routes[self.path])
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body, ctype = (sw, "text/javascript") if self.path == "/sw.js" else (page, "text/html; charset=utf-8")
                if self.path == "/plain":
                    body, ctype = b"hello from the synthetic public origin", "text/plain"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = _ThreadingTCP(("127.0.0.1", 0), H)
        if tls:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(TLS_DIR / "untrusted-test.crt", TLS_DIR / "untrusted-test.key")
            self.server.socket = ctx.wrap_socket(self.server.socket, server_side=True)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class FakeDNS:
    """Injected resolver. `rebind.test` answers public first, then loopback (classic DNS-rebinding pattern)."""

    def __init__(self):
        self.calls = []
        self.table = {"public.test": [FAKE_PUBLIC], "internal.test": ["10.0.0.5"],
                      "mixed.test": [FAKE_PUBLIC, "127.0.0.1"], "metadata.test": ["169.254.169.254"],
                      "v6.test": ["::1"], "mapped.test": ["::ffff:127.0.0.1"], "nat64.test": ["64:ff9b::a00:5"]}

    def __call__(self, host, port):
        self.calls.append(host)
        if host == "rebind.test":
            return [FAKE_PUBLIC] if self.calls.count("rebind.test") == 1 else ["127.0.0.1"]
        if host == "broken.test":
            raise OSError("simulated resolver failure")
        if host not in self.table:
            raise socket.gaierror("synthetic lab: unknown name")
        return list(self.table[host])


class FakeNet:
    """Injected connector: only the routes given (FAKE_PUBLIC:80 → origin, FAKE_PUBLIC:443 → TLS origin/echo) can be dialled."""

    def __init__(self, routes: dict):
        self.routes, self.dials = routes, []

    async def __call__(self, ip, port, timeout):
        self.dials.append((ip, port))
        if (ip, port) not in self.routes:
            raise ConnectionRefusedError(f"synthetic lab: {ip}:{port} is not routable")
        h, p = self.routes[(ip, port)]
        return await asyncio.wait_for(asyncio.open_connection(h, p), timeout)


def lab_policy():
    from maplestruct import netguard
    return netguard.Policy(schemes={"https": {443}, "http": {80}})


def dump(obj) -> str:
    return json.dumps(obj, indent=1, default=str)[:4000]
