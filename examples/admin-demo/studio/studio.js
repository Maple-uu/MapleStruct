/* ADE Design Studio — local, preview-only customization. Working copy → live preview → exported operations.
   The approved design changes only when the exported ops are proposed and accepted in the design session (Python). */
(function () {
  "use strict";
  var ST = window.ADE_STUDIO, E = window.ADE_ENGINE, REG = ST.registry;
  var Q = new URLSearchParams(location.search);
  var LABELS = {dashboard: "Overview", orders: "Orders", request: "Request", schedule: "Schedule", analytics: "Analytics", components: "Components"};
  var LAYER_LABELS = {visual: "Visual language", layout: "Layout system", component: "Components", interaction: "Interaction"};
  var GROUP_LABELS = {visual: "Visual language (colour, type, shape)", layout: "Layout (composition, navigation, spacing)",
    component: "All components", interaction: "Interaction (motion)", colors: "Colours", type: "Typography", shape: "Shape (radius, shadow)",
    spacing: "Spacing and density", nav: "Navigation", cards: "Cards / containers", buttons: "Buttons and badges", table: "Tables",
    kpi: "Key figures", chart: "Charts", form: "Forms", calendar: "Calendar", icons: "Icons"};
  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  function h(tag, attrs) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "text") el.textContent = v; else if (k === "class") el.className = v;
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v); else el.setAttribute(k, v === true ? "" : v);
    });
    for (var i = 2; i < arguments.length; i++) { var c = arguments[i]; if (c === null || c === undefined) continue; (Array.isArray(c) ? c : [c]).forEach(function (x) { el.appendChild(typeof x === "string" ? document.createTextNode(x) : x); }); }
    return el;
  }

  // ---------- working state ----------
  var headCfg = ST.headConfig || null;
  function candidateCfg(id) { var c = ST.candidates.filter(function (x) { return x.candidateId === id; })[0]; return c && {template: c.candidateId, global: clone(c.params), pages: {}, components: {}}; }
  // Phase 08: every design the user can take parts from — recommended candidates and the rest of the library
  function designs() {
    return ST.candidates.map(function (c) { return {id: c.candidateId, name: c.name, params: c.params, kind: "candidate"}; })
      .concat((ST.library || []).map(function (t) { return {id: t.templateId, name: t.name, params: t.params, kind: "library"}; }));
  }
  function designOf(id) { return designs().filter(function (d) { return d.id === id; })[0]; }
  function compatProblems(params) { // mirrors params.check_compat (Python refuses the same combinations)
    var out = [], p = E.normalize(REG, params);
    Object.keys(REG).forEach(function (k) {
      (REG[k].compat || []).forEach(function (c) {
        var when = Object.keys(c.when).every(function (q) { return c.when[q].indexOf(p[q]) >= 0; });
        var hit = Object.keys(c.forbid).some(function (q) { return c.forbid[q].indexOf(p[q]) >= 0; });
        if (when && hit) out.push(c.reason || JSON.stringify(c));
      });
    });
    return out;
  }
  var startId = (Q.get("candidate") || "").replace(/[^a-z0-9-]/g, "");
  var W = clone((startId && candidateCfg(startId)) || headCfg || candidateCfg(ST.candidates[0].candidateId));
  W.pages = W.pages || {}; W.components = W.components || {};
  var past = [], future = [], scope = "global", viewport = 1440, route = "dashboard", lastAck = null, compiled = null;

  function locksFor(param, sc) {
    return ST.locks.filter(function (l) { return l.param === param && (l.scope === "global" || l.scope === sc || sc === "global"); });
  }
  function bucket(sc, create) {
    if (sc === "global") return W.global;
    var kind = sc.split(":")[0] === "page" ? "pages" : "components", name = sc.split(":")[1];
    if (!W[kind][name] && create) W[kind][name] = {};
    return W[kind][name] || {};
  }
  function setParam(param, value) {
    past.push(clone(W)); future = [];
    if (scope === "global") W.global[param] = value;
    else {
      var b = bucket(scope, true);
      if (value === "" || value === null) delete b[param]; else b[param] = value;
      var kind = scope.split(":")[0] === "page" ? "pages" : "components", name = scope.split(":")[1];
      if (!Object.keys(W[kind][name]).length) delete W[kind][name];
    }
    update();
  }
  function selectTemplate(id) {
    var c = candidateCfg(id); if (!c) return;
    past.push(clone(W)); future = [];
    var kept = [];
    W.template = id; W.global = c.global;
    ST.locks.filter(function (l) { return l.scope === "global"; }).forEach(function (l) { W.global[l.param] = l.value; kept.push(l.param); });
    keptNote = kept.length ? "Kept locked values: " + kept.join(", ") : "";
    update(); drawPanel();
  }
  var keptNote = "";
  // Phase 08: take one layer or component group from another design ("Meridian, but Command's colours and Ledger's table")
  function takeFrom(id, group) {
    var d = designOf(id); if (!d) return null;
    var keys = (ST.groups && ST.groups[group]) || (REG[group] ? [group] : []);
    var src = E.normalize(REG, d.params), taken = [], kept = [];
    past.push(clone(W)); future = [];
    keys.forEach(function (k) {
      if (ST.locks.some(function (l) { return l.param === k && l.scope === "global"; })) { kept.push(k); return; }
      W.global[k] = src[k]; taken.push(k);
    });
    W.mix = (W.mix || []).concat([{from: id, part: group, params: taken}]);
    var bad = compatProblems(W.global);
    keptNote = "Took " + (GROUP_LABELS[group] || group) + " from " + d.name + (kept.length ? "; kept locked: " + kept.join(", ") : "") +
      (bad.length ? "; NOT ACCEPTABLE: " + bad.join("; ") : "");
    update(); drawPanel();
    return {taken: taken, kept: kept, problems: bad};
  }
  // ---------- diff + export (ops are relative to the approved head) ----------
  function resolvedAll(cfg) {
    var out = {global: E.resolve(REG, cfg, "global")};
    E.scopes(cfg).forEach(function (sc) { out[sc] = E.resolve(REG, cfg, sc); });
    return out;
  }
  function diff() {
    var a = headCfg ? resolvedAll(headCfg) : {}, b = resolvedAll(W), rows = [];
    var all = Object.keys(Object.assign({}, a, b)).sort(function (x, y) { return x === "global" ? -1 : y === "global" ? 1 : x < y ? -1 : 1; });
    all.forEach(function (sc) {
      var va = a[sc] || a.global || {}, vb = b[sc] || b.global;
      Object.keys(REG).forEach(function (k) { if (va[k] !== vb[k]) rows.push({scope: sc, param: k, from: va[k], to: vb[k]}); });
    });
    return rows;
  }
  function ops() {
    var out = [], hg = headCfg ? E.normalize(REG, headCfg.global) : {}, wg = E.normalize(REG, W.global);
    Object.keys(REG).forEach(function (k) { if (hg[k] !== wg[k]) out.push({scope: "global", param: k, value: wg[k]}); });
    ["pages", "components"].forEach(function (kind) {
      var hk = (headCfg && headCfg[kind]) || {}, wk = W[kind] || {}, prefix = kind === "pages" ? "page:" : "component:";
      Object.keys(Object.assign({}, hk, wk)).sort().forEach(function (name) {
        var ho = hk[name] || {}, wo = wk[name] || {};
        Object.keys(Object.assign({}, ho, wo)).forEach(function (k) {
          if (ho[k] !== wo[k]) out.push({scope: prefix + name, param: k, value: k in wo ? wo[k] : null});
        });
      });
    });
    return out;
  }
  function exportDoc() {
    return {schema: "ade.studio-export/0.1", base: ST.head, basedOnTemplate: W.template, mixedFrom: W.mix || [], note: "Studio customization", ops: ops()};
  }

  // ---------- preview ----------
  var frame, beforeFrame, cmpOn = false, beforeVer = ST.head, pvScenario = "", pvLang = "";
  function siteQuery(extra) {
    return "../site/index.html?" + extra + (pvScenario ? "&scenario=" + pvScenario : "") + (pvLang ? "&lang=" + pvLang : "") + "#/" + route;
  }
  function fitFrames() { // honest viewport: the iframe gets the chosen width and is scaled down to fit, never squeezed
    var wrap = document.querySelector(".frame-wrap"); if (!wrap) return;
    var panes = Array.prototype.filter.call(wrap.querySelectorAll(".pane"), function (p) { return !p.hidden; });
    panes.forEach(function (pane) {
      var box = pane.querySelector(".pane-box"), ifr = box.querySelector("iframe");
      var s = Math.min(1, box.clientWidth / viewport), hgt = box.clientHeight / s;
      ifr.style.width = viewport + "px"; ifr.style.height = Math.round(hgt) + "px"; ifr.style.transform = "scale(" + s + ")";
      pane.setAttribute("data-scale", s.toFixed(3));
    });
  }
  function reloadFrames() {
    lastAck = null;
    frame.setAttribute("src", siteQuery("embed=studio"));
    if (beforeFrame) beforeFrame.setAttribute("src", siteQuery(beforeVer ? "version=" + beforeVer : "embed=none"));
    status();
  }
  function post(msg) { if (frame && frame.contentWindow) frame.contentWindow.postMessage(Object.assign({adeStudio: 1}, msg), "*"); }
  window.addEventListener("message", function (e) { if (frame && e.source === frame.contentWindow && e.data && e.data.adeStudioAck) { lastAck = e.data.adeStudioAck; status(); } });
  function update() {
    try { compiled = E.compile(REG, W); } catch (err) { compiled = {css: "", contrast: [], failures: [{fg: String(err.message)}]}; }
    post({css: compiled.css});
    status(); drawDiff();
    var u = document.getElementById("undo"), r = document.getElementById("redo");
    if (u) u.disabled = !past.length;
    if (r) r.disabled = !future.length;
  }

  // ---------- UI ----------
  var root = document.getElementById("studio"), panel, statusEl, diffEl, exportEl, controlsEl, rememberEl, prefDraftEl;
  // ---------- Phase 06: explicit preferences (a moved control is never recorded; only ticked changes, on request) ----------
  var PERS = ST.personal || null, CTX = ST.context || {};
  var prefDraft = {schema: "ade.feedback-draft/1", page: "studio", events: []};
  function prefSubject(extra) {
    var s = {user: CTX.user, org: CTX.org, project: CTX.project};
    if (PERS && PERS.context && PERS.context.context) s.context = PERS.context.context;
    return Object.assign(s, extra || {});
  }
  function showPrefDraft() {
    if (!prefDraftEl) return;
    prefDraftEl.value = JSON.stringify(prefDraft, null, 1);
    document.getElementById("pref-status").textContent = prefDraft.events.length + " item(s) in the feedback draft.";
  }
  function drawRemember() {
    if (!rememberEl) return;
    while (rememberEl.firstChild) rememberEl.removeChild(rememberEl.firstChild);
    var o = ops().filter(function (x) { return x.value !== null; });
    if (!o.length) { rememberEl.appendChild(h("li", {text: "No changes to remember."})); return; }
    o.forEach(function (x, i) {
      var id = "rem-" + i;
      rememberEl.appendChild(h("li", null, h("input", {type: "checkbox", id: id, "class": "rem", "data-scope": x.scope, "data-param": x.param,
        "data-value": JSON.stringify(x.value)}), h("label", {"for": id, text: " " + x.scope + " · " + x.param + " = " + x.value})));
    });
  }
  function addRemembered() {
    var level = document.getElementById("pref-scope").value;
    Array.prototype.forEach.call(document.querySelectorAll(".rem"), function (c) {
      if (!c.checked) return;
      var sc = c.getAttribute("data-scope"), kind = sc.split(":")[0], name = sc.split(":")[1], extra = {}, lv = level;
      if (kind === "page" || kind === "component") { extra[kind] = name; lv = kind; }
      prefDraft.events.push({type: "preference-stated", subject: prefSubject(extra), appliesTo: lv, param: c.getAttribute("data-param"),
        value: JSON.parse(c.getAttribute("data-value")), polarity: "like", source: "user", explicit: true, persistence: "long-term"});
      c.checked = false;
    });
    showPrefDraft();
  }
  function status() {
    if (!statusEl) return;
    var bad = compatProblems(W.global);
    E.scopes(W).forEach(function (sc) { bad = bad.concat(compatProblems(E.resolve(REG, W, sc))); });
    var f = compiled.failures.length + bad.length, texts = compiled.contrast.filter(function (r) { return r.min >= 4.5; });
    var min = texts.length ? Math.min.apply(null, texts.map(function (r) { return r.ratio; })) : 0;
    statusEl.className = "status" + (f ? " bad" : "");
    statusEl.textContent = (f ? f + " problem(s) — this design cannot be accepted" + (bad.length ? ": " + bad.join("; ") : " (contrast)") : "Contrast: " + compiled.contrast.length +
      " WCAG checks pass (lowest text pair " + min.toFixed(2) + ")") + " · preview " + (lastAck || "loading") + (keptNote ? " · " + keptNote : "");
  }
  function drawDiff() {
    if (!diffEl) return;
    while (diffEl.firstChild) diffEl.removeChild(diffEl.firstChild);
    var d = diff();
    if (!d.length) diffEl.appendChild(h("li", {text: "No changes from the approved design" + (ST.head ? " (" + ST.head + ")" : "")}));
    d.slice(0, 40).forEach(function (r) { diffEl.appendChild(h("li", null, h("code", {text: r.scope}), " " + r.param + ": " + r.from + " → " + r.to)); });
    if (d.length > 40) diffEl.appendChild(h("li", {text: "… " + (d.length - 40) + " more"}));
    exportEl.value = JSON.stringify(exportDoc(), null, 2);
    drawRemember();
  }
  function control(param) {
    var spec = REG[param], id = "p-" + param, globalOnly = scope !== "global" && (spec.scopes ? spec.scopes.indexOf(scope.split(":")[0]) < 0 : !spec.scopable);
    var locks = locksFor(param, scope), locked = locks.length > 0;
    var cur = E.resolve(REG, W, scope)[param], own = scope === "global" ? cur : (bucket(scope, false)[param]);
    var row = h("div", {"class": "row" + (locked ? " locked" : ""), "data-param": param});
    row.appendChild(h("label", {"for": id, text: spec.label}));
    var dis = locked || globalOnly;
    if (spec.values === "hex") {
      var txt = h("input", {type: "text", id: id, value: cur, disabled: dis, "aria-describedby": id + "-why",
        onchange: function (e) { if (/^#[0-9a-fA-F]{6}$/.test(e.target.value)) setParam(param, e.target.value.toLowerCase()); else e.target.value = cur; }});
      var pick = h("input", {type: "color", value: cur, disabled: dis, "aria-label": spec.label + " picker", onchange: function (e) { setParam(param, e.target.value.toLowerCase()); drawPanel(); }});
      row.appendChild(h("div", {"class": "color"}, pick, txt));
    } else if (spec.control === "range") { // Phase 03.2: integer parameters declared with a range control
      var rng = h("input", {type: "range", id: id, min: spec.min, max: spec.max, step: spec.step || 1, value: cur, disabled: dis,
        "aria-describedby": id + "-why", "aria-valuetext": String(cur), onchange: function (e) { setParam(param, Number(e.target.value)); }});
      row.appendChild(h("div", {"class": "range"}, rng, h("output", {"for": id, text: String(cur)})));
    } else {
      var sel = h("select", {id: id, disabled: dis, "aria-describedby": id + "-why", onchange: function (e) {
        var v = e.target.value; setParam(param, v === "" ? "" : (typeof spec.values[0] === "number" ? Number(v) : v)); }});
      if (scope !== "global") sel.appendChild(h("option", {value: "", text: "inherit (" + E.resolve(REG, W, "global")[param] + ")", selected: own === undefined}));
      spec.values.forEach(function (v) { sel.appendChild(h("option", {value: String(v), text: String(v), selected: own !== undefined && String(own) === String(v)})); });
      row.appendChild(sel);
    }
    var why = locked ? locks.map(function (l) { return l.lockId + ": " + l.scope + " = " + l.value + " — " + l.reason; }).join("; ")
                     : globalOnly ? (spec.scopes && spec.scopes.length > 1 ? "Allowed scopes: " + spec.scopes.join(", ") : "Global-only: set it with scope Global") : "";
    row.appendChild(h("span", {"class": "why", id: id + "-why", text: why}));
    return row;
  }
  function drawPanel() {
    while (controlsEl.firstChild) controlsEl.removeChild(controlsEl.firstChild);
    var byLayer = {};
    Object.keys(REG).forEach(function (k) { var ly = REG[k].layer || "component"; (byLayer[ly] = byLayer[ly] || []).push(k); });
    ["visual", "layout", "component", "interaction"].concat(Object.keys(byLayer).filter(function (l) { return !LAYER_LABELS[l]; })).forEach(function (ly) {
      if (!byLayer[ly]) return;
      var fs = h("fieldset", {"class": "layer", "data-layer": ly}, h("legend", {text: LAYER_LABELS[ly] || ly}));
      if (ST.layers && ST.layers[ly]) fs.appendChild(h("p", {"class": "note", text: ST.layers[ly]}));
      byLayer[ly].forEach(function (k) { fs.appendChild(control(k)); });
      controlsEl.appendChild(fs);
    });
    document.getElementById("tpl").value = ST.candidates.some(function (c) { return c.candidateId === W.template; }) ? W.template : "";
    document.getElementById("undo").disabled = !past.length; document.getElementById("redo").disabled = !future.length;
  }
  function prefPanel() {
    rememberEl = h("ul", {"class": "diff", id: "remember"});
    prefDraftEl = h("textarea", {id: "pref-draft", readonly: true, "aria-label": "Feedback draft (JSON)"});
    var hasCtx = !!(PERS && PERS.context && PERS.context.context);
    var items = PERS && PERS.items && PERS.items.length ? h("ul", {"class": "diff", id: "pref-items"}, PERS.items.map(function (it) {
      var where = it.scope.level + (it.scope.page ? " " + it.scope.page : "") + (it.scope.component ? " " + it.scope.component : "") + (it.scope.context ? " " + it.scope.context : "");
      return h("li", null, it.param + " " + (it.polarity === "dislike" ? "≠ " : "= ") + it.value + " · " + it.kind + " (" + it.status + ", " + it.confidence + ") · " + where + " ",
        h("button", {"class": "pref-revoke", onclick: function (e) {
          var ev = {type: "preference-revoked", subject: prefSubject(it.scope.page ? {page: it.scope.page} : it.scope.component ? {component: it.scope.component} : {}),
            appliesTo: it.scope.level, source: "user", explicit: true, persistence: "long-term",
            refs: it.kind === "explicit" && it.events.length === 1 ? {revokes: it.events[0]} : {item: {param: it.param, scope: it.scope}}};
          prefDraft.events.push(ev); e.currentTarget.disabled = true; e.currentTarget.textContent = "Revoked (in draft)"; showPrefDraft(); }}, "Revoke"));
    })) : h("p", {"class": "note", text: PERS ? "No stored preferences yet." : "No personal profile attached (standard recommendation)."});
    var learn = PERS ? h("p", {"class": "note"}, "Automatic learning: " + PERS.learning + " (" + PERS.dataClass + " data). ",
      h("button", {id: "pref-learning", onclick: function (e) { prefDraft.settings = {learning: PERS.learning === "on" ? "off" : "on"};
        e.currentTarget.textContent = "Learning → " + prefDraft.settings.learning + " (in draft)"; showPrefDraft(); }}, "Turn learning " + (PERS.learning === "on" ? "off" : "on"))) : null;
    return h("section", {"class": "prefs", "aria-labelledby": "pref-h"},
      h("h2", {id: "pref-h", text: "Remember as a preference"}),
      h("p", {"class": "note", text: "Moving a control is never recorded. Tick the changes you want ADE to remember as your stated preference; " +
        "page and component changes stay on that page/component. Nothing is saved until your agent adds the draft (after asking you)."}),
      rememberEl,
      h("div", {"class": "row"}, h("label", {"for": "pref-scope", text: "Applies to"}),
        h("select", {id: "pref-scope"}, h("option", {value: "project", text: "This project"}),
          hasCtx ? h("option", {value: "context", text: "Sites of this kind"}) : null, h("option", {value: "user", text: "All my projects"}))),
      h("div", {"class": "bar"}, h("button", {id: "pref-add", onclick: addRemembered}, "Add ticked to feedback draft")),
      h("h2", {text: "Your preferences"}), items, learn,
      h("p", {id: "pref-status", role: "status", "aria-live": "polite", "class": "note"}), prefDraftEl,
      h("div", {"class": "bar"}, h("button", {id: "pref-copy", onclick: function () {
        var st = document.getElementById("pref-status");
        var text = "Please save this design feedback from the ADE Studio (show me what will be saved first):\n" + prefDraftEl.value;
        var fallback = function () { prefDraftEl.select(); st.textContent = "Select-all is active: press Ctrl+C."; };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () { st.textContent = "Copied. Paste it into your conversation with the agent."; }, fallback);
        } else { fallback(); } }}, "Copy for your agent"),
        h("button", {onclick: function () {
        var a = h("a", {href: URL.createObjectURL(new Blob([prefDraftEl.value], {type: "application/json"})), download: "studio-feedback.json"});
        document.body.appendChild(a); a.click(); a.remove(); }}, "Download feedback draft")),
      h("p", {"class": "note", text: "Nothing is saved by this page. Paste the copied draft to your agent: it shows what would be saved and asks first (ade design feedback add default -)."}));
  }
  function build() {
    var scopeSel = h("select", {id: "scope", onchange: function (e) { scope = e.target.value; drawPanel(); }},
      h("option", {value: "global", text: "Global (whole site)"}),
      ST.pages.map(function (p) { return h("option", {value: "page:" + p, text: "Page: " + (LABELS[p] || p)}); }),
      ST.components.map(function (c) { return h("option", {value: "component:" + c, text: "Component: " + c}); }));
    var tpl = h("select", {id: "tpl", onchange: function (e) { if (e.target.value) selectTemplate(e.target.value); }},
      h("option", {value: "", text: "(custom / approved)"}),
      ST.candidates.map(function (c) { return h("option", {value: c.candidateId, text: c.name}); }));
    controlsEl = h("div", {id: "controls"});
    statusEl = h("p", {"class": "status", role: "status", "aria-live": "polite"});
    diffEl = h("ul", {"class": "diff", id: "diff"});
    exportEl = h("textarea", {id: "export", readonly: true, "aria-label": "Exported change (JSON operations)"});
    panel = h("aside", {"class": "panel", "aria-label": "Design controls"},
      h("h1", {text: "Design Studio"}),
      h("p", {"class": "note", text: "Preview only. Approved design: " + (ST.head || "none") + (ST.pending ? " · pending change " + ST.pending.changeId + " exists" : "") + "."}),
      h("div", {"class": "row"}, h("label", {"for": "tpl", text: "Base template"}), tpl),
      h("div", {"class": "row"}, h("label", {"for": "scope", text: "Scope"}), scopeSel),
      h("p", {"class": "note", text: "Page and component scopes re-declare tokens only inside that page/component, so other pages are untouched."}),
      ST.pending && ST.pending.config ? h("div", {"class": "bar"}, h("button", {id: "load-pending", onclick: function () {
        past.push(clone(W)); future = []; W = clone(ST.pending.config); W.pages = W.pages || {}; W.components = W.components || {};
        keptNote = "Loaded pending change " + ST.pending.changeId + (ST.pending.source ? " (" + ST.pending.source + ")" : ""); update(); drawPanel(); }},
        "Continue from pending change " + ST.pending.changeId)) : null,
      h("h2", {text: "Mix designs"}),
      h("p", {"class": "note", text: "Take one part from another design; everything else stays. Locked values are kept; combinations the session would refuse are flagged."}),
      h("div", {"class": "row"}, h("label", {"for": "take-from", text: "From design"}), h("select", {id: "take-from"},
        h("optgroup", {label: "Recommended"}, ST.candidates.map(function (c) { return h("option", {value: c.candidateId, text: c.name}); })),
        (ST.library || []).length ? h("optgroup", {label: "More directions"}, ST.library.map(function (t) { return h("option", {value: t.templateId, text: t.name}); })) : null)),
      h("div", {"class": "row"}, h("label", {"for": "take-part", text: "Take"}), h("select", {id: "take-part"},
        Object.keys(ST.groups || {}).map(function (g) { return h("option", {value: g, text: GROUP_LABELS[g] || g}); }))),
      h("div", {"class": "bar"}, h("button", {id: "take-btn", onclick: function () { takeFrom(document.getElementById("take-from").value, document.getElementById("take-part").value); }}, "Take this part")),
      h("h2", {text: "Parameters"}), controlsEl,
      h("div", {"class": "bar"},
        h("button", {id: "undo", onclick: function () { if (past.length) { future.push(clone(W)); W = past.pop(); update(); drawPanel(); } }}, "Undo"),
        h("button", {id: "redo", onclick: function () { if (future.length) { past.push(clone(W)); W = future.pop(); update(); drawPanel(); } }}, "Redo"),
        h("button", {onclick: function () { past.push(clone(W)); W = clone(headCfg || W); W.pages = W.pages || {}; W.components = W.components || {}; keptNote = ""; update(); drawPanel(); }}, "Reset to approved")),
      statusEl, h("h2", {text: "Changes vs approved"}), diffEl,
      h("h2", {text: "Describe a change in words"}),
      h("p", {"class": "note", text: "Write what you want, e.g. “keep the colours and fonts, make only the purchase table more compact”. " +
        "Your agent turns it into a pending change (only the parts you name change); reopen the Studio and continue from it."}),
      h("textarea", {id: "nl-text", "aria-label": "Describe a design change", "class": "nl"}),
      h("div", {"class": "bar"}, h("button", {id: "nl-copy", onclick: function () {
        var txt = document.getElementById("nl-text").value.trim(); if (!txt) return;
        var msg = "Please propose this design change and show me the preview before anything is accepted:\n\"" + txt + "\"\n" +
          "(ADE: ade design session propose " + (ST.sessionHint || "<session>") + " --nl \"" + txt.replace(/"/g, "'") + "\")";
        document.getElementById("nl-out").textContent = msg;
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(msg).then(function () {}, function () {}); }}, "Copy for your agent")),
      h("p", {id: "nl-out", "class": "note", role: "status", "aria-live": "polite"}),
      h("h2", {text: "History"}), h("ul", {"class": "diff", id: "history"}, (ST.versions || []).slice().reverse().map(function (v) {
        return h("li", null, h("b", {text: v.versionId + (v.versionId === ST.head ? " (current)" : "")}), " " + (v.template || "") +
          (v.userConfirmed === false ? " · not confirmed by you" : "") + " ",
          h("button", {"class": "hist-before", "data-ver": v.versionId, onclick: function () { beforeVer = v.versionId; setCompare(true); }}, "Compare"),
          " ", h("button", {"class": "hist-start", "data-ver": v.versionId, onclick: function () {
            past.push(clone(W)); future = []; W = clone(v.config); W.pages = W.pages || {}; W.components = W.components || {};
            keptNote = "Started from " + v.versionId + " (preview only)"; update(); drawPanel(); }}, "Start from it"));
      })),
      h("h2", {text: "Export"}),
      h("p", {"class": "note"}, "Save as a file, then: ", h("code", {text: "python scripts/ade.py design session propose examples/admin-demo/design-session --ops <file>"}),
        " → preview → ", h("code", {text: "accept"}), " (only after you approve)."),
      exportEl,
      h("div", {"class": "bar"},
        h("button", {onclick: function () { exportEl.select(); try { document.execCommand("copy"); } catch (e) { /* clipboard unavailable */ } }}, "Copy"),
        h("button", {"class": "primary", onclick: function () {
          var a = h("a", {href: URL.createObjectURL(new Blob([exportEl.value], {type: "application/json"})), download: "studio-change.json"});
          document.body.appendChild(a); a.click(); a.remove(); }}, "Download JSON")),
      prefPanel());
    var pageBtns = Object.keys(LABELS).map(function (p) {
      return h("button", {"aria-pressed": String(p === route), "data-route": p, onclick: function () {
        route = p; post({route: p}); if (cmpOn) beforeFrame.setAttribute("src", siteQuery("version=" + beforeVer)); Array.prototype.forEach.call(document.querySelectorAll("[data-route]"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-route") === p)); }); }}, LABELS[p]);
    });
    var vpBtns = [[1440, "Desktop"], [768, "Tablet"], [390, "Phone"]].map(function (v) {
      return h("button", {"aria-pressed": String(v[0] === viewport), "data-vp": v[0], onclick: function () {
        viewport = v[0]; fitFrames(); Array.prototype.forEach.call(document.querySelectorAll("[data-vp]"), function (b) { b.setAttribute("aria-pressed", String(+b.getAttribute("data-vp") === v[0])); }); }}, v[1] + " " + v[0]);
    });
    var scen = h("select", {id: "pv-scenario", "aria-label": "Preview content", onchange: function (e) { pvScenario = e.target.value; reloadFrames(); }},
      [["", "Content: site default"], ["procurement", "Procurement"], ["lab", "Research lab"], ["company", "Small company"], ["project", "Projects"],
       ["analytics", "Data analytics"], ["cms", "Content (CMS)"]].map(function (o) { return h("option", {value: o[0], text: o[1]}); }));
    var lang = h("select", {id: "pv-lang", "aria-label": "Preview language", onchange: function (e) { pvLang = e.target.value; reloadFrames(); }},
      [["", "Language: default"], ["en", "English"], ["zh", "中文"]].map(function (o) { return h("option", {value: o[0], text: o[1]}); }));
    var cmpBtn = h("button", {id: "cmp-toggle", "aria-pressed": "false", onclick: function () { setCompare(!cmpOn); }}, "Before / after");
    frame = h("iframe", {title: "Live preview: working copy", src: siteQuery("embed=studio")});
    frame.addEventListener("load", function () { post({css: compiled.css}); });
    beforeFrame = h("iframe", {title: "Preview: approved version", "data-role": "before"});
    var beforePane = h("div", {"class": "pane", hidden: true}, h("p", {"class": "pane-label", id: "before-label"}), h("div", {"class": "pane-box"}, beforeFrame));
    var workPane = h("div", {"class": "pane"}, h("p", {"class": "pane-label", id: "work-label", text: "Working copy (not saved)"}), h("div", {"class": "pane-box"}, frame));
    var stage = h("section", {"class": "stage", "aria-label": "Preview"}, h("div", {"class": "stage-bar"}, pageBtns, h("span", {"class": "spacer"}), scen, lang, cmpBtn, vpBtns),
      h("div", {"class": "frame-wrap"}, beforePane, workPane));
    root.appendChild(panel); root.appendChild(stage);
    drawPanel(); update(); showPrefDraft(); setTimeout(fitFrames, 0);
    window.addEventListener("resize", fitFrames);
    if (window.ResizeObserver) new ResizeObserver(function () { fitFrames(); }).observe(document.querySelector(".frame-wrap")); // layout settles after fonts load
  }
  function setCompare(onOff) {
    cmpOn = !!onOff && !!beforeVer;
    var pane = beforeFrame.closest(".pane");
    pane.hidden = !cmpOn;
    document.getElementById("cmp-toggle").setAttribute("aria-pressed", String(cmpOn));
    document.getElementById("before-label").textContent = cmpOn ? "Before: " + beforeVer + (beforeVer === ST.head ? " (current approved)" : " (history)") : "";
    if (cmpOn) beforeFrame.setAttribute("src", siteQuery("version=" + beforeVer));
    fitFrames();
  }
  build();

  // ---------- self-test (tests/test_demo_browser.py) ----------
  if (/[?&]selftest=1/.test(location.search)) {
    var R = [];
    var ok = function (n, c, i) { R.push({check: n, pass: !!c, info: i || ""}); };
    ST.parity.forEach(function (pc, i) {
      var js = E.compile(REG, pc.config).css, py = pc.css;
      var a = js.split("\n"), b = py.split("\n"), j = 0; while (j < a.length && a[j] === b[j]) j++;
      ok("parity:" + (pc.config.template || i), js === py, js === py ? "" : "line " + (j + 1) + " js=" + a[j] + " py=" + b[j]);
    });
    ST.candidates.forEach(function (c) { ok("candidate-contrast:" + c.candidateId, E.compile(REG, candidateCfg(c.candidateId)).failures.length === 0, ""); });
    var sel = function (p) { return document.getElementById("p-" + p); };
    var fire = function (el, v) { el.value = v; el.dispatchEvent(new Event("change")); };
    scope = "global"; drawPanel();
    fire(sel("radius"), "large");
    ok("control-updates-config", W.global.radius === "large" && compiled.css.indexOf("--ade-radius-sm: 10px;") > 0, "");
    ok("export-has-op", exportDoc().ops.some(function (o) { return o.scope === "global" && o.param === "radius" && o.value === "large"; }), "");
    document.getElementById("undo").click();
    ok("local-undo", W.global.radius === (headCfg ? E.normalize(REG, headCfg.global).radius : W.global.radius), "radius=" + W.global.radius);
    document.getElementById("redo").click();
    ok("local-redo", W.global.radius === "large", "");
    fire(document.getElementById("scope"), "page:orders");
    fire(sel("density"), "spacious");
    var rootRow = /:root \{[\s\S]*?--ade-size-row: (\d+)px/.exec(compiled.css)[1];
    ok("page-scope-isolated", /\[data-page="orders"\] \{[^}]*--ade-size-row: 48px;/.test(compiled.css) && rootRow !== "48", "root row " + rootRow + "px");
    ok("global-only-disabled-in-page-scope", sel("theme").disabled && !sel("density").disabled, "");
    ST.locks.push({lockId: "L-TEST", scope: "global", param: "accent", value: "#3b5bdb", reason: "self-test"});
    drawPanel();
    ok("locked-control-disabled", document.getElementById("p-accent").disabled, "");
    ST.locks.pop(); fire(document.getElementById("scope"), "global");
    ok("control-moves-not-recorded", prefDraft.events.length === 0, "events=" + prefDraft.events.length);
    var rem = document.querySelectorAll(".rem");
    ok("changes-listed-for-remembering", rem.length >= 2, "rows=" + rem.length);
    var pageRow = Array.prototype.filter.call(rem, function (c) { return c.getAttribute("data-scope") === "page:orders"; })[0];
    if (pageRow) pageRow.checked = true;
    document.getElementById("pref-add").click();
    var pe = prefDraft.events[0];
    ok("ticked-change-becomes-explicit-preference", prefDraft.events.length === 1 && pe.type === "preference-stated" && pe.explicit === true &&
       pe.appliesTo === "page" && pe.subject.page === "orders" && pe.param === "density" && pe.value === "spacious", JSON.stringify(pe));
    // Phase 08: layers, mixing, before/after, history, words
    ok("controls-grouped-by-layer", document.querySelectorAll("#controls fieldset.layer").length >= 3 &&
       !!document.querySelector('fieldset[data-layer="component"] #p-table_layout'), "");
    var other = designs().filter(function (d) { return E.normalize(REG, d.params).accent !== E.normalize(REG, W.global).accent &&
      E.normalize(REG, d.params).layout !== E.normalize(REG, W.global).layout; })[0];
    if (other) {
      var layoutBefore = W.global.layout, navBefore = E.normalize(REG, W.global).nav;
      var r = takeFrom(other.id, "colors");
      ok("take-colours-only", E.normalize(REG, W.global).accent === E.normalize(REG, other.params).accent && W.global.layout === layoutBefore &&
         E.normalize(REG, W.global).nav === navBefore && r.taken.indexOf("accent") >= 0, other.id);
      ok("mix-exported", exportDoc().mixedFrom.length === 1 && exportDoc().ops.some(function (o) { return o.param === "accent"; }), "");
      document.getElementById("undo").click();
    }
    var tableOnly = takeFrom((designs().filter(function (d) { return E.normalize(REG, d.params).table_layout !== E.normalize(REG, W.global).table_layout; })[0] || designs()[0]).id, "table");
    ok("take-component-group", tableOnly.taken.join() === "table,table_layout", tableOnly.taken.join());
    document.getElementById("undo").click();
    var savedLayout = W.global.layout, savedTL = W.global.table_layout;
    W.global.layout = "stack"; W.global.table_layout = "split";
    ok("incompatible-mix-flagged", compatProblems(W.global).length === 1, "");
    W.global.layout = savedLayout; if (savedTL === undefined) delete W.global.table_layout; else W.global.table_layout = savedTL; update();
    if (ST.head) {
      setCompare(true);
      ok("before-after-two-panes", !beforeFrame.closest(".pane").hidden && /version=/.test(beforeFrame.getAttribute("src")) && document.querySelectorAll(".pane:not([hidden]) iframe").length === 2, "");
      setCompare(false);
    }
    ok("history-listed", document.querySelectorAll("#history li").length === (ST.versions || []).length, "");
    fire(document.getElementById("pv-scenario"), "lab");
    ok("preview-content-switch", /scenario=lab/.test(frame.getAttribute("src")), frame.getAttribute("src"));
    document.getElementById("nl-text").value = "keep the colours and fonts, make only the purchase table more compact";
    document.getElementById("nl-copy").click();
    ok("words-go-to-agent-not-applied", /session propose/.test(document.getElementById("nl-out").textContent) && prefDraft.events.length === 1, "");
    setTimeout(function () {
      ok("preview-applied-in-iframe", lastAck === "applied", "ack=" + lastAck);
      var pass = R.every(function (x) { return x.pass; });
      document.body.appendChild(h("pre", {id: "ade-selftest", "data-result": pass ? "PASS" : "FAIL", text: JSON.stringify({viewport: [innerWidth, innerHeight], results: R})}));
      document.title = "SELFTEST:" + (pass ? "PASS" : "FAIL");
    }, 2500);
  }
})();
