// Python ↔ JavaScript parity harness (tests only): runs the Studio theme engine (engine.js) in a Node VM with the
// registry the Python side used and prints the compiled CSS per config. Usage: node engine_parity.mjs <job.json>
//   job = {engine: ".../studio/engine.js", registry: <params.registry_json()>, configs: {name: config}}
import fs from "node:fs";
import vm from "node:vm";

const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const sandbox = {window: {}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(job.engine, "utf8"), sandbox, {filename: "engine.js"});
const E = sandbox.window.ADE_ENGINE, out = {};
for (const [name, cfg] of Object.entries(job.configs)) {
  try { const r = E.compile(job.registry, cfg); out[name] = {css: r.css, failures: r.failures.length}; }
  catch (e) { out[name] = {error: String(e.message || e)}; }
}
console.log(JSON.stringify(out));
