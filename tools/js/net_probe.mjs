// Network-isolation probe (tests only). Loads a synthetic attack page and reports what happened; the Python test owns
// the canary servers and the guard log and decides pass/fail. Usage: node net_probe.mjs <job.json>
//   job = {edge, mode: "guarded"|"unguarded", proxy?, pages: [url…], waitMs, serviceWorkers: "allow"|"block",
//          testOnlyArgs: [...]}
// "unguarded" is the positive control: the same page loaded WITHOUT the guard must reach the canaries, which proves
// that the attack vectors work and that the canaries can detect a bypass.
import { chromium } from "playwright-core";
import fs from "node:fs";
import { launchGuarded } from "./guarded_browser.mjs";

const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const browser = job.mode === "guarded"
  ? await launchGuarded(job.edge, job.proxy, job.testOnlyArgs || [])
  : await chromium.launch({executablePath: job.edge, headless: true, chromiumSandbox: true, args: ["--no-first-run", ...(job.testOnlyArgs || [])]});
const out = {mode: job.mode, browser: browser.version(), pages: []};
for (const url of job.pages) {
  const ctx = await browser.newContext({serviceWorkers: job.serviceWorkers || "allow"});
  const page = await ctx.newPage();
  const rec = {url, console: []};
  page.on("console", (m) => { if (rec.console.length < 40) rec.console.push(m.text().slice(0, 200)); });
  try {
    const r = await page.goto(url, {timeout: 15000, waitUntil: "load"});
    rec.status = r ? r.status() : null;
    rec.finalUrl = page.url();
    await page.waitForTimeout(job.waitMs || 3000);
    rec.report = await page.evaluate(() => window.__probe || null).catch(() => null);
  } catch (e) { rec.error = String(e.message || e).split("\n")[0]; }
  out.pages.push(rec);
  await ctx.close();
}
await browser.close();
console.log(JSON.stringify(out));
