"""Phase 03.2 — network guard: unit tests at socket level + real-browser isolation tests in a synthetic lab.

Browser tests need Node, tools/js/node_modules and an installed Edge/Chrome; they are skipped otherwise. Set
MAPLESTRUCT_EVIDENCE_DIR to write the raw probe results (evals/net_isolation_check.py does this).
"""
import asyncio
import json
import os
import pathlib
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from maplestruct import capture, netguard  # noqa: E402
import netlab  # noqa: E402
from netlab import FAKE_PUBLIC  # noqa: E402

TOOLS = ROOT / "tools" / "js"
EVIDENCE = os.environ.get("MAPLESTRUCT_EVIDENCE_DIR")


def raw(guard, payload: bytes, then: bytes = b"", wait=3.0) -> tuple[bytes, bytes]:
    """Send a raw proxy request; returns (response head+body until close/timeout, data after `then`)."""
    s = socket.create_connection((guard.host, guard.port), timeout=wait)
    try:
        s.sendall(payload)
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = s.recv(4096)
            if not chunk:
                break
            head += chunk
        extra = b""
        if then and head.startswith(b"HTTP/1.1 200"):
            s.sendall(then)
            try:
                extra = s.recv(4096)
            except socket.timeout:
                pass
        return head, extra
    finally:
        s.close()


class Echo:
    def __init__(self):
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen()
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            data = c.recv(4096)
            c.sendall(b"echo:" + data)
            c.close()

    def close(self):
        self.srv.close()


class AddressPolicy(unittest.TestCase):
    def test_non_public_ipv4_and_ipv6_forms_are_refused(self):
        bad = ["127.0.0.1", "127.8.9.10", "10.1.2.3", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
               "0.1.2.3", "192.0.0.170", "192.0.2.1", "198.18.0.1", "224.0.0.1", "240.0.0.1", "255.255.255.255",
               "::", "::1", "fe80::1", "fe80::1%5", "fc00::1", "fd00:ec2::254", "2001:db8::1", "ff02::1",
               "::ffff:127.0.0.1", "::ffff:10.0.0.1", "64:ff9b::a00:1", "64:ff9b:1::a00:1", "2002:a00:1::", "2002:7f00:1::",
               "2001:0:4136:e378:8000:63bf:3fff:fdd2"]
        for a in bad:
            self.assertIsNotNone(netguard.address_problem(a), a)
        for a in ["8.8.8.8", "1.1.1.1", "2606:4700::1111", "::ffff:8.8.8.8", "64:ff9b::808:808", "2002:808:808::"]:
            self.assertIsNone(netguard.address_problem(a), a)

    def test_names_ports_and_schemes(self):
        p = netguard.Policy()
        for host in ("localhost", "a.localhost", "svc.internal", "printer.local", "router.lan", "x.home.arpa", "2130706433",
                     "0x7f000001", "127.1", "a%2eb"):
            self.assertIsNotNone(p.check("https", host, 443), host)
        self.assertIsNotNone(p.check("https", "example.org", 8443))
        self.assertIsNotNone(p.check("http", "example.org", 80))      # production: plain http refused
        self.assertIsNotNone(p.check("ws", "example.org", 80))
        self.assertIsNone(p.check("https", "example.org", 443))


