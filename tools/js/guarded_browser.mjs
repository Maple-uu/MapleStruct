// Launch the installed Edge so that ALL of its network traffic goes through the MapleStruct network guard
// (src/maplestruct/netguard.py). Shared by capture.mjs (real research) and net_probe.mjs (isolation tests).
//
//  --proxy-server + --proxy-bypass-list=<-loopback>   every request, including loopback, goes to the guard
//  --host-resolver-rules=MAP * ~NOTFOUND              the browser cannot resolve names itself; a request that somehow
//                                                     skipped the proxy fails DNS instead of connecting (fail-closed)
//  --disable-quic                                     no UDP/HTTP3 side channel
//  --force-webrtc-ip-handling-policy=disable_non_proxied_udp   WebRTC may not send UDP outside the proxy
//  chromiumSandbox: true                              keep the renderer sandbox (Playwright disables it by default)
// TLS is never relaxed here (no --ignore-certificate-errors); tests that need it pass `testOnlyArgs` explicitly.
import { chromium } from "playwright-core";
import http from "node:http";

export function guardArgs(proxy) {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(proxy || "")) throw new Error("guarded launch requires the local guard URL (http://127.0.0.1:<port>)");
  return [
    // EXCLUDE the guard's own address: the MAP rule also matches IP literals, which would make the proxy unreachable
    `--proxy-server=${proxy}`, "--proxy-bypass-list=<-loopback>", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
    "--disable-quic", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--dns-prefetch-disable", "--no-pings", "--disable-background-networking", "--disable-component-update", "--disable-sync",
    "--disable-domain-reliability", "--disable-extensions", "--no-first-run", "--no-default-browser-check",
  ];
}

export async function launchGuarded(edge, proxy, testOnlyArgs = []) {
  return chromium.launch({executablePath: edge, headless: true, chromiumSandbox: true, args: [...guardArgs(proxy), ...testOnlyArgs]});
}

// Runtime self-check before any real page is opened: a loopback canary must stay untouched when the browser is
// asked to load it directly (by IP, by name, IPv6). If it is reached, the guard is being bypassed → abort the run.
export async function canaryCheck(browser) {
  let hits = 0;
  const srv = http.createServer((req, res) => { hits++; res.end("canary"); });
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  const port = srv.address().port;
  const ctx = await browser.newContext({serviceWorkers: "block"});
  const page = await ctx.newPage();
  const tried = [];
  for (const u of [`http://127.0.0.1:${port}/`, `http://localhost:${port}/`, `http://[::ffff:127.0.0.1]:${port}/`, `https://127.0.0.1:${port}/`]) {
    let status = null, error = null;
    try { const r = await page.goto(u, {timeout: 8000}); status = r ? r.status() : null; } catch (e) { error = String(e.message || e).split("\n")[0]; }
    tried.push({url: u, status, error});
  }
  await ctx.close();
  await new Promise((ok) => srv.close(ok));
  return {ok: hits === 0, hits, tried};
}
