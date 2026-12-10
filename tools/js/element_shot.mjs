// MapleStruct Phase 06: screenshot of one element of a local page (Edge's --screenshot cannot capture scrolled-to content).
// Usage: node tools/js/element_shot.mjs <edge.exe> <file:///…page.html[?query]> <css selector> <out.png> [width=1440]
// Only the given file:// page is loaded; network schemes are aborted.
import { chromium } from "playwright-core";

const [edge, url, selector, out, w = "1440"] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: edge, headless: true });
try {
  const ctx = await browser.newContext({ viewport: { width: +w, height: 900 }, bypassCSP: true, serviceWorkers: "block" });
  await ctx.route(/^(https?|wss?|ftp):/, (r) => r.abort());
  const page = await ctx.newPage();
  await page.goto(url);
  const el = page.locator(selector).first();
  await el.waitFor();
  await el.screenshot({ path: out, animations: "disabled" });
  console.log(JSON.stringify({ selector, out }));
} finally {
  await browser.close();
}
