// MapleStruct Phase 08.2: run the browser renderer's demo migration headlessly (Node's built-in vm, no browser, no dependencies).
// Usage: node tools/js/site_migrate.mjs <repo-root> <scenario> <zh|en>  → prints the ade.site/0.1 document as JSON.
// Used by tests to check that what the builder starts from passes the Python validator (one format, two implementations).
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const [root, scenario, lang] = process.argv.slice(2);
const site = path.join(root, "examples", "admin-demo", "site");
const ui = path.join(root, "src", "maplestruct", "workspace_ui");
const ctx = { location: { search: `?scenario=${scenario}&lang=${lang}`, hash: "" }, URLSearchParams, console,
              document: { documentElement: {} } };
ctx.window = ctx;
vm.createContext(ctx);
for (const f of [path.join(site, "site-config.js"), path.join(site, "content.js"), path.join(site, "icons.js"), path.join(ui, "site-render.js")]) {
  vm.runInContext(fs.readFileSync(f, "utf8"), ctx, { filename: f });
}
const doc = ctx.MAPLESTRUCT_SITE_RENDER.migrate(ctx.ADE_DATA, ctx.ADE_T);
process.stdout.write(JSON.stringify(doc));