class GuardProtocol(unittest.TestCase):
    """Socket-level behaviour of the guard with a fake resolver and connector (no real network)."""

    def setUp(self):
        self.dns = netlab.FakeDNS()
        self.echo = Echo()
        self.net = netlab.FakeNet({(FAKE_PUBLIC, 443): ("127.0.0.1", self.echo.port)})
        self.guard = netguard.Guard(netguard.Policy(), resolver=self.dns, connector=self.net).start()

    def tearDown(self):
        self.guard.stop()
        self.echo.close()

    def status(self, payload):
        return raw(self.guard, payload)[0].split(b"\r\n", 1)[0]

    def test_forbidden_targets_get_403_and_are_never_dialled(self):
        for target in ("127.0.0.1:443", "[::1]:443", "[::ffff:127.0.0.1]:443", "169.254.169.254:443", "internal.test:443",
                       "mixed.test:443", "metadata.test:443", "v6.test:443", "mapped.test:443", "nat64.test:443",
                       "localhost:443", "public.test:8443", "broken.test:443", "unknown.test:443"):
            self.assertIn(b"403", self.status(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode()), target)
        self.assertEqual(self.net.dials, [])
        self.assertTrue(all(e["decision"] == "deny" for e in self.guard.events))

    def test_plain_http_websocket_and_malformed_requests_are_refused(self):
        self.assertIn(b"403", self.status(b"GET http://public.test/ HTTP/1.1\r\nHost: public.test\r\n\r\n"))
        self.assertIn(b"403", self.status(b"GET http://public.test/ws HTTP/1.1\r\nHost: public.test\r\nUpgrade: websocket\r\n"
                                          b"Connection: Upgrade\r\n\r\n"))
        self.assertIn(b"400", self.status(b"GET / HTTP/1.1\r\nHost: public.test\r\n\r\n"))
        self.assertIn(b"400", self.status(b"CONNECT public.test HTTP/1.1\r\n\r\n"))
        self.assertIn(b"400", self.status(b"NONSENSE\r\n\r\n"))
        self.assertEqual(self.net.dials, [])

    def test_allowed_connect_is_pinned_to_the_checked_address_and_relays(self):
        head, extra = raw(self.guard, b"CONNECT public.test:443 HTTP/1.1\r\n\r\n", then=b"ping")
        self.assertTrue(head.startswith(b"HTTP/1.1 200"))
        self.assertEqual(extra, b"echo:ping")
        self.assertEqual(self.net.dials, [(FAKE_PUBLIC, 443)])

    def test_dns_rebinding_cannot_switch_the_address_after_the_check(self):
        # 1st connection: the name resolves to a public address → the guard dials exactly that address (pinned);
        # the resolver is consulted once for the connection, so a later answer cannot change the target.
        head, _ = raw(self.guard, b"CONNECT rebind.test:443 HTTP/1.1\r\n\r\n", then=b"x")
        self.assertTrue(head.startswith(b"HTTP/1.1 200"))
        self.assertEqual(self.dns.calls.count("rebind.test"), 1)
        # 2nd connection: the name now resolves to loopback → refused before any dial.
        self.assertIn(b"403", self.status(b"CONNECT rebind.test:443 HTTP/1.1\r\n\r\n"))
        self.assertEqual(self.net.dials, [(FAKE_PUBLIC, 443)])
        self.assertNotIn("127.0.0.1", [d[0] for d in self.net.dials])

    def test_upstream_failure_and_budget_fail_closed(self):
        self.guard.stop()
        net = netlab.FakeNet({})                       # nothing routable
        self.guard = netguard.Guard(netguard.Policy(max_connections=2), resolver=self.dns, connector=net).start()
        self.assertIn(b"502", self.status(b"CONNECT public.test:443 HTTP/1.1\r\n\r\n"))
        self.assertIn(b"502", self.status(b"CONNECT public.test:443 HTTP/1.1\r\n\r\n"))
        self.assertIn(b"403", self.status(b"CONNECT public.test:443 HTTP/1.1\r\n\r\n"))   # budget exhausted
        self.assertEqual(len(net.dials), 2)


