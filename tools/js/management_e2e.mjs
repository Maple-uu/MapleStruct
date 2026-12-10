// Acceptance cases A (people), B (Agents) and C (people + Agents) in a real browser, on an isolated copy of the demo
// session (checks/management_e2e.py prepares it). Every check is recorded as Passed, Failed or Blocked (a later check
// of a case whose earlier check failed); nothing here calls a model, a paid service or a real Agent.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const [edge, url, session, output, python] = process.argv.slice(2);
const servers = [], results = [];
let blocked = null;
async function step(kase, name, fn) {
  if (blocked === kase) { results.push({kase, name, status: "Blocked", note: "an earlier check of this case failed"}); return; }
  try { await fn(); results.push({kase, name, status: "Passed"}); }
  catch (e) {
    const at = (String(e && e.stack).match(/management_e2e\.mjs:(\d+)/) || [])[1];
    results.push({kase, name, status: "Failed", note: String((e && e.message) || e).split("\n")[0].slice(0, 300) + (at ? " (line " + at + ")" : "")}); blocked = kase;
  }
}
function reader(proc) { // lines printed by an application server
  let buf = "";
  const waits = [];
  proc.stdout.on("data", d => { buf += d.toString(); for (const w of waits.splice(0)) { const m = buf.match(w.re); if (m) w.ok(m); else waits.push(w); } });
  return re => new Promise((ok, bad) => { const m = buf.match(re); if (m) return ok(m); waits.push({re, ok}); setTimeout(() => bad(Error("server did not print " + re)), 20000); });
}
const CASES = {
  team: {name: "A · Human", pages: 4, roles: ["admin", "manager", "employee"]},
  agent: {name: "B · Agent", pages: 4, roles: ["admin", "agent-operator", "viewer"]},
  hybrid: {name: "C · Hybrid", pages: 5, roles: ["admin", "manager", "researcher", "agent-operator"]},
};
const password = "synthetic-test-password";
const browser = await chromium.launch({ executablePath: edge });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 950 } });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(url);
  const action = key => page.locator('[data-act="' + key + '"]').click();
  const frame = page.frameLocator("#frame");
  const canvas = () => page.frames().find(f => f !== page.mainFrame() && /canvas/.test(f.url()));
  const doc = () => page.evaluate(() => MAPLESTRUCT_BUILDER.doc());
  const kpis = loc => loc.locator(".kpi-value").allInnerTexts();
  const until = async (loc, want, ms = 20000) => { // figures recompute after a change; on timeout the message shows what was there
    let got; const end = Date.now() + ms;
    while (Date.now() < end) { got = await kpis(loc); if (want(got)) return got; await new Promise(r => setTimeout(r, 250)); }
    throw Error("figures stayed " + JSON.stringify(got) + " · toasts: " + JSON.stringify(await loc.locator(".toast, [role=alert]").allInnerTexts().catch(() => [])));
  };
  for (const kind of ["team", "agent", "hybrid"]) {
    const K = CASES[kind], C = K.name, X = {};
    // ------------------------------------------------------------------ builder
    await step(C, "GUI: new system from the dialog with its account types", async () => {
      await page.waitForFunction(() => window.MAPLESTRUCT_BUILDER?.S.ready);
      await page.click("#more"); await action("new-system");
      await page.selectOption("#system-type", kind);
      await page.fill("#system-name", kind);
      await action("create-system");
      await page.waitForFunction(n => MAPLESTRUCT_BUILDER.doc().name === n, kind); // composed on the server from the chosen modules
      const d = await doc();
      assert.equal(d.pages.length, K.pages);
      assert.deepEqual(d.roles.map(r => r.id), K.roles);
      X.pages = d.pages;
    });
    await step(C, "Responsive: desktop, tablet and phone canvases", async () => {
      for (const dev of ["mobile", "tablet", "desktop"]) {
        await page.click("#dev-" + dev);
        await frame.locator("[data-block-id]").first().waitFor();
      }
    });
    await step(C, "Undo / Redo of a layout change", async () => {
      await page.evaluate(id => MAPLESTRUCT_BUILDER.A.gotoPage(id), X.pages[0].id);
      await frame.locator('[data-type="table"] h2').first().click();
      const y = () => page.evaluate(() => { const id = MAPLESTRUCT_BUILDER.S.sel[0]; for (const p of MAPLESTRUCT_BUILDER.doc().pages) for (const s of p.sections) for (const b of s.blocks) if (b.id === id) return b.place.desktop.y; });
      const before = await y();
      await page.keyboard.press("ArrowDown");
      await page.waitForFunction(old => { const id = MAPLESTRUCT_BUILDER.S.sel[0]; for (const p of MAPLESTRUCT_BUILDER.doc().pages) for (const s of p.sections) for (const b of s.blocks) if (b.id === id) return b.place.desktop.y !== old; }, before);
      const moved = await y();
      await page.click("#undo"); assert.equal(await y(), before);
      await page.click("#redo"); assert.equal(await y(), moved);
      await page.click("#undo"); assert.equal(await y(), before);
    });
    await step(C, "Role preview hides pages the role may not open", async () => {
      const low = K.roles.at(-1), d = await doc();
      const hidden = d.pages.filter(p => p.roles && p.roles.length && !p.roles.includes(low));
      assert(hidden.length > 0, "the preset gives " + low + " fewer pages");
      await page.selectOption("#role", low);
      await page.click("#try");
      const fr = canvas();
      await fr.waitForFunction(r => window.MAPLESTRUCT_SITE_RENDER.role() === r, low);
      for (const p of hidden) assert.equal(await fr.locator(`a[href="#/${p.id}"]`).count(), 0, p.nav);
      await page.click("#try");
      await page.selectOption("#role", "");
    });
    await step(C, "Functional status: every component reported honestly", async () => {
      await page.click("#more"); await action("app-report");
      await page.locator(".report-list li").first().waitFor();
      const items = await page.locator(".report-list li").evaluateAll(els => els.map(e => e.dataset.status));
      const total = (await doc()).pages.reduce((n, p) => n + p.sections.reduce((m, s) => m + s.blocks.length, 0), 0);
      assert.equal(items.length, total);
      assert(!items.includes("unsupported"));
      if (kind !== "team") assert.match(await page.locator(".app-report").innerText(), /Agent 步骤由人工记录结果/);
      await page.keyboard.press("Escape");
    });
    if (kind !== "agent") await step(C, "Excel import in the builder updates figures and chart; undo restores", async () => {
      const att = X.pages.find(p => /考勤/.test(p.nav));
      await page.evaluate(id => MAPLESTRUCT_BUILDER.A.gotoPage(id), att.id);
      const before = await kpis(frame.locator("[data-type=kpi]"));
      await page.click("#more"); await action("data-import");
      await page.selectOption('[data-import="table"]', "sample-attendance");
      await page.selectOption('[data-import="mode"]', "replace");
      await page.locator('[data-import="file"]').setInputFiles(path.join(output, "attendance.xlsx"));
      await page.locator('[data-map="hours"]').waitFor();
      assert.equal(await page.locator('[data-map="hours"]').inputValue(), "hours");
      await action("import-apply");
      await page.getByRole("button", {name: "导入 1 行"}).waitFor();
      await action("import-apply");
      await page.waitForFunction(() => MAPLESTRUCT_BUILDER.doc().data.tables["sample-attendance"].rows.length === 1);
      await frame.locator(".kpi-value", {hasText: /^8$/}).first().waitFor();
      assert.deepEqual(await kpis(frame.locator("[data-type=kpi]")), ["1", "8", "8"]);
      assert.equal(await frame.locator('[data-type="chart"] svg rect, [data-type="chart"] svg path').count() > 0, true);
      const origin = (await doc()).data.tables["sample-attendance"].origin;
      assert.equal(origin.kind, "import"); assert.equal(origin.seed, true); assert.equal(origin.file, "attendance.xlsx");
      await page.click("#undo");
      await page.waitForFunction(n => MAPLESTRUCT_BUILDER.doc().data.tables["sample-attendance"].rows.length === n, 18);
      assert.deepEqual(await kpis(frame.locator("[data-type=kpi]")), before);
      await page.click("#redo");
      await page.waitForFunction(() => MAPLESTRUCT_BUILDER.doc().data.tables["sample-attendance"].rows.length === 1);
    });
    if (kind === "agent") await step(C, "Workflow simulation in try mode is labelled and walks parallel → merge → approval", async () => {
      const res = X.pages.find(p => /资源/.test(p.nav));
      await page.evaluate(id => MAPLESTRUCT_BUILDER.A.gotoPage(id), res.id);
      await page.click("#try");
      const wf = frame.locator('[data-type="workflow"]').first();
      await wf.scrollIntoViewIfNeeded();
      assert.match(await wf.locator(".badge").first().innerText(), /模拟/);
      assert.equal(await wf.locator("g[data-node]").count(), 8);
      const box = async n => wf.locator(`g[data-node="${n}"] rect`).first().evaluate(e => [e.x.baseVal.value, e.y.baseVal.value]);
      const [ra, rv, split, merge] = [await box("Research Agent"), await box("Review skill"), await box("并行处理"), await box("汇总")];
      assert.equal(ra[0], rv[0]); assert.notEqual(ra[1], rv[1]); assert(split[0] < ra[0] && ra[0] < merge[0], "left to right");
      await wf.locator("input").fill("Simulated item");
      await wf.getByRole("button", {name: "发起"}).click();
      await wf.getByRole("button", {name: /记录 Agent 结果/}).first().click();
      await wf.getByRole("button", {name: /记录 Agent 结果/}).first().click();
      await wf.locator('g.current[data-node="人工审核"]').waitFor();
      await wf.getByRole("button", {name: "通过 → 发布"}).click();
      assert.match(await frame.locator('[data-type="workflow"] select').first().evaluate(s => s.selectedOptions[0].textContent), /已结束/);
      await page.click("#try");
    });
    await step(C, "AI chat change reaches the preview (synthetic host CLI)", async () => {
      await page.evaluate(id => MAPLESTRUCT_BUILDER.A.gotoPage(id), X.pages[0].id);
      await frame.locator('[data-type="table"] h2').first().click();
      await page.click("#rtab-ai");
      await page.locator('#ai-input, [data-act="ai-enable"]').first().waitFor();
      if (await page.locator('[data-act="ai-enable"]').isVisible()) await action("ai-enable");
      await page.waitForSelector("#ai-input");
      await page.fill("#ai-input", "Rename the first table to Reviewed " + kind);
      await page.click("#ai-send");
      const cli = (...args) => JSON.parse(execFileSync(python, ["scripts/maplestruct.py", "design", "workspace", "host", session, ...args], {encoding: "utf8"}));
      const { request } = cli("next", "--wait", "6");
      const table = request.selection.find(x => x.type === "table") || request.context.sections[0].blocks.find(x => x.type === "table");
      const file = path.join(output, "reply.json");
      writeFileSync(file, JSON.stringify({ reply: "Updated table", update: [{ id: table.id, set: { props: { title: "Reviewed " + kind } } }] }));
      assert.equal(cli("reply", "--job", request.job, "--result", file).status, "done");
      await frame.getByRole("heading", {name: "Reviewed " + kind, exact: true}).waitFor();
    });
    await step(C, "Save and restore: the draft survives a reload", async () => {
      await page.waitForFunction(name => fetch("/api/state").then(r => r.json()).then(st => st.site.draft?.site.pages[0].sections[0].blocks[0].props.title === name), "Reviewed " + kind);
      await page.reload(); await page.waitForFunction(() => window.MAPLESTRUCT_BUILDER?.S.ready);
      assert.equal((await doc()).name, kind);
      assert.equal((await doc()).pages[0].sections[0].blocks[0].props.title, "Reviewed " + kind);
    });
    await step(C, "Approve the design (temporary session copy only)", async () => {
      X.prevHead = await page.evaluate(() => ADEB.state.head);
      await page.click("#propose"); await action("propose"); await action("approve"); await action("confirm-approve");
      await page.waitForFunction(name => window.ADEB.state.site.head?.name === name, kind);
      X.design = await doc();
    });
    if (kind === "team") await step(C, "Rollback to the previous version and back (each as an approved change)", async () => {
      const mine = await page.evaluate(() => ADEB.state.head);
      for (const [to, isTeam] of [[X.prevHead, false], [mine, true]]) {
        await page.evaluate(v => ADEB.act("rollback", {version: v}), to);
        await page.reload(); await page.waitForFunction(() => window.MAPLESTRUCT_BUILDER?.S.ready);
        await action("approve"); await action("confirm-approve");
        await page.waitForFunction(t => (window.ADEB.state.site.head?.name === "team") === t, isTeam);
      }
    });
    // ------------------------------------------------------------------ exported application
    const cwd = path.join(output, kind);
    const cliApp = (args, input) => execFileSync(python, ["app.py", ...args], {cwd, input, encoding: "utf8"});
    await step(C, "Export: ZIP with app, spec and design lock", async () => {
      await page.click("#more");
      assert(await page.locator('[data-act="export-app"]').isEnabled());
      const dl = page.waitForEvent("download"); await action("export-app");
      const zip = path.join(output, kind + ".zip");
      await (await dl).saveAs(zip);
      execFileSync(python, ["-m", "zipfile", "-e", zip, cwd]);
      const spec = JSON.parse(readFileSync(path.join(cwd, "app-spec.json"), "utf8"));
      const lock = createHash("sha256").update(readFileSync(path.join(cwd, "private/design.json"))).digest("hex");
      assert.equal(spec.designLock.sha256, lock);
      assert.deepEqual(spec.pages.map(p => p.id), X.design.pages.map(p => p.id));
      const check = cliApp(["check"]);
      assert.match(check, /Components:/);
    });
    const app = await browser.newPage({viewport: {width: 390, height: 810}});
    app.on("pageerror", e => errors.push(e.message));
    const tabs = [app];
    let origin = "";
    const login = async (tab, name) => {
      await tab.goto(origin); await tab.locator("input[name=name]").fill(name);
      await tab.locator("input[name=password]").fill(password);
      await tab.getByRole("button", {name: "登录", exact: true}).click();
      await tab.locator("#view").waitFor();
    };
    const tab = async name => { const t = await browser.newPage({viewport: {width: 1280, height: 900}}); t.on("pageerror", e => errors.push(e.message)); tabs.push(t); await login(t, name); return t; };
    const state = t => t.evaluate(() => fetch("/api/state").then(r => r.json()));
    const change = async (t, body) => { const st = await state(t); return (await t.request.post(origin + "/api/change", {headers: {"X-App-Request": "1"}, data: {revision: st.revision, ...body}})).status(); };
    const go = async (t, re) => { // after a reload the renderer mounts once the state has arrived
      await t.waitForFunction(() => document.querySelector("[data-block-id]"));
      const st = await state(t), p = st.site.pages.find(p => re.test(p.nav)); assert(p, "page " + re);
      await t.evaluate(id => MAPLESTRUCT_SITE_RENDER.go(id), p.id);
      return p;
    };
    const blockOf = (pg, type) => pg.sections.flatMap(s => s.blocks).filter(b => b.type === type);
    await step(C, "Independent run: server starts; first administrator via the one-time code (A) or CLI", async () => {
      if (kind !== "team") for (const role of K.roles) cliApp(["user", role, "--role", role, "--password-stdin"], password);
      const service = spawn(python, ["-u", "app.py", "serve", "--port", "0"], {cwd, stdio: ["ignore", "pipe", "ignore"]});
      servers.push(service);
      const wait = reader(service);
      origin = (await wait(/^(http:\/\/127\.0\.0\.1:\d+)/m))[1];
      assert.equal((await app.request.get(origin + "/api/state")).status(), 401);
      if (kind === "team") {
        const code = (await wait(/one-time code: (\S+)/))[1];
        await app.goto(origin);
        await app.locator("input[name=code]").fill(code);
        await app.locator("input[name=name]").fill("admin");
        await app.locator("input[name=password]").fill(password);
        await app.getByRole("button", {name: "创建并登录"}).click();
        await app.locator("#view").waitFor();
        for (const role of K.roles.slice(1)) cliApp(["user", role, "--role", role, "--password-stdin"], password);
      } else await login(app, "admin");
      assert.equal((await app.request.get(origin + "/private/design.json")).status(), 404);
    });
    await step(C, "Design = application: pages and components match the approved design", async () => {
      const st = await state(app);
      assert.deepEqual(st.site.pages.map(p => p.nav), X.design.pages.map(p => p.nav));
      await app.getByRole("heading", {name: "Reviewed " + kind}).waitFor();
      const shown = await app.locator("[data-block-id]").evaluateAll(els => els.map(e => e.dataset.blockId));
      const designed = X.design.pages.find(p => p.id === st.site.home || p.id === st.site.pages[0].id).sections.flatMap(s => s.blocks.map(b => b.id));
      assert.deepEqual(shown, designed);
      assert(await app.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), "no sideways scrolling on a phone");
    });
    await step(C, "Roles: each account sees only its pages; hidden data is refused (403)", async () => {
      const low = K.roles.at(-1), t = await tab(low);
      X.low = t;
      const all = (await state(app)).site, mine = (await state(t)).site;
      const expected = X.design.pages.filter(p => !p.roles || !p.roles.length || p.roles.includes(low)).map(p => p.id);
      assert.deepEqual(mine.pages.map(p => p.id), expected);
      const hidden = all.pages.find(p => !expected.includes(p.id));
      assert.equal(await change(t, {block: hidden.sections[0].blocks.find(b => b.type !== "header").id, op: "update"}), 403);
    });
    await step(C, "Records: add, edit, delete, persist across reload and accounts", async () => {
      await go(app, kind === "agent" ? /任务队列/ : /人员登记/);
      const form = app.locator("form[data-component=form]").first();
      await form.locator("input").first().fill("Synthetic record");
      await form.locator("button[type=submit]").click();
      await app.getByText("Synthetic record", {exact: true}).first().waitFor();
      await app.reload(); await go(app, kind === "agent" ? /任务队列/ : /人员登记/);
      await app.getByText("Synthetic record", {exact: true}).first().waitFor();
      const picker = app.getByRole("combobox", {name: "记录", exact: true});
      await picker.selectOption({label: "Synthetic record"});
      await app.getByRole("button", {name: "编辑记录", exact: true}).click();
      await app.locator("dialog input").first().fill("Updated record");
      await app.locator("dialog button[type=submit]").click();
      await app.getByText("Updated record", {exact: true}).first().waitFor();
      await app.reload(); await go(app, kind === "agent" ? /任务队列/ : /人员登记/);
      await app.getByText("Updated record", {exact: true}).first().waitFor();
      await picker.selectOption({label: "Updated record"});
      await app.getByRole("button", {name: "编辑记录", exact: true}).click();
      app.once("dialog", d => d.accept());
      await app.locator("dialog").getByRole("button", {name: "删除", exact: true}).click();
      await app.locator("dialog").waitFor({state: "detached"});
      await app.reload(); await app.locator("#view").waitFor();
      assert.equal(await app.getByText("Updated record", {exact: true}).count(), 0);
    });
    if (kind === "team") {
      await step(C, "Permissions: an employee can read people but not change them (UI and server)", async () => {
        const pg = await go(X.low, /人员登记/);
        await X.low.locator('[data-read-only="role"]').getByText("当前角色只能查看，不能提交。").waitFor();
        assert.equal(await X.low.locator("form[data-component=form]").count(), 0, "no form to submit");
        const form = blockOf(pg, "form")[0];
        assert.equal(await change(X.low, {block: form.id, op: "insert", values: {name: "Not allowed"}}), 403);
        const projects = await go(X.low, /项目/);
        const pf = X.low.locator("form[data-component=form]").first();
        await pf.locator("input").first().fill("Employee project");
        await pf.locator("button[type=submit]").click();
        await X.low.getByText("Employee project", {exact: true}).first().waitFor();
        const mgr = await tab("manager");
        await go(mgr, /项目/); await mgr.getByText("Employee project", {exact: true}).first().waitFor();
        assert(projects);
      });
      await step(C, "Statistics: imported rows ship; app import, SQLite link and DB change recompute figures", async () => {
        await app.reload(); // other accounts just changed data; start from the latest version
        await go(app, /考勤/);
        await app.locator(".kpi-value", {hasText: /^8$/}).first().waitFor();
        assert.deepEqual(await kpis(app), ["1", "8", "8"]);
        await app.locator('input[type=file]').first().setInputFiles(path.join(output, "attendance.xlsx"));
        await until(app, k => k.join() === "2,16,8");
        cliApp(["link-sqlite", "sample-attendance", path.join(output, "attendance.db"), "hours"]);
        await until(app, k => k[1] === "12");
        execFileSync(python, ["-c", "import sqlite3,sys; db=sqlite3.connect(sys.argv[1]); db.execute('update hours set hours=16'); db.commit(); db.close()", path.join(output, "attendance.db")]);
        await until(app, k => k[1] === "16");
        assert.equal(await app.locator('input[type=file]').count(), 0, "a linked database is read-only here");
      });
      await step(C, "Concurrent edits: a page holding old data is refreshed and asked to retry (409), nothing is overwritten", async () => {
        const mgr = tabs.at(-1);
        await go(app, /项目/);
        const form = app.locator("form[data-component=form]").first();
        await form.locator("input").first().fill("Admin project"); // typing pauses the background refresh: this page keeps its data version
        await go(mgr, /项目/);
        const other = mgr.locator("form[data-component=form]").first();
        await other.locator("input").first().fill("Manager project");
        await other.locator("button[type=submit]").click();
        await mgr.getByText("Manager project", {exact: true}).first().waitFor();
        await form.locator("button[type=submit]").click();
        await app.getByText("数据已被其他人更新，页面已刷新为最新内容，请重试。").waitFor();
        await app.getByText("Manager project", {exact: true}).first().waitFor(); // the other person's record, without reloading
        assert.equal(await app.getByText("Admin project", {exact: true}).count(), 0, "the stale submission was not stored");
        await form.locator("input").first().fill("Admin project");
        await form.locator("button[type=submit]").click();
        await app.getByText("Admin project", {exact: true}).first().waitFor();
        await mgr.getByText("Admin project", {exact: true}).first().waitFor({timeout: 15000}); // the other page picks it up by itself
      });
    }
    if (kind === "agent") {
      await step(C, "Registry: Agent, Model, Skill, MCP and Tool from Excel and the form; capability matches", async () => {
        await go(app, /资源/);
        await app.locator('input[type=file]').first().setInputFiles(path.join(output, "resources.xlsx"));
        await app.getByText("Fixture tool", {exact: true}).first().waitFor();
        assert.match(await app.locator(".ade-match").first().innerText(), /Fixture tool/);
        const form = app.locator("form[data-component=form]").first();
        await form.locator("input[name=name]").fill("Form skill");
        await form.locator("select[name=kind]").selectOption("skill");
        await form.locator("button[type=submit]").click();
        await app.getByText("Form skill", {exact: true}).first().waitFor();
        const rows = (await state(app)).site.data.tables.resources.rows;
        assert.deepEqual([...new Set(rows.map(r => r.kind))].sort(), ["agent", "mcp", "model", "skill", "tool"]);
        assert(rows.every(r => r.connection !== "connected"), "nothing claims a live connection");
        const viewer = (await state(X.low)).site;
        const reg = blockOf(viewer.pages.find(p => /资源/.test(p.nav)), "form")[0];
        assert.equal(await change(X.low, {block: reg.id, op: "insert", values: {name: "Viewer agent", kind: "agent"}}), 403);
      });
      await step(C, "Configuration: bindings choose from registered resources", async () => {
        await go(app, /配置/);
        for (const field of ["agent", "model", "skill", "mcp", "tool"]) {
          const selector = app.locator("form select[name=" + field + "]");
          assert(await selector.locator("option").count() > 1);
          await selector.selectOption({index: 1});
        }
        await app.locator("form input[name=name]").fill("Fixture binding");
        await app.locator("form[data-component=form] button[type=submit]").click();
        await app.getByText("Fixture binding", {exact: true}).first().waitFor();
        await app.reload(); await go(app, /配置/); await app.getByText("Fixture binding", {exact: true}).first().waitFor();
      });
      await step(C, "Workflow on the server: parallel Agent steps (manual), merge, approval by role, history", async () => {
        await go(app, /资源/);
        const wf = app.locator('[data-type="workflow"]').first();
        await wf.scrollIntoViewIfNeeded();
        await wf.locator("input").fill("Fixture item");
        await wf.getByRole("button", {name: "发起"}).click();
        await wf.locator('g.current[data-node="Research Agent"]').waitFor();
        assert.match(await wf.innerText(), /未授权 Agent 连接器/);
        await wf.getByRole("button", {name: /记录 Agent 结果/}).first().click();
        await wf.locator('g.current[data-node="Research Agent"], g.current[data-node="Review skill"]').first().waitFor();
        await wf.getByRole("button", {name: /记录 Agent 结果/}).first().click();
        await wf.locator('g.current[data-node="人工审核"]').waitFor();
        const vs = (await state(X.low)).site, vb = blockOf(vs.pages.find(p => /资源/.test(p.nav)), "workflow")[0];
        assert.equal(await change(X.low, {block: vb.id, op: "wf-step", values: {run: vb.props._runs[0].id, node: "人工审核", to: "发布"}}), 403);
        await go(X.low, /资源/); await X.low.getByText(/等待 管理员 处理/).first().waitFor();
        await wf.getByRole("button", {name: "驳回 → 退回修改"}).click();
        await app.reload(); await go(app, /资源/);
        const run = blockOf((await state(app)).site.pages.find(p => /资源/.test(p.nav)), "workflow")[0].props._runs[0];
        assert.equal(run.status, "done");
        const acts = run.history.map(e => e.action);
        assert(acts.includes("manual-complete") && acts.includes("reject"), acts.join());
      });
      await step(C, "Usage and cost: empty means unknown; simulator labelled; provider cost separate; replay ignored", async () => {
        await go(app, /用量/);
        await app.getByText(/尚无用量记录/).first().waitFor();
        assert.deepEqual(await kpis(app), ["0", "—", "—", "—"]);
        assert.match(cliApp(["simulate-usage", "Fixture agent", "--runs", "3"]), /not real costs/);
        await app.waitForFunction(() => document.querySelectorAll(".kpi-value")[0]?.textContent === "3");
        let k = await kpis(app);
        assert.equal(k[2], "—", "no provider-reported cost from a simulator"); assert.match(k[3], /^USD \d/);
        const rows = (await state(app)).site.data.tables.usage.rows;
        assert(rows.every(r => r.source === "simulated" && r.costType === "estimated" && /not a real bill/.test(r.basis)));
        const event = JSON.stringify({agent: "Metered fixture", run_id: "r1", source: "provider-api", tokens: 120, cost: 0.375, currency: "USD", cost_type: "provider-reported"});
        cliApp(["usage-event"], event); cliApp(["usage-event"], event);
        await app.waitForFunction(() => document.querySelectorAll(".kpi-value")[0]?.textContent === "4");
        k = await kpis(app); assert.equal(k[2], "USD 0.375");
        assert.equal(await app.locator('[data-type="chart"] .empty').count(), 0);
        await go(app, /资源/);
        const fixture = (await state(app)).site.data.tables.resources.rows.find(r => r.name === "Fixture agent");
        assert.equal(fixture.connection, "simulated");
        await app.getByText("模拟", {exact: true}).first().waitFor();
        assert.equal((await state(X.low)).site.data.tables.usage, undefined, "viewer has no usage page or data");
      });
    }
    if (kind === "hybrid") {
      const accounts = {};
      await step(C, "Assignments: tasks for people and Agents; figures by assignee type", async () => {
        await go(app, /任务分配/);
        assert.deepEqual(await kpis(app), ["0", "0", "0"]);
        const form = app.locator("form[data-component=form]").first();
        for (const [task, type, who] of [["Draft review", "Agent", "Fixture agent"], ["Check notes", "人员", "Fixture person"]]) {
          await form.locator("input[name=name]").fill(task);
          await form.locator("select[name=assigneeType]").selectOption(type);
          await form.locator("input[name=assignee]").fill(who);
          await form.locator("input[name=due]").fill("2026-12-20");
          await form.locator("button[type=submit]").click();
          await app.getByText(task, {exact: true}).first().waitFor();
        }
        await app.waitForFunction(() => [...document.querySelectorAll(".kpi-value")].map(e => e.textContent).join() === "2,1,1");
        await app.reload(); await go(app, /任务分配/);
        assert.deepEqual(await kpis(app), ["2", "1", "1"]);
      });
      await step(C, "Hybrid workflow: researcher → Agent step (operator) → condition → manager approval", async () => {
        for (const r of ["researcher", "agent-operator", "manager"]) accounts[r] = r === K.roles.at(-1) ? X.low : await tab(r);
        const R = accounts.researcher, O = accounts["agent-operator"], M = accounts.manager;
        for (const t of [R, O, M]) await go(t, /任务分配/);
        const wf = t => t.locator('[data-type="workflow"]').first();
        await wf(R).locator("input").fill("Q4 report");
        await wf(R).getByRole("button", {name: "发起"}).click();
        await wf(R).getByText(/等待 Agent 运维/).first().waitFor();
        await O.reload(); await go(O, /任务分配/);
        await wf(O).getByRole("button", {name: /记录 Agent 结果/}).click();
        await R.reload(); await go(R, /任务分配/);
        await wf(R).getByRole("button", {name: "充分 → 负责人审批"}).click();
        await wf(R).getByText(/等待 经理 处理/).first().waitFor();
        const st = (await state(R)).site, b = blockOf(st.pages.find(p => /任务分配/.test(p.nav)), "workflow")[0];
        assert.equal(await change(R, {block: b.id, op: "wf-step", values: {run: b.props._runs[0].id, node: "负责人审批", to: "归档", decision: "approve"}}), 403);
        await M.reload(); await go(M, /任务分配/);
        await wf(M).getByRole("button", {name: "通过 → 归档"}).click();
        await M.reload(); await go(M, /任务分配/);
        const run = blockOf((await state(M)).site.pages.find(p => /任务分配/.test(p.nav)), "workflow")[0].props._runs[0];
        assert.equal(run.status, "done");
        assert.deepEqual(run.history.filter(e => e.by !== "system").map(e => e.by), ["manager", "researcher", "agent-operator", "researcher"]);
      });
      await step(C, "Business and Agent modules combined; data stays after a server restart", async () => {
        const st = (await state(app)).site;
        for (const re of [/人员登记/, /任务分配/, /资源/, /用量/, /考勤/]) assert(st.pages.some(p => re.test(p.nav)), String(re));
        servers.at(-1).kill();
        const service = spawn(python, ["-u", "app.py", "serve", "--port", "0"], {cwd, stdio: ["ignore", "pipe", "ignore"]});
        servers.push(service);
        origin = (await reader(service)(/^(http:\/\/127\.0\.0\.1:\d+)/m))[1];
        await app.goto(origin); // the session is stored with the data, so it survives a restart (8-hour expiry)
        await app.locator("[data-block-id]").first().waitFor();
        await go(app, /任务分配/);
        assert.deepEqual(await kpis(app), ["2", "1", "1"]);
        const run = blockOf((await state(app)).site.pages.find(p => /任务分配/.test(p.nav)), "workflow")[0].props._runs[0];
        assert.equal(run.status, "done");
      });
    }
    await step(C, "No browser errors", async () => { assert.deepEqual(errors.splice(0), []); });
    for (const t of tabs) await t.close();
    servers.forEach(s => s.kill());
    if (blocked === C) blocked = null;
  }
} finally {
  servers.forEach(s => s.kill()); await browser.close();
  const sum = {};
  for (const r of results) sum[r.status] = (sum[r.status] || 0) + 1;
  for (const r of results) console.log(`[${r.status}] ${r.kase} · ${r.name}${r.note ? " — " + r.note : ""}`);
  console.log("Summary: " + Object.entries(sum).map(([k, v]) => k + " " + v).join(", "));
  writeFileSync(path.join(output, "results.json"), JSON.stringify(results, null, 1));
  if (results.some(r => r.status !== "Passed")) process.exitCode = 1;
}
