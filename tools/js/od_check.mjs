// OpenDesign compatibility check using OpenDesign's OWN source code (Apache-2.0, vendored, reviewed; no daemon, no network).
// Usage: node tools/js/od_check.mjs <odVendorDir> <designSystemsRoot> [--out result.json]
//   odVendorDir       third_party/vendor/opendesign/<version>  (manifest.schema.ts, frontmatter.ts, index.ts)
//   designSystemsRoot a folder laid out like OpenDesign's design-systems/: one sub-folder per package
// What runs verbatim (types stripped with node:module.stripTypeScriptTypes):
//   * manifest.schema.ts  validateDesignSystemProjectManifest()  鈥?strict v1 schema
//   * index.ts            isProjectManifest(), summarize(), extractCategory(), extractSurface(), cleanTitle(),
//                         extractSwatches(), pickSwatchRow(), pickFinalSwatchRow(), swatchesFromFrontmatter(), normalizeHex()
//                         鈥?the functions listDesignSystems() uses to build the picker entry
//   * frontmatter.ts      parseFrontmatter();  swift-colors.ts (inlined, used by extractSwatches)
// What is re-implemented (small, mirrors index.ts listDesignSystems lines "for (const entry of entries)"): the loop that
// reads DESIGN.md and combines those functions. The SQLite/workspace metadata layer is not involved (null metadata).
import fs from "node:fs";
import path from "node:path";
import { stripTypeScriptTypes } from "node:module";

const [odDir, root] = process.argv.slice(2);
const outIdx = process.argv.indexOf("--out");
const load = async (src) => import("data:text/javascript;base64," + Buffer.from(stripTypeScriptTypes(src)).toString("base64"));

const schema = await load(fs.readFileSync(path.join(odDir, "manifest.schema.ts"), "utf8"));
const fm = await load(fs.readFileSync(path.join(odDir, "frontmatter.ts"), "utf8"));
const indexSrc = fs.readFileSync(path.join(odDir, "index.ts"), "utf8");

function extractFunction(src, name) {
  const re = new RegExp(`^(?:export )?(?:async )?function ${name}\\s*\\(`, "m");
  const m = re.exec(src);
  if (!m) throw new Error(`function ${name} not found in index.ts`);
  // the body starts at the first "{" after the closing ")" of the parameter list (and optional return type)
  let i = m.index + m[0].length, depth = 1;
  while (depth > 0) { const ch = src[i++]; if (ch === "(") depth++; else if (ch === ")") depth--; }
  i = src.indexOf("{", i);
  let start = m.index; depth = 0;
  let inStr = null, inRe = false, j = i;
  for (; j < src.length; j++) {
    const ch = src[j], prev = src[j - 1];
    if (inStr) { if (ch === inStr && prev !== "\\") inStr = null; continue; }
    if (inRe) { if (ch === "/" && prev !== "\\") inRe = false; continue; }
    if (ch === "'" || ch === '"' || ch === "`") { inStr = ch; continue; }
    if (ch === "/" && src[j + 1] === "/") { j = src.indexOf("\n", j); continue; }
    if (ch === "/" && /[=(,:!&|?;]\s*$/.test(src.slice(Math.max(0, j - 3), j))) { inRe = true; continue; }
    if (ch === "{") depth++;
    else if (ch === "}") { depth--; if (depth === 0) break; }
  }
  return src.slice(start, j + 1).replace(/^export /, "");
}
const NAMES = ["isProjectManifest", "summarize", "extractCategory", "extractSurface", "isDesignSystemSurface", "cleanTitle",
               "extractSwatches", "pickSwatchRow", "pickFinalSwatchRow", "swatchesFromFrontmatter", "normalizeHex", "stringField"];
const constLine = (indexSrc.match(/^const KNOWN_SURFACES = .*$/m) || [""])[0];
// swift-colors.ts (no imports) is inlined verbatim because extractSwatches() calls extractSwiftColors()
const swift = fs.readFileSync(path.join(odDir, "swift-colors.ts"), "utf8").replace(/^export /gm, "");
const bundle = swift + "\n" + NAMES.map((n) => extractFunction(indexSrc, n)).join("\n\n") + "\n" + constLine +
  `\nexport { ${NAMES.join(", ")} };`;
const od = await load(bundle);

const results = [];
for (const entry of fs.readdirSync(root, { withFileTypes: true })) {
  if (!entry.isDirectory()) continue;
  const dir = path.join(root, entry.name);
  const r = { id: entry.name, files: fs.readdirSync(dir).sort() };
  let manifest = null;
  const mf = path.join(dir, "manifest.json");
  if (fs.existsSync(mf)) {
    const raw = fs.readFileSync(mf, "utf8");
    const strict = schema.parseDesignSystemProjectManifest(raw);
    r.manifestStrict = strict.ok ? { ok: true } : { ok: false, errors: strict.errors };
    try { const parsed = JSON.parse(raw); r.manifestDiscovered = od.isProjectManifest(parsed, entry.name); if (r.manifestDiscovered) manifest = parsed; }
    catch { r.manifestDiscovered = false; }
  } else { r.manifestStrict = null; r.manifestDiscovered = false; }
  const designPath = path.join(dir, manifest?.files.design ?? "DESIGN.md");
  if (!fs.existsSync(designPath)) { r.listed = false; r.reason = "DESIGN.md missing 鈫?skipped by listDesignSystems"; results.push(r); continue; }
  const raw = fs.readFileSync(designPath, "utf8");
  const { data: frontmatter, body } = fm.parseFrontmatter(raw);
  const titleMatch = /^#\s+(.+?)\s*$/m.exec(body);
  const markdownTitle = titleMatch?.[1] !== undefined ? od.cleanTitle(titleMatch[1]) : "";
  const fallbackTitle = markdownTitle || od.stringField(frontmatter, "name") || entry.name;
  r.listed = true;
  r.title = od.cleanTitle(manifest?.name ?? fallbackTitle);
  r.category = (manifest?.category ?? od.extractCategory(body) ?? od.stringField(frontmatter, "category")) || "Uncategorized";
  r.summary = (manifest?.description?.trim() || od.summarize(body)) || od.stringField(frontmatter, "description") || "";
  const markdownSwatches = od.extractSwatches(body);
  r.swatches = od.pickFinalSwatchRow(od.swatchesFromFrontmatter(frontmatter), markdownSwatches);
  r.surface = od.extractSurface(body) ?? "web";
  r.tokensCss = fs.existsSync(path.join(dir, manifest?.files.tokens ?? "tokens.css"));
  results.push(r);
}
const out = { tool: "od_check", odSource: path.basename(odDir), functionsRunVerbatim: ["validateDesignSystemProjectManifest", ...NAMES, "parseFrontmatter"], results };
if (outIdx > 0) fs.writeFileSync(process.argv[outIdx + 1], JSON.stringify(out, null, 1));
console.log(JSON.stringify(out));