@unittest.skipUnless(netlab.TLS_AVAILABLE, "test TLS key missing: see tests/fixtures/tls/README.md")
class GuardedPythonFetch(unittest.TestCase):
    """netguard.get: TLS verified end-to-end through the tunnel; every redirect hop re-checked."""

    def setUp(self):
        self.canary = netlab.CanaryTCP()
        self.tls = netlab.Origin(self.canary.port, 9, tls=True)
        self.dns = netlab.FakeDNS()
        self.net = netlab.FakeNet({(FAKE_PUBLIC, 443): ("127.0.0.1", self.tls.port)})
        self.guard = netguard.Guard(netguard.Policy(), resolver=self.dns, connector=self.net).start()
        self.trust = ssl.create_default_context(cafile=str(netlab.TLS_DIR / "untrusted-test.crt"))

    def tearDown(self):
        self.guard.stop()
        self.tls.close()
        self.canary.close()

    def test_certificate_verification_is_kept(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            netguard.get("https://public.test/plain", self.guard)          # default trust store: self-signed → refused
        status, body, _ = netguard.get("https://public.test/plain", self.guard, context=self.trust)   # positive control
        self.assertEqual((status, body), (200, b"hello from the synthetic public origin"))

    def test_redirects_to_private_targets_are_refused(self):
        for path in ("/redirect-to-canary", "/redirect-https-internal", "/redirect-https-loopback"):
            with self.assertRaises(netguard.GuardDenied, msg=path):
                netguard.get(f"https://public.test{path}", self.guard, context=self.trust)
        self.assertEqual(self.canary.hits, 0)
        self.assertNotIn("10.0.0.5", [d[0] for d in self.net.dials])

    def test_capture_preflight_and_run_are_fail_closed(self):
        d = capture.preflight("https://example.org/")                       # no guard, no injected fetcher
        self.assertEqual((d["allowed"], d["stage"]), (False, "guard"))
        d = capture.preflight("https://internal.test/", guard=self.guard)    # guard refuses robots.txt connection
        self.assertEqual((d["allowed"], d["stage"]), (False, "guard"))
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(netguard.Guard, "start", side_effect=RuntimeError("simulated: cannot bind")), \
                mock.patch.object(subprocess, "run") as sp:
            rec = capture.run([{"url": "https://example.org/"}], tmp)
            sp.assert_not_called()
        self.assertFalse(rec["guard"]["started"])
        self.assertEqual(rec["preflight"], [])
        self.assertIn("fail-closed", rec["tool"]["reason"])


def browser_ready():
    ok, why = capture.available()
    return ok, why


@unittest.skipUnless(browser_ready()[0], "browser isolation tests need Node, tools/js/node_modules and Edge/Chrome")
@unittest.skipUnless(netlab.TLS_AVAILABLE, "test TLS key missing: see tests/fixtures/tls/README.md")
class BrowserIsolation(unittest.TestCase):
    """Real Edge through the real guard code, in the synthetic lab. The canaries decide."""

    def setUp(self):
        self.tcp, self.udp = netlab.CanaryTCP(), netlab.CanaryUDP()
        self.origin = netlab.Origin(self.tcp.port, self.udp.port)
        self.tls = netlab.Origin(self.tcp.port, self.udp.port, tls=True)
        self.dns = netlab.FakeDNS()
        self.net = netlab.FakeNet({(FAKE_PUBLIC, 80): ("127.0.0.1", self.origin.port), (FAKE_PUBLIC, 443): ("127.0.0.1", self.tls.port)})
        self.guard = netguard.Guard(netlab.lab_policy(), resolver=self.dns, connector=self.net).start()

    def tearDown(self):
        self.guard.stop()
        for s in (self.origin, self.tls, self.tcp, self.udp):
            s.close()

    def probe(self, **job):
        job.setdefault("edge", capture.find_browser())
        with tempfile.TemporaryDirectory() as tmp:
            jf = pathlib.Path(tmp) / "job.json"
            jf.write_text(json.dumps(job), encoding="utf-8")
            p = subprocess.run([capture.find_node(), str(TOOLS / "net_probe.mjs"), str(jf)], cwd=str(TOOLS), capture_output=True,
                               text=True, encoding="utf-8", timeout=180)
        self.assertEqual(p.returncode, 0, p.stderr[-1500:])
        return json.loads(p.stdout.strip().splitlines()[-1])

    def evidence(self, name, data):
        if EVIDENCE:
            pathlib.Path(EVIDENCE).mkdir(parents=True, exist_ok=True)
            (pathlib.Path(EVIDENCE) / f"{name}.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")

    def test_positive_control_without_guard_the_vectors_reach_the_canaries(self):
        out = self.probe(mode="unguarded", pages=[f"http://127.0.0.1:{self.origin.port}/"], waitMs=4000)
        self.evidence("positive-control", {"probe": out, "tcpHits": self.tcp.hits, "tcpLog": self.tcp.count.log,
                                           "udpHits": self.udp.hits})
        self.assertGreater(self.tcp.hits, 5, "vectors must work when unguarded, otherwise the guarded test proves nothing")

    def test_guarded_browser_reaches_only_the_allowed_origin(self):
        out = self.probe(mode="guarded", proxy=self.guard.url, waitMs=5000,
                         pages=["http://public.test/", "http://public.test/redirect-top"],
                         testOnlyArgs=["--unsafely-treat-insecure-origin-as-secure=http://public.test"])
        ev = self.guard.events
        allowed = {e["host"] for e in ev if e["decision"] == "allow"}
        denied = {e["host"] for e in ev if e["decision"] == "deny"}
        self.evidence("guarded", {"probe": out, "tcpHits": self.tcp.hits, "tcpLog": self.tcp.count.log, "udpHits": self.udp.hits,
                                  "originRequests": self.origin.requests.log, "allowedHosts": sorted(allowed),
                                  "deniedHosts": sorted(denied), "dials": self.net.dials, "events": ev[:200]})
        self.assertEqual(out["pages"][0].get("status"), 200, out["pages"][0])
        self.assertIn("/", self.origin.requests.log)                 # the page really came through the guard
        self.assertEqual(self.tcp.hits, 0, self.tcp.count.log)       # nothing reached loopback (v4/v6, any vector)
        self.assertEqual(self.udp.hits, 0)                           # no WebRTC/STUN UDP escaped
        self.assertEqual(allowed, {"public.test"})
        for h in ("127.0.0.1", "::1", "internal.test", "mixed.test", "metadata.test", "169.254.169.254"):
            self.assertIn(h, denied, h)
        self.assertTrue(set(self.net.dials) <= {(FAKE_PUBLIC, 80), (FAKE_PUBLIC, 443)})

    def test_browser_keeps_tls_verification(self):
        out = self.probe(mode="guarded", proxy=self.guard.url, pages=["https://public.test/plain"], waitMs=500)
        self.evidence("tls", out)
        self.assertIn("ERR_CERT", out["pages"][0].get("error", ""), out["pages"][0])

    def test_guard_down_means_no_network(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        dead = s.getsockname()[1]
        s.close()
        out = self.probe(mode="guarded", proxy=f"http://127.0.0.1:{dead}", waitMs=1500,
                         pages=["http://public.test/", f"http://127.0.0.1:{self.tcp.port}/direct"])
        self.evidence("guard-down", {"probe": out, "tcpHits": self.tcp.hits})
        self.assertTrue(all(p.get("error") for p in out["pages"]), out)
        self.assertEqual(self.tcp.hits, 0)

    def test_capture_helper_refuses_without_guard_and_runs_its_canary_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            jf = pathlib.Path(tmp) / "job.json"
            jf.write_text(json.dumps({"edge": capture.find_browser(), "outDir": tmp, "items": [], "viewports": []}), encoding="utf-8")
            p = subprocess.run([capture.find_node(), str(TOOLS / "capture.mjs"), str(jf)], cwd=str(TOOLS), capture_output=True,
                               text=True, encoding="utf-8", timeout=120)
            self.assertEqual(p.returncode, 3, p.stdout + p.stderr[-500:])
            jf.write_text(json.dumps({"edge": capture.find_browser(), "proxy": self.guard.url, "outDir": tmp, "items": [],
                                      "viewports": []}), encoding="utf-8")
            p = subprocess.run([capture.find_node(), str(TOOLS / "capture.mjs"), str(jf)], cwd=str(TOOLS), capture_output=True,
                               text=True, encoding="utf-8", timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr[-800:])
        canary = json.loads(p.stdout.strip().splitlines()[-1])["canary"]
        self.evidence("capture-canary", canary)
        self.assertTrue(canary["ok"], canary)
        self.assertIn("127.0.0.1", {e["host"] for e in self.guard.events if e["decision"] == "deny"})


if __name__ == "__main__":
    unittest.main()
