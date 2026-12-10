/* MapleStruct Workspace (Phase 08.1) — interactive design workspace on top of the MapleStruct design session.
   Everything here is local and deterministic: selection, drag & drop, spans, ordering, decorations, parameter edits,
   undo/redo, preview, comparison, evaluation. Writes go to the local server, which stores them in the session
   (draft → pending → approved). Nothing is approved without the user's click in an explicit confirmation dialog. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var clone = function (x) { return x === undefined ? undefined : JSON.parse(JSON.stringify(x)); };
  var clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
  var LCSS = window.ADE_LAYOUT_CSS;
  var DEVICES = ["desktop", "tablet", "mobile"];

  // ---------------------------------------------------------------- DOM helpers + icons
  var ICONS = {
    cursor: "M5 3l13 7.5-5.6 1.7L10 18z", hand: "M8 13V5.5a1.5 1.5 0 0 1 3 0V12m0-1V4.5a1.5 1.5 0 0 1 3 0V12m0-6.5a1.5 1.5 0 0 1 3 0V14a6 6 0 0 1-6 6h-1a6 6 0 0 1-4.6-2.2L3.8 15a1.5 1.5 0 0 1 2.3-1.9L8 15",
    pen: "M4 20l1-4L16 5l3 3L8 19zM14 7l3 3", rect: "M4 6h16v12H4z", ellipse: "M12 5c4.4 0 8 3.1 8 7s-3.6 7-8 7-8-3.1-8-7 3.6-7 8-7z",
    line: "M5 19L19 5", arrow: "M5 19L19 5M10 5h9v9", text: "M5 7V5h14v2M12 5v14M9 19h6",
    eraser: "M8 20h12M5.5 15.5l9-9a2 2 0 0 1 2.8 0l1.2 1.2a2 2 0 0 1 0 2.8L11 18H8z",
    undo: "M9 14L4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3", redo: "M15 14l5-5-5-5M20 9H9a5 5 0 0 0 0 10h3",
    minus: "M6 12h12", plus: "M12 6v12M6 12h12", desktop: "M3 5h18v11H3zM8 20h8M12 16v4", tablet: "M6 3h12v18H6zM11 18h2", mobile: "M8 3h8v18H8zM11 18h2",
    eye: "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    eyeOff: "M3 3l18 18M10.6 6.1A10 10 0 0 1 12 6c6.5 0 10 6 10 6a16 16 0 0 1-3.3 3.9M6.6 6.6C3.7 8.4 2 12 2 12s3.5 6 10 6a9.6 9.6 0 0 0 4.1-.9M9.9 9.9a3 3 0 0 0 4.2 4.2",
    lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3", unlock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 6.7-1.4", check: "M5 12.5l4.5 4.5L19 7.5",
    gauge: "M4 16a8 8 0 1 1 16 0M12 16l4-5", download: "M12 4v11M7 10l5 5 5-5M5 20h14", compare: "M4 5h7v14H4zM13 5h7v14h-7z", play: "M7 5l12 7-12 7z",
    layers: "M12 4l9 5-9 5-9-5zM3 14l9 5 9-5", pages: "M7 3h7l5 5v13H7zM14 3v5h5", templates: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    components: "M7 4l3 3-3 3-3-3zM17 4l3 3-3 3-3-3zM7 14l3 3-3 3-3-3zM17 14l3 3-3 3-3-3z", assets: "M4 5h16v14H4zM4 15l5-5 4 4 3-3 4 4M15 9h.01",
    history: "M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2", sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
    moon: "M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z", sparkle: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 15l.7 1.8 1.8.7-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7z",
    sliders: "M4 7h10M18 7h2M4 17h4M12 17h8M14 5v4M8 15v4", trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13", copy: "M8 8h12v12H8zM16 8V4H4v12h4",
    chevDown: "M6 9l6 6 6-6", chevRight: "M9 6l6 6-6 6", chevUp: "M6 15l6-6 6 6", panelLeft: "M3 4h18v16H3zM9 4v16", panelRight: "M3 4h18v16H3zM15 4v16",
    grid: "M4 4h16v16H4zM4 12h16M12 4v16", card: "M4 6h16v12H4zM4 10h16", chart: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3",
    list: "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01", kpi: "M4 18h4v-8H4zM10 18h4V6h-4zM16 18h4v-5h-4z",
    header: "M4 6h16M4 10h10M4 15h16v4H4z", page: "M5 3h14v18H5z", deco: "M3 17c3-6 6 2 9-4s6 2 9-4", summary: "M4 6h16M4 12h16M4 18h10",
    info: "M12 8h.01M11 12h1v5h1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z", warn: "M12 4l9 16H3zM12 10v4M12 17h.01", x: "M6 6l12 12M18 6L6 18",
    more: "M5 12h.01M12 12h.01M19 12h.01", keyboard: "M3 7h18v10H3zM7 11h.01M11 11h.01M15 11h.01M7 14h10", send: "M4 12l16-8-6 16-2-7z",
    refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7", fit: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5", mark: "M4 18L12 5l8 13M8 13h8",
    group: "M4 7h7v10H4zM13 7h7v10h-7z", stack: "M5 5h14v4H5zM5 11h14v4H5zM5 17h14v2H5z", row: "M4 6h4v12H4zM10 6h4v12h-4zM16 6h4v12h-4z",
    up: "M12 19V5M6 11l6-6 6 6", down: "M12 5v14M6 13l6 6 6-6", agent: "M12 3v3M7 9h10v9H7zM10 13h.01M14 13h.01M5 13H3M21 13h-2"
  };
  function icon(name, cls) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("class", "i" + (cls ? " " + cls : "")); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
    var p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", ICONS[name] || ICONS.info); s.appendChild(p);
    return s;
  }
  function el(tag, a) {
    var e = document.createElement(tag);
    if (a) Object.keys(a).forEach(function (k) {
      var v = a[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "text") e.textContent = v;
      else if (k === "class") e.className = v;
      else if (k === "style") e.style.cssText = v;
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    });
    for (var i = 2; i < arguments.length; i++) add(e, arguments[i]);
    return e;
  }
  function add(e, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) c.forEach(function (x) { add(e, x); });
    else e.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
  }
  function clear(e) { while (e.firstChild) e.removeChild(e.firstChild); return e; }
  function btn(label, opts) {
    opts = opts || {};
    var b = el("button", {"class": "btn " + (opts.cls || "") + (opts.icon && !opts.text ? " icon" : ""), type: "button", "aria-label": opts.aria || label,
                          "data-tip": opts.tip === false ? null : (opts.tip || label), "data-kbd": opts.kbd || null, onclick: opts.on,
                          "aria-pressed": opts.pressed === undefined ? null : String(!!opts.pressed), disabled: opts.disabled, id: opts.id || null},
               opts.icon ? icon(opts.icon) : null, opts.text ? el("span", {text: opts.text}) : null);
    return b;
  }

  // ---------------------------------------------------------------- toast, tooltip, dialog, menu
  function toast(msg, bad) {
    var t = el("div", {"class": "toast" + (bad ? " bad" : ""), role: bad ? "alert" : "status"}, icon(bad ? "warn" : "check"), el("span", {text: msg}));
    $("#toasts").appendChild(t);
    setTimeout(function () { t.remove(); }, bad ? 7000 : 3200);
  }
  var tipEl = null;
  document.addEventListener("pointerover", function (e) {
    var b = e.target.closest && e.target.closest("[data-tip]");
    if (tipEl) { tipEl.remove(); tipEl = null; }
    if (!b || !b.getAttribute("data-tip")) return;
    var r = b.getBoundingClientRect();
    tipEl = el("div", {"class": "tip", role: "tooltip"}, b.getAttribute("data-tip"), b.getAttribute("data-kbd") ? el("span", {"class": "kbd", text: b.getAttribute("data-kbd")}) : null);
    document.body.appendChild(tipEl);
    var tw = tipEl.offsetWidth, below = r.bottom + 6 + 24 < innerHeight;
    tipEl.style.left = clamp(r.left + r.width / 2 - tw / 2, 6, innerWidth - tw - 6) + "px";
    tipEl.style.top = (below ? r.bottom + 6 : r.top - 30) + "px";
  });
  document.addEventListener("pointerdown", function () { if (tipEl) { tipEl.remove(); tipEl = null; } }, true);
  function dialog(title, body, actions, opts) {
    opts = opts || {};
    var prev = document.activeElement;
    var scrim = el("div", {"class": "scrim"});
    var dlg = el("div", {"class": "dialog" + (opts.wide ? " wide" : ""), role: "dialog", "aria-modal": "true", "aria-label": title},
      el("header", null, el("h2", {text: title}), btn("Close", {icon: "x", on: close, tip: false})),
      el("div", {"class": "db"}, body), el("footer", null, (actions || []).map(function (a) {
        return btn(a.label, {cls: a.cls || "outline", text: a.label, tip: false, disabled: a.disabled, on: function () { var r = a.on && a.on(); if (r !== false) close(); }});
      })));
    function close() { scrim.remove(); document.removeEventListener("keydown", esc, true); if (prev && prev.focus) prev.focus(); if (opts.onclose) opts.onclose(); }
    function esc(e) {
      if (e.key === "Escape") { e.stopPropagation(); close(); }
      if (e.key === "Tab") { var f = $$("button:not([disabled]), input, select, textarea, [tabindex='0']", dlg); if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); } }
    }
    scrim.addEventListener("pointerdown", function (e) { if (e.target === scrim) close(); });
    document.addEventListener("keydown", esc, true);
    scrim.appendChild(dlg); document.body.appendChild(scrim);
    var first = $(".db input, .db textarea, .db select", dlg) || $("footer .btn:last-child", dlg);
    if (first) first.focus();
    return {close: close, el: dlg};
  }
  function menu(anchor, items) {
    $$(".menu").forEach(function (m) { m.remove(); });
    var m = el("div", {"class": "menu", role: "menu"}, items.map(function (it) {
      if (it === "-") return el("hr");
      return el("button", {"class": "item", role: "menuitem", type: "button", disabled: it.disabled, onclick: function () { m.remove(); it.on(); }},
        it.icon ? icon(it.icon) : null, el("span", {"class": "name", text: it.label}), it.kbd ? el("span", {"class": "kbd", text: it.kbd}) : null);
    }));
    document.body.appendChild(m);
    var r = anchor.getBoundingClientRect();
    m.style.left = clamp(r.left, 6, innerWidth - m.offsetWidth - 6) + "px";
    m.style.top = (r.bottom + 4 + m.offsetHeight < innerHeight ? r.bottom + 4 : r.top - m.offsetHeight - 4) + "px";
    var first = $(".item", m); if (first) first.focus();
    function off(e) { if (!m.contains(e.target)) { m.remove(); document.removeEventListener("pointerdown", off, true); } }
    setTimeout(function () { document.addEventListener("pointerdown", off, true); });
    m.addEventListener("keydown", function (e) {
      var its = $$(".item:not([disabled])", m), i = its.indexOf(document.activeElement);
      if (e.key === "ArrowDown") { e.preventDefault(); its[(i + 1) % its.length].focus(); }
      if (e.key === "ArrowUp") { e.preventDefault(); its[(i - 1 + its.length) % its.length].focus(); }
      if (e.key === "Escape") { m.remove(); anchor.focus(); }
    });
  }

  // ---------------------------------------------------------------- server API
  var S = null, ETAG = null, CSRF = null, MARK = {tasks: 0, proposals: 0}, CONNECTED = true;
  function api(method, path, body) {
    return fetch(path, {method: method, credentials: "same-origin", headers: method === "POST" ? {"Content-Type": "application/json", "X-ADE-CSRF": CSRF} : {},
                        body: body ? JSON.stringify(body) : undefined}).then(function (r) {
      return r.json().catch(function () { return {error: "HTTP " + r.status}; }).then(function (j) {
        CONNECTED = true;
        if (!r.ok) { var e = new Error(j.error || ("HTTP " + r.status)); e.status = r.status; e.body = j; throw e; }
        return j;
      });
    }, function (e) { CONNECTED = false; status(); throw e; });
  }
  function act(name, body, quiet) {
    body = body || {};
    if (body.etag === undefined) body.etag = ETAG;
    return api("POST", "/api/" + name, body).then(function (r) { if (r.etag) ETAG = r.etag; return r; }, function (e) {
      if (e.status === 409 && e.body && e.body.etag) { conflictBanner(e.message); return loadState().then(function () { throw e; }); }
      if (!quiet) toast(e.message, true);
      throw e;
    });
  }

  // ---------------------------------------------------------------- state
  var D = {layout: null, ops: [], dirty: false, baseHead: null, savedAt: null};
  var U = {page: "dashboard", device: "desktop", zoom: 0.75, panX: 48, panY: 56, tool: "select", view: "draft", candidate: null, sel: [], deco: [],
           left: "layers", right: "design", compare: [], hist: [], fut: [], preview: false, proposal: null, propPick: 0, propAfter: true, chat: []};
  try { var saved = JSON.parse(localStorage.getItem("ade-ws-ui") || "{}");
        ["left", "right", "zoom", "device", "page"].forEach(function (k) { if (saved[k] !== undefined) U[k] = saved[k]; }); } catch (e) { /* ignore */ }
  function remember() { try { localStorage.setItem("ade-ws-ui", JSON.stringify({left: U.left, right: U.right, zoom: U.zoom, device: U.device, page: U.page})); } catch (e) { /* ignore */ } }
  var REG = null, ENGINE = null;
  function mapped(page) { return S && S.manifest.pages[page || U.page]; }
  function node(id) { var m = mapped(); return m && m.nodes[id]; }
  function pageLayout(page, src) { var l = src === undefined ? effLayout() : src; return l && l.pages && l.pages[page || U.page]; }
  function effLayout() { return D.layout || (S && S.headLayout) || null; }
  function headConfig() { return (S && S.headConfig) || {global: {}, pages: {}, components: {}}; }
  function draftConfig() { return applyOps(headConfig(), D.ops); }
  function applyOps(cfg, ops) {
    var c = clone(cfg); c.pages = c.pages || {}; c.components = c.components || {}; c.global = c.global || {};
    (ops || []).forEach(function (o) {
      var sc = o.scope || "global";
      if (sc === "global") { c.global[o.param] = o.value; return; }
      var kind = sc.split(":")[0], name = sc.split(":")[1], bucket = kind === "page" ? c.pages : c.components;
      bucket[name] = bucket[name] || {};
      if (o.value === null) delete bucket[name][o.param]; else bucket[name][o.param] = o.value;
      if (!Object.keys(bucket[name]).length) delete bucket[name];
    });
    return c;
  }
  function paramValue(scope, p) {
    if (!ENGINE || !REG) return null;
    try { return ENGINE.resolve(REG, draftConfig(), scope)[p]; } catch (e) { return null; }
  }

  // ---------------------------------------------------------------- history (local undo / redo of workspace edits)
  function snapshot() { return {layout: clone(D.layout), ops: clone(D.ops)}; }
  function begin() { U.hist.push(snapshot()); if (U.hist.length > 150) U.hist.shift(); U.fut = []; }
  function commit(label) { D.dirty = true; if (!D.baseHead) D.baseHead = S.head; scheduleSave(); push(); renderPanels(); if (label) status(label); }
  function undo() { if (!U.hist.length) return toast("Nothing to undo"); U.fut.push(snapshot()); restore(U.hist.pop()); }
  function redo() { if (!U.fut.length) return toast("Nothing to redo"); U.hist.push(snapshot()); restore(U.fut.pop()); }
  function restore(s) { D.layout = s.layout; D.ops = s.ops; D.dirty = !!(D.layout || D.ops.length) && JSON.stringify(D.layout) !== JSON.stringify(S.headLayout) || D.ops.length > 0; scheduleSave(); push(); renderPanels(); }
  var saveTimer = null;
  function scheduleSave() { clearTimeout(saveTimer); saveTimer = setTimeout(saveDraft, 500); status(); }
  function saveDraft() {
    if (!D.dirty) return act("draft-discard", {}, true).then(function () { D.savedAt = null; status(); }, function () {});
    return act("draft", {layout: D.layout, ops: D.ops, baseHead: D.baseHead}, true).then(function (r) { D.savedAt = r.savedAt; status(); },
      function (e) { status("Draft not saved: " + e.message); });
  }

  // ---------------------------------------------------------------- layout edits (mirror of layout.py)
  function ensurePage() {
    var m = mapped();
    if (!m) { toast("This page is preview-only: its components are not mapped yet (ask the Agent to map it).", true); return null; }
    if (!D.layout) D.layout = clone(S.headLayout) || {schema: "ade.layout/0.1", pages: {}};
    if (!D.layout.pages[U.page]) D.layout.pages[U.page] = capture(clone(S.defaultLayout.pages[U.page]));
    return D.layout.pages[U.page];
  }
  // Starting values for a page that had no layout: desktop spans measured from the live render (no visual jump).
  function capture(pl) {
    if (U.device !== "desktop" || !F.doc) return pl;
    Object.keys(pl.items).forEach(function (id) {
      var it = pl.items[id], r = RECTS[id], pr = RECTS[it.parent] || (it.parent === pl.root && RECTS[pl.root]);
      if (!r || !pr || !r.w) return;
      var gap = (pl.containers[it.parent] || {}).gap || 16;
      it.span.desktop = clamp(Math.round((r.w + gap) / (pr.w + gap) * 12), 1, 12);
    });
    return pl;
  }
  function kids(pl, cid) { return Object.keys(pl.items).filter(function (i) { return pl.items[i].parent === cid; }).sort(function (a, b) { return pl.items[a].order - pl.items[b].order || (a < b ? -1 : 1); }); }
  function renumber(pl, cid) { kids(pl, cid).forEach(function (i, k) { pl.items[i].order = k; }); }
  function isAncestor(pl, a, b) { var cur = b; while (cur && pl.items[cur]) { cur = pl.items[cur].parent; if (cur === a) return true; } return false; }
  function moveItem(id, parent, index) {
    var pl = ensurePage(); if (!pl) return;
    var it = pl.items[id];
    if (it.locked) return toast("“" + label(id) + "” is locked. Unlock it to move it (Ctrl+L).", true);
    if (id === parent || isAncestor(pl, id, parent)) return;
    begin();
    var old = it.parent, list = kids(pl, parent).filter(function (i) { return i !== id; });
    list.splice(clamp(index, 0, list.length), 0, id);
    it.parent = parent;
    list.forEach(function (i, k) { pl.items[i].order = k; });
    if (old !== parent) renumber(pl, old);
    commit("Moved " + label(id));
  }
  function setItem(id, key, val, quiet) {
    var pl = ensurePage(); if (!pl) return;
    var it = pl.items[id]; if (!it) return;
    if (it.locked && key !== "locked") return toast("“" + label(id) + "” is locked.", true);
    if (!quiet) begin();
    if (key === "span" || key === "hidden") it[key][U.device] = val; else it[key] = val;
    if (!quiet) commit();
  }
  function setContainer(cid, key, val) { var pl = ensurePage(); if (!pl || !pl.containers[cid]) return; begin(); pl.containers[cid][key] = val; commit(); }
  function label(id) { var n = node(id); if (n) return n.label; var d = findDeco(id); return d ? d.name || d.id : id; }
  function findDeco(id) { var pl = pageLayout(); return pl && (pl.decorations || []).filter(function (d) { return d.id === id; })[0]; }
  function editDeco(id, fn, quiet) {
    var pl = ensurePage(); if (!pl) return;
    var d = pl.decorations.filter(function (x) { return x.id === id; })[0]; if (!d) return;
    if (d.locked && !quiet) return toast("This decoration is locked.", true);
    if (!quiet) begin();
    fn(d, pl);
    if (!quiet) commit();
  }
  function uniqueDecoId(base) {
    var pl = pageLayout() || {decorations: []}, ids = (pl.decorations || []).map(function (d) { return d.id; }), i = 1;
    base = String(base).toLowerCase().replace(/[^a-z0-9-]/g, "-").replace(/-+/g, "-").replace(/^-|-$/g, "").slice(0, 24) || "deco";
    if (!/^[a-z]/.test(base)) base = "d-" + base;
    while (ids.indexOf(base + "-" + i) >= 0) i++;
    return base + "-" + i;
  }
  function addDecoration(d, quiet) {
    var pl = ensurePage(); if (!pl) return null;
    if (!quiet) begin();
    d = clone(d); d.id = uniqueDecoId(d.id || d.name || "deco");
    if (!pl.decorations) pl.decorations = [];
    pl.decorations.push(d);
    U.sel = []; U.deco = [d.id];
    if (!quiet) commit("Added decoration " + d.id);
    return d;
  }

  // ---------------------------------------------------------------- frame (live site preview inside the canvas)
  var F = {world: null, frame: null, iframe: null, overlay: null, doc: null, H: 800, label: null};
  var RECTS = {}, DECO_RECTS = {};
  var DEVICE_W = {desktop: 1280, tablet: 820, mobile: 390}, DEVICE_H = {desktop: 800, tablet: 1100, mobile: 844};
  function buildStage() {
    var st = clear($("#stage"));
    F.world = el("div", {"class": "world"});
    F.label = el("div", {"class": "frame-label"});
    F.iframe = el("iframe", {title: "Site preview", src: "/p/site/index.html?embed=workspace#/" + U.page, tabindex: "-1"});
    F.overlay = el("div", {"class": "overlay", "aria-hidden": "true"});
    F.frame = el("div", {"class": "frame"}, F.label, F.iframe, F.overlay);
    F.world.appendChild(F.frame); st.appendChild(F.world);
    F.loading = el("div", {"class": "loading"}, el("div", null, el("div", {"class": "spinner"}), "Rendering preview…"));
    st.appendChild(F.loading);
    F.iframe.addEventListener("load", function () { F.doc = F.iframe.contentDocument; push(); });
    sizeFrame(); applyView();
    window.ADE_WS_SKETCH && window.ADE_WS_SKETCH.mount(F);
  }
  function sizeFrame() {
    var w = DEVICE_W[U.device];
    F.frame.style.width = w + "px"; F.frame.style.height = F.H + "px";
    clear(F.label);
    add(F.label, [el("b", {text: (mapped() ? mapped().label : U.page) + " — " + U.device[0].toUpperCase() + U.device.slice(1)}), el("span", {text: w + " × " + Math.round(F.H)}),
                  el("span", {"class": "chip " + (U.view === "draft" ? (D.dirty ? "warn" : "") : "sel"), text: viewLabel()})]);
  }
  function viewLabel() {
    if (U.view === "candidate") return "Previewing direction: " + U.candidate;
    if (U.view === "pending") return "Pending change " + (S.pending ? S.pending.changeId : "");
    if (U.view === "head") return "Approved " + S.head;
    return D.dirty ? "Working draft (unsaved changes)" : "Approved " + (S.head || "—") + " · editable";
  }
  function viewLayout() {
    if (U.proposal && U.propAfter) { var pv = proposalPreviewLayout(); if (pv) return pv; }
    if (U.view === "pending" && S.pending) return S.pending.config.layout || null;
    if (U.view === "head") return S.headLayout;
    return effLayout();
  }
  function viewConfig() {
    if (U.view === "pending" && S.pending) return S.pending.config;
    if (U.view === "head") return headConfig();
    if (U.view === "candidate") { var c = S.candidates.filter(function (x) { return x.candidateId === U.candidate; })[0];
      if (c) return {template: c.candidateId, global: c.params, pages: {}, components: {}}; }
    return draftConfig();
  }
  function push() {
    if (!F.iframe || !F.iframe.contentWindow || !S) return;
    var lay = viewLayout(), msg = {adeWorkspace: 1, route: U.page, layout: lay, layoutCss: LCSS.css(lay)};
    if (ENGINE && REG) { try { msg.css = ENGINE.compile(REG, viewConfig()).css; } catch (e) { toast("Preview: " + e.message, true); } }
    F.iframe.contentWindow.postMessage(msg, location.origin);
  }
  window.addEventListener("message", function (e) {
    if (e.origin !== location.origin || !e.data) return;
    if (e.data.adeRendered && e.source === (F.iframe && F.iframe.contentWindow)) {
      if (e.data.adeRendered !== U.page && mappedRoutes().indexOf(e.data.adeRendered) >= 0) { U.page = e.data.adeRendered; renderPanels(); }
      if (F.loading) { F.loading.remove(); F.loading = null; }
      requestAnimationFrame(measure);
    }
    if (e.data.adeWorkspaceAck === "rejected") toast("The preview refused a style update (unsafe CSS).", true);
  });
  function mappedRoutes() { return ["dashboard", "orders", "request", "schedule", "analytics", "components"]; }
  function measure() {
    if (!F.doc || !F.doc.body) return;
    var h = Math.max(DEVICE_H[U.device], F.doc.documentElement.scrollHeight, F.doc.body.scrollHeight);
    if (Math.abs(h - F.H) > 2) { F.H = h; sizeFrame(); }
    RECTS = {}; DECO_RECTS = {};
    var view = F.doc.getElementById("view");
    if (view && mapped()) RECTS[mapped().root] = rectOf(view, view);
    $$("[data-ade-id]", F.doc).forEach(function (n) { RECTS[n.getAttribute("data-ade-id")] = rectOf(n, n); });
    $$("[data-ade-deco]", F.doc).forEach(function (n) { DECO_RECTS[n.getAttribute("data-ade-deco")] = rectOf(n, n.parentNode); });
    drawOverlay();
    if (window.ADE_WS_SKETCH) window.ADE_WS_SKETCH.redraw();
  }
  function rectOf(n, anchor) {
    var r = n.getBoundingClientRect(), a = anchor.getBoundingClientRect();
    var vis = F.doc.defaultView.getComputedStyle(n).display !== "none" && (r.width > 0 || r.height > 0);
    return {x: r.left, y: r.top, w: r.width, h: r.height, el: n, visible: vis, ax: a.left, ay: a.top, aw: a.width, ah: a.height};
  }
  function applyView() {
    if (!F.world) return;
    F.world.style.transform = "translate(" + U.panX + "px," + U.panY + "px) scale(" + U.zoom + ")";
    var z = $("#zoomval"); if (z) z.textContent = Math.round(U.zoom * 100) + "%";
    remember();
  }
  function zoomTo(z, cx, cy) {
    var st = $("#stage").getBoundingClientRect();
    cx = cx === undefined ? st.width / 2 : cx; cy = cy === undefined ? st.height / 2 : cy;
    z = clamp(z, 0.1, 4);
    U.panX = cx - (cx - U.panX) * z / U.zoom; U.panY = cy - (cy - U.panY) * z / U.zoom; U.zoom = z; applyView();
  }
  function fit() {
    var st = $("#stage").getBoundingClientRect(), w = DEVICE_W[U.device];
    U.zoom = clamp(Math.min((st.width - 96) / w, 1.25), 0.1, 2); U.panX = (st.width - w * U.zoom) / 2; U.panY = 56; applyView();
  }
  function setDevice(d) {
    if (DEVICE_W[d] === undefined) return;
    U.device = d; F.H = DEVICE_H[d]; sizeFrame(); fit(); renderTop(); renderPanels(); setTimeout(measure, 60); setTimeout(measure, 400);
  }
  function goPage(p) {
    U.page = p; U.sel = []; U.deco = []; F.H = DEVICE_H[U.device];
    if (F.iframe && F.iframe.contentWindow) push();
    renderPanels(); sizeFrame(); remember();
  }

  // ---------------------------------------------------------------- overlay: hover, selection, handles, guides
  var HOVER = null;
  function toFrame(e) { var r = F.frame.getBoundingClientRect(); return {x: (e.clientX - r.left) / U.zoom, y: (e.clientY - r.top) / U.zoom}; }
  function hit(p) {
    if (!F.doc) return null;
    var ids = Object.keys(DECO_RECTS).reverse();
    for (var i = 0; i < ids.length; i++) { var r = DECO_RECTS[ids[i]]; if (r.visible && p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h) return {deco: ids[i]}; }
    var t = F.doc.elementFromPoint(p.x, p.y);
    if (!t) return null;
    var c = t.closest("[data-ade-id]"), m = mapped();
    if (c && m && m.nodes[c.getAttribute("data-ade-id")]) return {id: c.getAttribute("data-ade-id")};
    var view = F.doc.getElementById("view");
    if (m && view && view.contains(t)) return {id: m.root};
    var region = t.closest("aside, header, nav, main, section, .card") || t;
    return {unmapped: region};
  }
  function boxFor(r, cls, tagText) {
    var b = el("div", {"class": "box " + cls, style: "left:" + r.x + "px;top:" + r.y + "px;width:" + r.w + "px;height:" + r.h + "px"});
    if (tagText) b.appendChild(el("span", {"class": "tag", text: tagText}));
    return b;
  }
  function decoBox(id) {
    var d = findDeco(id), r = DECO_RECTS[id]; if (!d || !r) return null;
    return {x: r.ax + d.box.x / 100 * r.aw, y: r.ay + d.box.y / 100 * r.ah, w: d.box.w / 100 * r.aw, h: d.box.h / 100 * r.ah, rot: d.rotate || 0};
  }
  function drawOverlay() {
    if (!F.overlay) return;
    clear(F.overlay);
    F.overlay.classList.toggle("passthrough", U.preview || U.tool !== "select" && U.tool !== "hand");
    if (U.preview) return;
    if (HOVER && HOVER.id && U.sel.indexOf(HOVER.id) < 0 && RECTS[HOVER.id] && HOVER.id !== (mapped() || {}).root) F.overlay.appendChild(boxFor(RECTS[HOVER.id], "hover", label(HOVER.id)));
    if (HOVER && HOVER.unmapped && F.doc) { var ur = HOVER.unmapped.getBoundingClientRect(); F.overlay.appendChild(boxFor({x: ur.left, y: ur.top, w: ur.width, h: ur.height}, "unmapped", mapped() ? "Not editable — template structure" : "Preview only — page not mapped")); }
    var pl = pageLayout();
    U.sel.forEach(function (id) {
      var r = RECTS[id]; if (!r) return;
      var it = pl && pl.items[id], locked = it && it.locked;
      if (it && RECTS[it.parent]) F.overlay.appendChild(boxFor(RECTS[it.parent], "parent", null));
      var b = boxFor(r, "sel" + (locked ? " locked" : ""), label(id) + (locked ? "  ·  locked" : "") + (it ? "  ·  " + spanText(it) : ""));
      F.overlay.appendChild(b);
      if (U.sel.length === 1 && it && !locked) {
        var ptype = pl.containers[it.parent].type;
        if (ptype !== "stack") ["e", "w"].forEach(function (h) { b.appendChild(handle(h, r, id)); });
        b.appendChild(handle("s", r, id));
      }
    });
    U.deco.forEach(function (id) {
      var bx = decoBox(id), d = findDeco(id); if (!bx) return;
      var b = el("div", {"class": "box sel" + (d.locked ? " locked" : ""), style: "left:" + bx.x + "px;top:" + bx.y + "px;width:" + bx.w + "px;height:" + bx.h + "px;transform:rotate(" + bx.rot + "deg)"},
                 el("span", {"class": "tag", text: (d.name || d.id) + (d.locked ? " · locked" : "")}));
      if (U.deco.length === 1 && !d.locked) ["n", "s", "e", "w", "ne", "nw", "se", "sw", "rot"].forEach(function (h) { b.appendChild(dhandle(h, bx, id)); });
      F.overlay.appendChild(b);
    });
    if (window.ADE_WS_SKETCH) window.ADE_WS_SKETCH.overlay(F.overlay);
  }
  function spanText(it) { return "span " + it.span[U.device] + "/12" + (it.hidden && it.hidden[U.device] ? " · hidden on " + U.device : ""); }
  function handle(kind, r, id) {
    var pos = {e: [r.w - 4.5, r.h / 2 - 4.5], w: [-4.5, r.h / 2 - 4.5], s: [r.w / 2 - 4.5, r.h - 4.5]}[kind];
    var hd = el("div", {"class": "handle " + kind, style: "left:" + pos[0] + "px;top:" + pos[1] + "px"});
    hd.addEventListener("pointerdown", function (e) { e.stopPropagation(); startResize(e, id, kind); });
    return hd;
  }
  function dhandle(kind, bx, id) {
    var x = {n: bx.w / 2, s: bx.w / 2, e: bx.w, w: 0, ne: bx.w, nw: 0, se: bx.w, sw: 0, rot: bx.w / 2}[kind];
    var y = {n: 0, s: bx.h, e: bx.h / 2, w: bx.h / 2, ne: 0, nw: 0, se: bx.h, sw: bx.h, rot: -22}[kind];
    var hd = el("div", {"class": "handle " + kind, style: "left:" + (x - 4.5) + "px;top:" + (y - 4.5) + "px"});
    hd.addEventListener("pointerdown", function (e) { e.stopPropagation(); startDecoTransform(e, id, kind); });
    return hd;
  }
  function colGuide(cid) {
    var r = RECTS[cid], pl = pageLayout(); if (!r || !pl) return;
    var c = pl.containers[cid] || {}, g = el("div", {"class": "colguide", style: "left:" + r.x + "px;top:" + r.y + "px;width:" + r.w + "px;height:" + r.h + "px;column-gap:" + (c.gap || 16) + "px"});
    for (var i = 0; i < 12; i++) g.appendChild(el("i"));
    F.overlay.appendChild(g);
  }
  function measureTag(x, y, text) { F.overlay.appendChild(el("div", {"class": "measure", style: "left:" + x + "px;top:" + y + "px", text: text})); }

  // ---------------------------------------------------------------- pointer interaction
  var DRAG = null, SPACE = false;
  function stageDown(e) {
    if (e.button === 1 || SPACE || U.tool === "hand") { startPan(e); return; }
    if (e.button !== 0 || U.preview || !F.doc) return;
    if (U.tool !== "select") return; // drawing tools handled by the sketch layer
    if (!(e.target.closest && e.target.closest("input, textarea, select, button, .banner, .canvas-hint"))) {
      e.preventDefault(); // no native text selection across the canvas (it would tint the whole preview)
      var gs = window.getSelection && window.getSelection(); if (gs) gs.removeAllRanges();
      $("#stage").focus({preventScroll: true});
    }
    var p = toFrame(e);
    if (window.ADE_WS_SKETCH && window.ADE_WS_SKETCH.pick(p, e)) return;
    var h = hit(p);
    if (e.target.closest && e.target.closest(".frame") === null) h = null;
    if (h && h.deco) {
      if (e.shiftKey) toggle(U.deco, h.deco); else if (U.deco.indexOf(h.deco) < 0) { U.deco = [h.deco]; U.sel = []; }
      renderPanels(); drawOverlay();
      var d = findDeco(h.deco); if (d && !d.locked) startDecoTransform(e, h.deco, "move");
      return;
    }
    var m = mapped();
    if (h && h.id && m && h.id !== m.root) {
      if (e.shiftKey) toggle(U.sel, h.id); else if (U.sel.indexOf(h.id) < 0) { U.sel = [h.id]; U.deco = []; }
      renderPanels(); drawOverlay();
      DRAG = {kind: "maybe-move", id: h.id, sx: p.x, sy: p.y, pointer: e.pointerId};
      $("#stage").setPointerCapture(e.pointerId);
      return;
    }
    if (h && h.unmapped && !m) { U.sel = []; U.deco = []; renderPanels(); drawOverlay(); return; }
    if (!e.shiftKey) { U.sel = []; U.deco = []; }
    DRAG = {kind: "marquee", sx: p.x, sy: p.y, pointer: e.pointerId};
    $("#stage").setPointerCapture(e.pointerId);
    renderPanels(); drawOverlay();
  }
  function toggle(arr, id) { var i = arr.indexOf(id); if (i >= 0) arr.splice(i, 1); else arr.push(id); }
  function stageMove(e) {
    if (!F.doc || U.preview) return;
    var p = toFrame(e);
    if (!DRAG) {
      if (U.tool !== "select") return;
      var h = hit(p), key = h ? (h.id || h.deco || "u") : null, hk = HOVER ? (HOVER.id || HOVER.deco || "u") : null;
      if (key !== hk || (h && h.unmapped && HOVER && HOVER.unmapped !== h.unmapped)) { HOVER = h; drawOverlay(); }
      return;
    }
    if (DRAG.kind === "pan") { U.panX = DRAG.px + (e.clientX - DRAG.cx); U.panY = DRAG.py + (e.clientY - DRAG.cy); applyView(); return; }
    if (DRAG.kind === "maybe-move" && Math.hypot(p.x - DRAG.sx, p.y - DRAG.sy) > 4 / U.zoom) {
      var pl = pageLayout(), it = pl && pl.items[DRAG.id];
      if (it && it.locked) { toast("“" + label(DRAG.id) + "” is locked (Ctrl+L to unlock).", true); DRAG = null; return; }
      DRAG.kind = "move";
    }
    if (DRAG.kind === "move") { dragMove(p); return; }
    if (DRAG.kind === "marquee") {
      drawOverlay();
      var x = Math.min(DRAG.sx, p.x), y = Math.min(DRAG.sy, p.y), w = Math.abs(p.x - DRAG.sx), hh = Math.abs(p.y - DRAG.sy);
      DRAG.rect = {x: x, y: y, w: w, h: hh};
      F.overlay.appendChild(el("div", {"class": "marquee", style: "left:" + x + "px;top:" + y + "px;width:" + w + "px;height:" + hh + "px"}));
      return;
    }
    if (DRAG.move) DRAG.move(p, e);
  }
  function stageUp(e) {
    if (!DRAG) return;
    var d = DRAG; DRAG = null;
    try { $("#stage").releasePointerCapture(e.pointerId); } catch (err) { /* not captured */ }
    if (d.kind === "move" && d.target) moveItem(d.id, d.target.parent, d.target.index);
    else if (d.kind === "marquee" && d.rect && d.rect.w > 3) {
      var m = mapped(), inside = function (r) { return r.visible && r.x >= d.rect.x && r.y >= d.rect.y && r.x + r.w <= d.rect.x + d.rect.w && r.y + r.h <= d.rect.y + d.rect.h; };
      if (m) Object.keys(RECTS).forEach(function (id) { if (id !== m.root && m.nodes[id] && inside(RECTS[id]) && U.sel.indexOf(id) < 0) U.sel.push(id); });
      var pl = pageLayout();
      U.sel = U.sel.filter(function (id) { return !(pl && pl.items[id] && U.sel.some(function (o) { return o !== id && isAncestor(pl, o, id); })); });
      Object.keys(DECO_RECTS).forEach(function (id) { if (inside(DECO_RECTS[id]) && U.deco.indexOf(id) < 0) U.deco.push(id); });
      renderPanels();
    } else if (d.up) d.up(e);
    drawOverlay();
  }
  function startPan(e) { DRAG = {kind: "pan", cx: e.clientX, cy: e.clientY, px: U.panX, py: U.panY}; $("#stage").classList.add("panning"); $("#stage").setPointerCapture(e.pointerId); e.preventDefault(); }
  // responsive drag: find the container under the pointer and the insertion index among its children (reading order)
  function dragMove(p) {
    var pl = ensurePage(); if (!pl) { DRAG = null; return; }
    var id = DRAG.id, r0 = RECTS[id];
    drawOverlay();
    var conts = Object.keys(pl.containers).filter(function (c) { return c !== id && !isAncestor(pl, id, c) && RECTS[c] && RECTS[c].visible; })
      .sort(function (a, b) { return RECTS[a].w * RECTS[a].h - RECTS[b].w * RECTS[b].h; });
    var target = conts.filter(function (c) { var r = RECTS[c]; return p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h; })[0] || pl.root;
    var sib = kids(pl, target).filter(function (i) { return i !== id && RECTS[i] && RECTS[i].visible; });
    var index = sib.length;
    for (var i = 0; i < sib.length; i++) {
      var r = RECTS[sib[i]];
      if (p.y < r.y || (p.y <= r.y + r.h && p.x < r.x + r.w / 2)) { index = i; break; }
    }
    var allKids = kids(pl, target).filter(function (k) { return k !== id; });
    var realIndex = index < sib.length ? allKids.indexOf(sib[index]) : allKids.length;
    DRAG.target = {parent: target, index: realIndex};
    var tr = RECTS[target];
    F.overlay.appendChild(el("div", {"class": "dropzone", style: "left:" + tr.x + "px;top:" + tr.y + "px;width:" + tr.w + "px;height:" + tr.h + "px"}));
    var ref = sib[index] ? RECTS[sib[index]] : sib.length ? RECTS[sib[sib.length - 1]] : null, line;
    if (!ref) line = {x: tr.x + 4, y: tr.y + 4, w: tr.w - 8, h: 3};
    else if (sib[index] && p.y >= ref.y) line = {x: ref.x - 5, y: ref.y, w: 3, h: ref.h};
    else if (sib[index]) line = {x: ref.x, y: ref.y - 6, w: ref.w, h: 3};
    else line = p.y <= ref.y + ref.h ? {x: ref.x + ref.w + 3, y: ref.y, w: 3, h: ref.h} : {x: ref.x, y: ref.y + ref.h + 4, w: ref.w, h: 3};
    F.overlay.appendChild(el("div", {"class": "dropline", style: "left:" + line.x + "px;top:" + line.y + "px;width:" + line.w + "px;height:" + line.h + "px"}));
    F.overlay.appendChild(el("div", {"class": "ghost", style: "left:" + (p.x - Math.min(r0.w, 320) / 2) + "px;top:" + (p.y - 18) + "px;width:" + Math.min(r0.w, 320) + "px;height:" + Math.min(r0.h, 120) + "px"}));
    measureTag(p.x + 12, p.y + 14, label(id) + " → " + label(target) + " · position " + (realIndex + 1));
  }
  function startResize(e, id, kind) {
    var pl = ensurePage(); if (!pl) return;
    var it = pl.items[id], r = RECTS[id], pr = RECTS[it.parent], gap = (pl.containers[it.parent] || {}).gap || 16;
    var colW = (pr.w - 11 * gap) / 12, sx = toFrame(e).x, sy = toFrame(e).y, start = it.span[U.device], startH = r.h;
    begin();
    DRAG = {kind: "resize", pointer: e.pointerId, move: function (p) {
      if (kind === "s") {
        var hgt = Math.max(24, Math.round((startH + p.y - sy) / 8) * 8);
        it.minHeight = hgt; push(); drawOverlay(); measureTag(r.x + r.w / 2 - 40, r.y + hgt + 6, "min-height " + hgt + " px");
        return;
      }
      var dw = (kind === "e" ? 1 : -1) * (p.x - sx), w = start * colW + (start - 1) * gap + dw;
      var span = clamp(Math.round((w + gap) / (colW + gap)), 1, 12);
      if (span !== it.span[U.device]) { it.span[U.device] = span; push(); }
      drawOverlay(); colGuide(it.parent); measureTag(r.x + r.w / 2 - 40, r.y - 26, "span " + span + " / 12 · " + U.device);
    }, up: function () { commit("Resized " + label(id)); }};
    $("#stage").setPointerCapture(e.pointerId);
  }
  // free canvas: move / resize / rotate a decoration inside its anchor, with grid and edge/centre snapping guides
  function startDecoTransform(e, id, kind) {
    var d = findDeco(id), r = DECO_RECTS[id]; if (!d || !r || d.locked) return;
    var p0 = toFrame(e), b0 = clone(d.box), rot0 = d.rotate || 0, started = false;
    var aw = r.aw || 1, ah = r.ah || 1;
    DRAG = {kind: "deco", pointer: e.pointerId, move: function (p, ev) {
      if (!started) { if (Math.hypot(p.x - p0.x, p.y - p0.y) < 2) return; begin(); started = true; }
      var dx = (p.x - p0.x) / aw * 100, dy = (p.y - p0.y) / ah * 100, b = clone(b0), guides = [];
      if (kind === "move") {
        b.x = b0.x + dx; b.y = b0.y + dy;
        if (!ev.altKey) { // snap left/centre/right and top/middle/bottom to the anchor's edges and centre (5 screen px)
          var tolX = 5 / U.zoom / aw * 100, tolY = 5 / U.zoom / ah * 100;
          [[0, "x"], [50, "x"], [100, "x"]].forEach(function (s) {
            [[b.x, 0], [b.x + b.w / 2, b.w / 2], [b.x + b.w, b.w]].forEach(function (c) { if (Math.abs(c[0] - s[0]) < tolX) { b.x = s[0] - c[1]; guides.push({v: s[0]}); } });
          });
          [0, 50, 100].forEach(function (s) {
            [[b.y, 0], [b.y + b.h / 2, b.h / 2], [b.y + b.h, b.h]].forEach(function (c) { if (Math.abs(c[0] - s) < tolY) { b.y = s - c[1]; guides.push({h: s}); } });
          });
          if (!guides.length) { b.x = Math.round(b.x * aw / 100 / 4) * 4 / aw * 100; b.y = Math.round(b.y * ah / 100 / 4) * 4 / ah * 100; }
        }
      } else if (kind === "rot") {
        var cx = r.ax + (b0.x + b0.w / 2) / 100 * aw, cy = r.ay + (b0.y + b0.h / 2) / 100 * ah;
        var ang = Math.atan2(p.y - cy, p.x - cx) * 180 / Math.PI + 90;
        if (ev.shiftKey) ang = Math.round(ang / 15) * 15;
        d.rotate = Math.round(((ang + 540) % 360 - 180) * 10) / 10;
      } else {
        if (kind.indexOf("e") >= 0) b.w = Math.max(1, b0.w + dx);
        if (kind.indexOf("w") >= 0) { b.w = Math.max(1, b0.w - dx); b.x = b0.x + b0.w - b.w; }
        if (kind.indexOf("s") >= 0) b.h = Math.max(1, b0.h + dy);
        if (kind.indexOf("n") >= 0) { b.h = Math.max(1, b0.h - dy); b.y = b0.y + b0.h - b.h; }
        if (ev.shiftKey && kind.length === 2) { var k = b.w / b0.w; b.h = b0.h * k; if (kind.indexOf("n") >= 0) b.y = b0.y + b0.h - b.h; }
      }
      if (kind !== "rot") d.box = {x: round2(clamp(b.x, -50, 150)), y: round2(clamp(b.y, -50, 150)), w: round2(clamp(b.w, 0.5, 200)), h: round2(clamp(b.h, 0.5, 200))};
      push(); drawOverlay();
      guides.forEach(function (g) {
        if (g.v !== undefined) F.overlay.appendChild(el("div", {"class": "gline v", style: "left:" + (r.ax + g.v / 100 * aw) + "px;top:" + r.ay + "px;height:" + ah + "px"}));
        else F.overlay.appendChild(el("div", {"class": "gline h", style: "top:" + (r.ay + g.h / 100 * ah) + "px;left:" + r.ax + "px;width:" + aw + "px"}));
      });
      var bx = decoBox(id); if (bx) measureTag(bx.x, bx.y + bx.h + 6, kind === "rot" ? d.rotate + "°" : Math.round(bx.w) + " × " + Math.round(bx.h) + "  ·  " + Math.round(d.box.x) + "%, " + Math.round(d.box.y) + "%");
    }, up: function () { if (started) commit("Edited " + (d.name || d.id)); }};
    $("#stage").setPointerCapture(e.pointerId);
  }
  function round2(x) { return Math.round(x * 100) / 100; }

  // ---------------------------------------------------------------- keyboard
  function typing(e) { var t = e.target; return t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable); }
  document.addEventListener("keydown", function (e) {
    if (e.key === " " && !typing(e)) { SPACE = true; $("#stage").classList.add("space"); if (e.target === document.body || e.target.id === "stage") e.preventDefault(); }
    if (typing(e) || $(".scrim")) return;
    var k = e.key, ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && k.toLowerCase() === "z" && !e.shiftKey) { e.preventDefault(); return window.ADE_WS_SKETCH && U.tool !== "select" && window.ADE_WS_SKETCH.undo() || undo(); }
    if (ctrl && (k.toLowerCase() === "y" || (k.toLowerCase() === "z" && e.shiftKey))) { e.preventDefault(); return redo(); }
    if (ctrl && (k === "=" || k === "+")) { e.preventDefault(); return zoomTo(U.zoom * 1.2); }
    if (ctrl && k === "-") { e.preventDefault(); return zoomTo(U.zoom / 1.2); }
    if (ctrl && k === "0") { e.preventDefault(); return fit(); }
    if (ctrl && k === "1") { e.preventDefault(); return zoomTo(1); }
    if (ctrl && k.toLowerCase() === "s") { e.preventDefault(); saveDraft(); return toast(D.dirty ? "Draft saved locally" : "No unsaved changes"); }
    if (ctrl && k === "Enter") { e.preventDefault(); return review(); }
    if (ctrl && k.toLowerCase() === "b") { e.preventDefault(); return togglePanel("left"); }
    if (ctrl && k.toLowerCase() === "i") { e.preventDefault(); return togglePanel("right"); }
    if (ctrl && k.toLowerCase() === "d") { e.preventDefault(); return duplicateDeco(); }
    if (ctrl && k.toLowerCase() === "l") { e.preventDefault(); return toggleLock(); }
    if (ctrl && e.shiftKey && k.toLowerCase() === "h") { e.preventDefault(); return toggleHidden(); }
    if (ctrl) return;
    if (k === "?") return shortcuts();
    if (k === "Escape") { if (U.proposal) return closeProposal(); if (U.preview) return togglePreview(); if (U.tool !== "select") return setTool("select"); U.sel = []; U.deco = []; renderPanels(); return drawOverlay(); }
    var tools = {v: "select", h: "hand", p: "pen", r: "rect", o: "ellipse", l: "line", a: "arrow", t: "text", e: "eraser"};
    if (tools[k.toLowerCase()] && !e.altKey && !e.shiftKey) return setTool(tools[k.toLowerCase()]);
    if (k === "1" || k === "2" || k === "3") return setDevice(DEVICES[+k - 1]);
    if (window.ADE_WS_SKETCH && window.ADE_WS_SKETCH.key(e)) return;
    if (k === "Delete" || k === "Backspace") { e.preventDefault(); return deleteSelection(); }
    if (U.deco.length && k.indexOf("Arrow") === 0) {
      e.preventDefault(); var step = e.shiftKey ? 10 : 1;
      begin();
      U.deco.forEach(function (id) { var r = DECO_RECTS[id]; editDeco(id, function (d) {
        if (k === "ArrowLeft") d.box.x = round2(d.box.x - step / r.aw * 100); if (k === "ArrowRight") d.box.x = round2(d.box.x + step / r.aw * 100);
        if (k === "ArrowUp") d.box.y = round2(d.box.y - step / r.ah * 100); if (k === "ArrowDown") d.box.y = round2(d.box.y + step / r.ah * 100);
      }, true); });
      return commit();
    }
    if (U.sel.length === 1 && k.indexOf("Arrow") === 0) {
      e.preventDefault(); var pl = ensurePage(), id = U.sel[0], it = pl && pl.items[id]; if (!it) return;
      if (e.shiftKey && (k === "ArrowLeft" || k === "ArrowRight")) return setItem(id, "span", clamp(it.span[U.device] + (k === "ArrowRight" ? 1 : -1), 1, 12));
      var sib = kids(pl, it.parent), i = sib.indexOf(id), j = i + (k === "ArrowLeft" || k === "ArrowUp" ? -1 : 1);
      if (j >= 0 && j < sib.length) moveItem(id, it.parent, j);
      return;
    }
    if (k === "Enter" && U.sel.length === 1) { var pl2 = pageLayout(), c = pl2 && kids(pl2, U.sel[0]); if (e.shiftKey) { var par = pl2 && pl2.items[U.sel[0]] && pl2.items[U.sel[0]].parent; if (par && par !== pl2.root) { U.sel = [par]; } } else if (c && c.length) U.sel = [c[0]]; renderPanels(); return drawOverlay(); }
    if (k === "[" || k === "]") return orderDeco(k === "]" ? 1 : -1, e.shiftKey);
  });
  document.addEventListener("keyup", function (e) { if (e.key === " ") { SPACE = false; $("#stage").classList.remove("space"); } });
  function deleteSelection() {
    if (U.deco.length) { begin(); var pl = ensurePage(); pl.decorations = pl.decorations.filter(function (d) { return U.deco.indexOf(d.id) < 0 || d.locked; }); U.deco = []; return commit("Deleted decoration"); }
    if (U.sel.length) toast("Business components are not deleted. Hide them on this device instead (Ctrl+Shift+H).", true);
  }
  function duplicateDeco() {
    if (U.deco.length !== 1) return toast("Select one decoration to duplicate");
    var d = clone(findDeco(U.deco[0])); d.box.x = round2(d.box.x + 3); d.box.y = round2(d.box.y + 3); d.locked = false; d.name = (d.name || d.id) + " copy";
    addDecoration(d);
  }
  function orderDeco(dir, toEdge) {
    if (U.deco.length !== 1) return;
    var pl = ensurePage(), list = pl.decorations, i = list.map(function (d) { return d.id; }).indexOf(U.deco[0]); if (i < 0) return;
    begin();
    var d = list.splice(i, 1)[0];
    if (toEdge) { d.layer = dir > 0 ? "front" : "back"; list.splice(dir > 0 ? list.length : 0, 0, d); }
    else list.splice(clamp(i + dir, 0, list.length), 0, d);
    commit(toEdge ? (dir > 0 ? "Brought to front (above content)" : "Sent behind content") : "Layer order changed");
  }
  function toggleLock() {
    if (U.deco.length) { var lk = !findDeco(U.deco[0]).locked; begin(); U.deco.forEach(function (id) { editDeco(id, function (d) { d.locked = lk; }, true); }); return commit(lk ? "Locked" : "Unlocked"); }
    if (U.sel.length) { var pl = ensurePage(), v = !pl.items[U.sel[0]].locked; begin(); U.sel.forEach(function (id) { if (pl.items[id]) pl.items[id].locked = v; }); commit(v ? "Locked position and size" : "Unlocked"); }
  }
  function toggleHidden() {
    if (U.deco.length) { begin(); U.deco.forEach(function (id) { editDeco(id, function (d) { d.hidden = !d.hidden; }, true); }); return commit(); }
    if (U.sel.length) { var pl = ensurePage(); begin(); U.sel.forEach(function (id) { var it = pl.items[id]; if (it && !it.locked) it.hidden[U.device] = !it.hidden[U.device]; }); commit("Visibility on " + U.device + " changed"); }
  }

  // ---------------------------------------------------------------- top bar
  function setTool(t) { U.tool = t; if (t !== "select") { U.sel = []; U.deco = []; } $("#stage").classList.toggle("pan", t === "hand"); renderTop(); drawOverlay(); if (window.ADE_WS_SKETCH) window.ADE_WS_SKETCH.tool(t); renderPanels(); }
  function togglePreview() { U.preview = !U.preview; HOVER = null; drawOverlay(); renderTop(); status(U.preview ? "Live preview: interact with the site. Esc to return to editing." : ""); }
  function togglePanel(side) { $("#ws").classList.toggle(side + "-collapsed"); renderTop(); }
  function renderTop() {
    var t = clear($("#topbar")), pages = Object.keys(S.manifest.pages), routes = mappedRoutes();
    var pageSel = el("select", {"aria-label": "Page", onchange: function (e) { goPage(e.target.value); }}, routes.map(function (r) {
      var m = S.manifest.pages[r]; return el("option", {value: r, selected: r === U.page}, (m ? m.label : r[0].toUpperCase() + r.slice(1)) + (m ? "" : " (preview only)"));
    }));
    var toolBtn = function (k, ic, name, key) { return btn(name, {icon: ic, pressed: U.tool === k, kbd: key, on: function () { setTool(k); }}); };
    add(t, [
      el("div", {"class": "brand"}, el("div", {"class": "brand-mark"}, icon("mark")),
        el("div", {"class": "crumbs"}, el("span", {"class": "proj", text: S.project.name, title: S.project.sessionDir}), el("span", {"class": "slash", text: "/"}), pageSel)),
      el("div", {"class": "sep"}),
      el("div", {"class": "tools", role: "group", "aria-label": "Tools"}, toolBtn("select", "cursor", "Select & move", "V"), toolBtn("hand", "hand", "Pan", "H / Space")),
      el("div", {"class": "tools", role: "group", "aria-label": "Sketch tools"}, toolBtn("pen", "pen", "Pencil", "P"), toolBtn("rect", "rect", "Rectangle", "R"),
        toolBtn("ellipse", "ellipse", "Ellipse", "O"), toolBtn("line", "line", "Line", "L"), toolBtn("arrow", "arrow", "Arrow", "A"),
        toolBtn("text", "text", "Text note", "T"), toolBtn("eraser", "eraser", "Eraser", "E")),
      el("div", {"class": "sep"}),
      btn("Undo", {icon: "undo", kbd: "Ctrl+Z", on: undo, disabled: !U.hist.length}), btn("Redo", {icon: "redo", kbd: "Ctrl+Shift+Z", on: redo, disabled: !U.fut.length}),
      el("div", {"class": "grow"}),
      el("div", {"class": "zoom"}, btn("Zoom out", {icon: "minus", kbd: "Ctrl+−", on: function () { zoomTo(U.zoom / 1.2); }}),
        el("button", {"class": "val", id: "zoomval", type: "button", "data-tip": "Zoom to fit", "data-kbd": "Ctrl+0", onclick: fit, text: Math.round(U.zoom * 100) + "%"}),
        btn("Zoom in", {icon: "plus", kbd: "Ctrl+=", on: function () { zoomTo(U.zoom * 1.2); }})),
      el("div", {"class": "seg", role: "group", "aria-label": "Device"}, DEVICES.map(function (d, i) {
        return btn(d[0].toUpperCase() + d.slice(1), {icon: d, pressed: U.device === d, kbd: String(i + 1), on: function () { setDevice(d); }});
      })),
      el("div", {"class": "sep"}),
      btn("Preview (interact with the site)", {icon: "play", pressed: U.preview, on: togglePreview}),
      btn("Compare directions", {icon: "compare", pressed: !!$(".compare"), on: toggleCompare}),
      btn("Evaluate", {icon: "gauge", text: "Evaluate", on: evaluate, tip: "Check layout on all devices, overlaps, contrast"}),
      btn("Export", {icon: "download", on: exportDesign, tip: "Export the approved design system"}),
      el("div", {"class": "sep"}),
      btn(D.dirty ? "Review changes" : "Approve", {cls: "primary", text: D.dirty ? "Review changes" : "Approve", icon: "check", kbd: "Ctrl+Enter", on: review,
                                               disabled: !D.dirty && !S.pending, tip: D.dirty ? "Review your edits, then save as pending or approve" : S.pending ? "Approve pending change " + S.pending.changeId : "Nothing to approve"}),
      btn("Theme", {icon: document.documentElement.getAttribute("data-theme") === "dark" ? "sun" : "moon", on: toggleTheme, tip: "Light / dark"}),
      btn("Keyboard shortcuts", {icon: "keyboard", kbd: "?", on: shortcuts})
    ]);
  }
  function toggleTheme() {
    var dark = document.documentElement.getAttribute("data-theme") !== "dark";
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    try { localStorage.setItem("ade-ws-theme", dark ? "dark" : "light"); } catch (e) { /* ignore */ }
    renderTop();
  }

  // ---------------------------------------------------------------- left panels
  var LEFT = [["layers", "layers", "Layers"], ["pages", "pages", "Pages"], ["templates", "templates", "Templates"], ["components", "components", "Components"],
              ["assets", "assets", "Assets"], ["history", "history", "Version history"]];
  function renderLeft() {
    var L = clear($("#left"));
    var rail = el("nav", {"class": "rail", role: "tablist", "aria-label": "Panels", "aria-orientation": "vertical"}, LEFT.map(function (t) {
      var b = btn(t[2], {icon: t[1], on: function () { if ($("#ws").classList.contains("left-collapsed")) togglePanel("left"); U.left = t[0]; remember(); renderLeft(); }});
      b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(U.left === t[0])); return b;
    }), el("div", {"class": "sp"}), btn("Collapse panel", {icon: "panelLeft", kbd: "Ctrl+B", on: function () { togglePanel("left"); }}));
    var title = LEFT.filter(function (t) { return t[0] === U.left; })[0][2];
    var body = el("div", {"class": "pbody", role: "tabpanel", "aria-label": title});
    var pane = el("div", {"class": "lpane"}, el("div", {"class": "phead"}, el("h2", {text: title}), leftHeadActions()), body);
    add(L, [rail, pane, resizer("left")]);
    ({layers: layersPanel, pages: pagesPanel, templates: templatesPanel, components: componentsPanel, assets: assetsPanel, history: historyPanel})[U.left](body);
  }
  function leftHeadActions() {
    if (U.left === "layers" && mapped()) return btn("Arrange this page", {icon: "grid", on: function () { if (ensurePage()) { begin(); commit("Page uses an arranged layout"); } }, tip: pageLayout() ? "Layout is arranged" : "Start arranging this page"});
    return null;
  }
  function kindIcon(kind) { return {page: "page", header: "header", group: "group", kpi: "kpi", summary: "summary", list: "list", chart: "chart", table: "list"}[kind] || "card"; }
  function layersPanel(body) {
    var m = mapped();
    if (!m) return add(body, el("div", {"class": "empty"}, icon("info"), "This page is preview-only. Its components are not mapped to the design model, so they cannot be selected or moved. Ask the Agent to map it, or choose Dashboard or Analytics."));
    var pl = pageLayout() || S.defaultLayout.pages[U.page];
    var list = el("ul", {"class": "list", role: "tree", "aria-label": "Layers"});
    function row(id, depth) {
      var n = m.nodes[id], it = pl.items[id], hidden = it && it.hidden && it.hidden[U.device], locked = it && it.locked;
      var li = el("li", {role: "treeitem", "aria-selected": String(U.sel.indexOf(id) >= 0)});
      var item = el("div", {"class": "item" + (hidden ? " dim" : ""), "aria-selected": String(U.sel.indexOf(id) >= 0), tabindex: "0", style: "padding-left:" + (6 + depth * 14) + "px",
                            onclick: function (e) { if (e.shiftKey) toggle(U.sel, id); else U.sel = [id]; U.deco = []; renderPanels(); drawOverlay(); },
                            onkeydown: function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); U.sel = [id]; U.deco = []; renderPanels(); drawOverlay(); } }},
        icon(kindIcon(n.kind), "layer-kind"), el("span", {"class": "name", text: n.label}),
        it ? el("span", {"class": "meta", text: it.span[U.device] + "/12"}) : null,
        id !== m.root ? el("span", {"class": "acts" + (hidden || locked ? " show" : "")},
          btn(hidden ? "Show on " + U.device : "Hide on " + U.device, {icon: hidden ? "eyeOff" : "eye", on: function (e) { e.stopPropagation(); U.sel = [id]; toggleHidden(); }}),
          btn(locked ? "Unlock" : "Lock position & size", {icon: locked ? "lock" : "unlock", on: function (e) { e.stopPropagation(); U.sel = [id]; U.deco = []; toggleLock(); }})) : null);
      li.appendChild(item); list.appendChild(li);
      (pl.decorations || []).filter(function (d) { return d.anchor === id; }).forEach(function (d) {
        list.appendChild(el("li", {role: "treeitem"}, el("div", {"class": "item" + (d.hidden ? " dim" : ""), "aria-selected": String(U.deco.indexOf(d.id) >= 0), tabindex: "0", style: "padding-left:" + (20 + depth * 14) + "px",
          onclick: function () { U.deco = [d.id]; U.sel = []; renderPanels(); drawOverlay(); }},
          icon("deco", "layer-kind"), el("span", {"class": "name", text: d.name || d.id}), el("span", {"class": "meta", text: d.layer === "front" ? "front" : "behind"}))));
      });
      if (pl.containers[id]) kids(pl, id).forEach(function (c) { row(c, depth + 1); });
    }
    row(m.root, 0);
    add(body, [list, el("div", {"class": "sect"}, el("p", {"class": "muted small", text: pageLayout() ? "Arranged layout: drag components on the canvas or use ←/→ to reorder, Shift+←/→ to change width." : "Template composition. Your first move or resize turns this page into an arranged layout (nothing else changes)."}))]);
  }
  function pagesPanel(body) {
    var list = el("ul", {"class": "list"});
    mappedRoutes().forEach(function (r) {
      var m = S.manifest.pages[r], has = !!pageLayout(r);
      list.appendChild(el("li", null, el("button", {"class": "item", type: "button", "aria-selected": String(r === U.page), onclick: function () { goPage(r); }},
        icon(m ? "page" : "eye", "layer-kind"), el("span", {"class": "name", text: m ? m.label : r[0].toUpperCase() + r.slice(1)}),
        el("span", {"class": "chip" + (m ? (has ? " sel" : "") : ""), text: m ? (has ? "Arranged" : "Editable") : "Preview only"}))));
    });
    add(body, [list, el("div", {"class": "sect"}, el("p", {"class": "muted small", text: "Editable pages have a component map (semantic ids). Preview-only pages render the real site but are not mapped yet — they are never silently made draggable."}))]);
  }
  function swatches(p) {
    return el("div", {"class": "swatches"}, [p.accent, {slate: "#64748b", gray: "#6b7280", zinc: "#71717a", stone: "#78716c", sand: "#8a7f6c"}[p.neutral] || "#888", p.theme === "dark" ? "#111827" : "#f8fafc"]
      .map(function (c) { return el("i", {style: "background:" + c}); }));
  }
  function templatesPanel(body) {
    if (!S.candidates.length) return add(body, el("div", {"class": "empty"}, icon("templates"), "No candidate directions in this session yet. Ask the Agent to recommend directions (session recommend)."));
    S.candidates.forEach(function (c) {
      var on = U.view === "candidate" && U.candidate === c.candidateId, cmp = U.compare.indexOf(c.candidateId) >= 0, p = c.params || {};
      body.appendChild(el("div", {"class": "card" + (on ? " sel" : "")},
        el("div", {"class": "ch"}, swatches(p), el("b", {text: c.name || c.candidateId}), el("span", {"class": "chip", text: "#" + (c.rank || "–")})),
        el("div", {"class": "cb small", text: [p.layout, p.nav, p.font, p.radius + " radius", p.density].filter(Boolean).join(" · ")}),
        el("div", {"class": "cf"},
          btn(on ? "Previewing" : "Preview", {cls: "outline", text: on ? "Previewing" : "Preview", tip: "Show this direction with your layout (nothing is changed)", on: function () {
            if (on) { U.view = "draft"; U.candidate = null; } else { U.view = "candidate"; U.candidate = c.candidateId; } push(); sizeFrame(); renderLeft(); }}),
          btn("Compare", {cls: cmp ? "on" : "", text: "Compare", pressed: cmp, on: function () { toggle(U.compare, c.candidateId); if (U.compare.length > 3) U.compare.shift(); renderLeft(); if ($(".compare")) { closeCompare(); toggleCompare(); } }}),
          el("span", {"class": "grow"}),
          btn("Use this direction", {cls: "outline", text: "Use", tip: "Make this the base direction (becomes a pending change for your approval)", on: function () { chooseDirection(c); }}))));
    });
  }
  function chooseDirection(c) {
    if (S.pending) return toast("Change " + S.pending.changeId + " is pending: approve or reject it first (History).", true);
    dialog("Use “" + (c.name || c.candidateId) + "” as the design direction?", el("div", null,
      el("p", {text: "This creates a pending change. Your arranged page layouts are kept. Nothing becomes official until you approve it."})),
      [{label: "Cancel"}, {label: "Create pending change", cls: "primary", on: function () {
        act("select", {candidate: c.candidateId}).then(function (r) { toast("Pending change " + r.result + " created — review it in History"); U.view = "pending"; U.candidate = null; return loadState(); });
      }}]);
  }
  function componentsPanel(body) {
    var m = mapped();
    if (!m) return add(body, el("div", {"class": "empty"}, icon("components"), "No component map for this page."));
    var kinds = {};
    Object.keys(m.nodes).forEach(function (id) { var n = m.nodes[id]; if (n.kind !== "page") (kinds[n.kind] = kinds[n.kind] || []).push(id); });
    Object.keys(kinds).sort().forEach(function (k) {
      var sect = el("div", {"class": "sect"}, el("h3", null, icon(kindIcon(k)), k[0].toUpperCase() + k.slice(1), el("span", {"class": "sp"}), el("span", {"class": "chip", text: String(kinds[k].length)})));
      kinds[k].forEach(function (id) { sect.appendChild(el("button", {"class": "item", type: "button", onclick: function () { U.sel = [id]; U.deco = []; renderPanels(); drawOverlay(); }},
        el("span", {"class": "name", text: m.nodes[id].label}), el("code", {"class": "meta", text: m.nodes[id].scope || "layout only"}))); });
      body.appendChild(sect);
    });
    body.appendChild(el("div", {"class": "sect"}, el("p", {"class": "muted small", text: "Components keep their content, data and behaviour. You can arrange, resize, hide per device, lock, and restyle them within their design scope."})));
  }
  var PRESETS = [
    {id: "wave", name: "Wave lines", viewBox: [0, 0, 240, 80], paths: [0, 14, 28].map(function (o, i) { return {d: "M0 " + (40 + o) + "C40 " + (10 + o) + " 80 " + (70 + o) + " 120 " + (40 + o) + "S200 " + (10 + o) + " 240 " + (40 + o), fill: "none", stroke: "token:accent", strokeWidth: 2, opacity: [0.9, 0.5, 0.25][i], cap: "round"}; }), box: {x: 58, y: -10, w: 40, h: 60}},
    {id: "rings", name: "Concentric rings", viewBox: [0, 0, 120, 120], paths: [56, 42, 28].map(function (r, i) { return {d: "M" + (60 - r) + " 60A" + r + " " + r + " 0 1 0 " + (60 + r) + " 60A" + r + " " + r + " 0 1 0 " + (60 - r) + " 60Z", fill: "none", stroke: "token:accent", strokeWidth: 1.5, opacity: [0.25, 0.4, 0.6][i], cap: "round"}; }), box: {x: 78, y: -20, w: 30, h: 80}},
    {id: "dots", name: "Dot grid", viewBox: [0, 0, 100, 60], paths: [{d: (function () { var s = ""; for (var y = 5; y < 60; y += 12) for (var x = 5; x < 100; x += 12) s += "M" + x + " " + y + "h0.1"; return s; })(), fill: "none", stroke: "token:border-strong", strokeWidth: 3, opacity: 1, cap: "round"}], box: {x: 70, y: 10, w: 26, h: 60}},
    {id: "arc", name: "Corner arc", viewBox: [0, 0, 100, 100], paths: [{d: "M100 0A100 100 0 0 1 0 100", fill: "none", stroke: "token:accent", strokeWidth: 2, opacity: 0.6, cap: "round"}, {d: "M100 20A80 80 0 0 1 20 100", fill: "none", stroke: "token:accent", strokeWidth: 1, opacity: 0.35, cap: "round"}], box: {x: 80, y: 0, w: 20, h: 100}},
    {id: "blob", name: "Soft blob", viewBox: [0, 0, 200, 160], paths: [{d: "M40 30C80 -10 170 10 185 70S140 165 80 150 0 70 40 30Z", fill: "token:accent-subtle", stroke: "none", strokeWidth: 0, opacity: 1, cap: "round"}], box: {x: 70, y: -30, w: 34, h: 140}}
  ];
  function assetsPanel(body) {
    var pl = pageLayout(), anchor = U.sel[0] || (mapped() && mapped().root);
    var sect = el("div", {"class": "sect"}, el("h3", null, "Decoration presets", el("span", {"class": "sp"})),
      el("p", {"class": "muted small", text: "Added behind “" + (anchor ? label(anchor) : "—") + "”, in its design colours. Editable vector data."}),
      el("div", {"class": "cands", style: "grid-template-columns:1fr 1fr;margin:6px 0 0"}, PRESETS.map(function (p) {
        return el("button", {"class": "cand", type: "button", "aria-label": "Add " + p.name, onclick: function () {
          if (!anchor) return toast("This page is not mapped", true);
          addDecoration({id: p.id, name: p.name, anchor: anchor, box: clone(p.box), rotate: 0, opacity: 1, layer: "back", viewBox: p.viewBox, paths: clone(p.paths), locked: false, hidden: false, source: {method: "preset"}});
        }}, el("div", {"class": "pv", style: "height:64px"}, decoSvg(p)), el("div", {"class": "cl"}, el("span", {"class": "small", text: p.name})));
      })),
      el("div", {"class": "row", style: "margin-top:8px"}, btn("Import SVG", {cls: "outline", icon: "download", text: "Import SVG…", on: importSvg, tip: "Paste SVG code; it is checked and converted to safe vector data"})));
    body.appendChild(sect);
    var ds = el("div", {"class": "sect"}, el("h3", null, "On this page"));
    var decs = (pl && pl.decorations) || [];
    if (!decs.length) ds.appendChild(el("p", {"class": "muted small", text: "No decorations yet. Use a preset, draw a sketch (P), or import an SVG."}));
    decs.forEach(function (d) { ds.appendChild(el("button", {"class": "item", type: "button", "aria-selected": String(U.deco.indexOf(d.id) >= 0), onclick: function () { U.deco = [d.id]; U.sel = []; renderPanels(); drawOverlay(); }},
      icon("deco", "layer-kind"), el("span", {"class": "name", text: d.name || d.id}), el("span", {"class": "meta", text: (d.source || {}).method || ""}))); });
    body.appendChild(ds);
    var sk = el("div", {"class": "sect"}, el("h3", null, "Saved sketches"));
    if (!S.sketches.length) sk.appendChild(el("p", {"class": "muted small", text: "Sketches are saved when you interpret them; the original strokes are kept."}));
    S.sketches.slice().reverse().forEach(function (s) { sk.appendChild(el("div", {"class": "item"}, icon("pen", "layer-kind"), el("span", {"class": "name", text: s}))); });
    body.appendChild(sk);
  }
  function importSvg() {
    var ta = el("textarea", {"class": "ta", rows: "8", placeholder: "<svg viewBox=\"0 0 100 100\">…</svg>", "aria-label": "SVG code"});
    dialog("Import SVG as a decoration", el("div", null, el("p", {text: "Only shapes and paths are accepted. Scripts, event handlers, links, styles, images and external resources are refused."}), ta),
      [{label: "Cancel"}, {label: "Import", cls: "primary", on: function () {
        var anchor = U.sel[0] || (mapped() && mapped().root);
        act("svg-import", {svg: ta.value, anchor: anchor, id: "imported"}).then(function (r) { addDecoration(r.decoration); toast("SVG checked and added as vector data"); });
      }}]);
  }
  function historyPanel(body) {
    if (S.pending) {
      var p = S.pending;
      body.appendChild(el("div", {"class": "card sel"}, el("div", {"class": "ch"}, el("span", {"class": "chip warn", text: "Pending"}), el("b", {text: p.changeId + " · " + p.kind})),
        el("div", {"class": "cb small"}, el("div", {text: (p.note || "No note") + " — from " + (p.source || "?")}), el("div", {"class": "muted", text: p.diff.length + " change(s) · " + (p.createdAt || "")})),
        el("div", {"class": "cf"}, btn("Preview", {cls: U.view === "pending" ? "on" : "outline", text: U.view === "pending" ? "Previewing" : "Preview", on: function () { U.view = U.view === "pending" ? "draft" : "pending"; push(); sizeFrame(); renderLeft(); }}),
          el("span", {"class": "grow"}), btn("Reject", {cls: "outline", text: "Reject", on: rejectPending}), btn("Approve", {cls: "primary", text: "Approve…", on: approveDialog}))));
    }
    if (D.dirty) body.appendChild(el("div", {"class": "card"}, el("div", {"class": "ch"}, el("span", {"class": "chip", text: "Draft"}), el("b", {text: "Unsaved workspace edits"})),
      el("div", {"class": "cb small", text: (D.savedAt ? "Kept locally " + D.savedAt.slice(11) : "Not saved yet") + " · based on " + (D.baseHead || S.head)}),
      el("div", {"class": "cf"}, btn("Discard", {cls: "outline", text: "Discard", on: discardDraft}), el("span", {"class": "grow"}), btn("Review", {cls: "primary", text: "Review…", on: review}))));
    var sect = el("div", {"class": "sect"}, el("h3", null, "Approved versions", el("span", {"class": "sp"}),
      btn("Step back one approved version", {icon: "undo", on: function () { act("undo").then(loadState); }, disabled: !S.versions.length}),
      btn("Step forward", {icon: "redo", on: function () { act("redo").then(loadState); }, disabled: !S.redo.length})));
    var list = el("ul", {"class": "list", style: "padding:0"});
    S.versions.slice().reverse().forEach(function (v) {
      list.appendChild(el("li", null, el("div", {"class": "item" + (v.versionId === S.head ? " sel" : ""), style: "height:auto;padding:6px"},
        el("div", {"class": "name"}, el("div", null, el("b", {text: v.versionId}), " ", el("span", {"class": "muted", text: v.kind + (v.hasLayout ? " · layout" : "")})),
          el("div", {"class": "muted small", text: (v.note || v.template || "") + (v.approvedAt ? " · " + v.approvedAt.replace("T", " ").slice(0, 16) : "")})),
        el("span", {"class": "chip " + (v.userConfirmed ? "ok" : ""), text: v.userConfirmed ? "confirmed" : "not confirmed"}),
        v.versionId !== S.head ? el("span", {"class": "acts"}, btn("Roll back to " + v.versionId + " (as a pending change)", {icon: "history", on: function () { act("rollback", {version: v.versionId}).then(function () { toast("Rollback is pending — approve it to apply"); return loadState(); }); }})) : null)));
    });
    sect.appendChild(list); body.appendChild(sect);
    var log = el("div", {"class": "sect"}, el("h3", null, "Activity"));
    S.log.slice().reverse().slice(0, 12).forEach(function (l) { log.appendChild(el("div", {"class": "row small"}, el("span", {"class": "muted", style: "width:44px;flex:none", text: (l.at || "").slice(11, 16)}), el("span", {text: l.action + " " + (l.versionId || l.changeId || l.lockId || "") + (l.by ? " · " + l.by : "")}))); });
    body.appendChild(log);
  }
  function resizer(side) {
    var r = el("div", {"class": "resizer", role: "separator", "aria-orientation": "vertical", "aria-label": "Resize panel", tabindex: "0"});
    r.addEventListener("pointerdown", function (e) {
      r.classList.add("drag"); r.setPointerCapture(e.pointerId);
      var mv = function (ev) { var w = side === "left" ? ev.clientX : innerWidth - ev.clientX; document.documentElement.style.setProperty("--" + side, clamp(w, side === "left" ? 200 : 240, 520) + "px"); };
      var up = function () { r.classList.remove("drag"); r.removeEventListener("pointermove", mv); r.removeEventListener("pointerup", up); };
      r.addEventListener("pointermove", mv); r.addEventListener("pointerup", up);
    });
    r.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      var cur = parseInt(getComputedStyle(document.documentElement).getPropertyValue("--" + side)) || (side === "left" ? 264 : 296);
      var d = (e.key === "ArrowRight" ? 16 : -16) * (side === "left" ? 1 : -1);
      document.documentElement.style.setProperty("--" + side, clamp(cur + d, side === "left" ? 200 : 240, 520) + "px");
    });
    return r;
  }

  // ---------------------------------------------------------------- right panel (inspector / assistant / proposal)
  function renderRight() {
    var R = clear($("#right"));
    var tabs = [["design", "Design"], ["assistant", "Assistant"]].concat(U.proposal ? [["proposal", "Proposal"]] : []);
    if (U.right === "proposal" && !U.proposal) U.right = "design";
    R.appendChild(el("div", {"class": "tabs", role: "tablist"}, tabs.map(function (t) {
      var b = btn(t[1], {text: t[1], tip: false, on: function () { U.right = t[0]; renderRight(); }}); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(U.right === t[0])); return b;
    }), el("span", {"class": "grow"}), btn("Collapse inspector", {icon: "panelRight", kbd: "Ctrl+I", on: function () { togglePanel("right"); }})));
    var body = el("div", {"class": "pbody", style: "padding-top:0"});
    R.appendChild(body);
    if (U.right === "assistant") { body.style.padding = "0"; assistant(R, body); }
    else if (U.right === "proposal") window.ADE_WS_SKETCH.proposalPanel(body, U.proposal);
    else if (U.deco.length === 1) decoInspector(body, findDeco(U.deco[0]));
    else if (U.sel.length === 1) compInspector(body, U.sel[0]);
    else if (U.sel.length > 1 || U.deco.length > 1) multiInspector(body);
    else pageInspector(body);
    R.appendChild(resizer("right"));
  }
  function section(title, kids, actions) { return el("div", {"class": "sect"}, el("h3", null, title, el("span", {"class": "sp"}), actions || null), kids); }
  function seg(values, cur, on, labels) {
    return el("div", {"class": "seg"}, values.map(function (v, i) { return btn(labels ? labels[i] : v, {text: labels ? labels[i] : v, pressed: cur === v, tip: false, on: function () { on(v); }}); }));
  }
  function numField(val, unit, on, opts) {
    opts = opts || {};
    var inp = el("input", {type: "number", value: val === null || val === undefined ? "" : val, placeholder: opts.ph || "auto", min: opts.min, max: opts.max, step: opts.step || 1, "aria-label": opts.aria});
    inp.addEventListener("change", function () { on(inp.value === "" ? null : Number(inp.value)); });
    return el("label", {"class": "field"}, inp, unit ? el("span", {"class": "unit", text: unit}) : null);
  }
  function compInspector(body, id) {
    var m = mapped(), n = m.nodes[id], pl = pageLayout(), it = pl && pl.items[id];
    var src = it || (S.defaultLayout.pages[U.page].items[id]);
    add(body, el("div", {"class": "sel-head"}, el("div", {"class": "ic"}, icon(kindIcon(n.kind))),
      el("div", {"class": "t"}, el("b", {text: n.label}), el("code", {text: id})), el("span", {"class": "chip sel", text: n.kind})));
    if (!pl) body.appendChild(el("div", {"class": "sect"}, el("div", {"class": "note", text: "This page still uses the template composition. Any change below turns it into an arranged layout."})));
    var parents = Object.keys((pl || S.defaultLayout.pages[U.page]).containers).filter(function (c) { return c !== id && !(pl && isAncestor(pl, id, c)); });
    var sib = kids(pl || S.defaultLayout.pages[U.page], src.parent);
    add(body, section("Layout", [
      el("div", {"class": "row"}, el("label", {text: "Container"}), el("select", {"class": "select", "aria-label": "Container", onchange: function (e) { moveItem(id, e.target.value, 999); }},
        parents.map(function (c) { return el("option", {value: c, selected: c === src.parent}, label(c)); }))),
      el("div", {"class": "row"}, el("label", {text: "Order"}), el("span", {"class": "small", text: (sib.indexOf(id) + 1) + " of " + sib.length, style: "flex:1"}),
        btn("Move earlier", {icon: "up", kbd: "←", on: function () { moveItem(id, src.parent, sib.indexOf(id) - 1); }, disabled: sib.indexOf(id) <= 0}),
        btn("Move later", {icon: "down", kbd: "→", on: function () { moveItem(id, src.parent, sib.indexOf(id) + 1); }, disabled: sib.indexOf(id) >= sib.length - 1})),
      el("div", {"class": "row"}, el("label", {text: "Width · " + U.device}), spanBar(src.span[U.device], function (v) { setItem(id, "span", v); }), el("span", {"class": "small", style: "width:34px;text-align:right", text: src.span[U.device] + "/12"})),
      el("div", {"class": "grid2", style: "margin-top:6px"}, numField(src.minWidth, "min W", function (v) { setItem(id, "minWidth", v); }, {aria: "Minimum width", min: 40, max: 2400}),
        numField(src.maxWidth, "max W", function (v) { setItem(id, "maxWidth", v); }, {aria: "Maximum width", min: 40, max: 2400})),
      el("div", {"class": "grid2", style: "margin-top:6px"}, numField(src.minHeight, "min H", function (v) { setItem(id, "minHeight", v); }, {aria: "Minimum height", min: 24, max: 3000, step: 8}), el("span")),
      el("div", {"class": "row", style: "margin-top:6px"}, el("label", {text: "Align"}), seg(["stretch", "start", "center", "end"], src.align || "stretch", function (v) { setItem(id, "align", v); }, ["Fill", "Start", "Center", "End"]))
    ]));
    if (n.container) {
      var c = (pl || S.defaultLayout.pages[U.page]).containers[id];
      add(body, section("Container", [
        el("div", {"class": "row"}, el("label", {text: "Arrange"}), seg(["grid", "row", "stack"], c.type, function (v) { setContainer(id, "type", v); }, ["Grid", "Row", "Stack"])),
        el("div", {"class": "row"}, el("label", {text: "Gap"}), numField(c.gap, "px", function (v) { setContainer(id, "gap", clamp(Math.round(v || 0), 0, 96)); }, {aria: "Gap", min: 0, max: 96})),
        el("div", {"class": "row"}, el("label", {text: "Align items"}), seg(["stretch", "start", "center", "end"], c.align || "stretch", function (v) { setContainer(id, "align", v); }, ["Fill", "Start", "Center", "End"]))
      ]));
    }
    add(body, section("Responsive", [el("div", {"class": "kv"}, DEVICES.map(function (d) {
      return [el("dt", null, btn(d, {icon: d, text: d[0].toUpperCase() + d.slice(1), pressed: U.device === d, tip: "Check on " + d, on: function () { setDevice(d); }})),
              el("dd", {"class": "row"}, el("span", {"class": "small", style: "flex:1", text: (src.hidden && src.hidden[d]) ? "hidden" : "span " + src.span[d] + "/12"}))];
    })), el("p", {"class": "muted small", style: "margin:6px 0 0", text: "Widths are set per device. Desktop edits never change tablet or mobile; check them with 2 and 3."})]));
    styleSections(body, n.scope);
    var locks = S.locks.concat(S.brandLocks).filter(function (l) { return l.scope === n.scope || l.scope === "global"; });
    add(body, section("Design lock", [
      el("div", {"class": "row"}, el("label", {text: "Position"}), btn(src.locked ? "Locked" : "Unlocked", {icon: src.locked ? "lock" : "unlock", text: src.locked ? "Locked" : "Unlocked", cls: "outline", kbd: "Ctrl+L", on: function () { U.sel = [id]; toggleLock(); }})),
      locks.length ? el("div", {"class": "taglist", style: "margin-top:6px"}, locks.map(function (l) { return el("span", {"class": "chip", title: l.reason, text: (l.scope === "global" ? "" : l.scope + " ") + l.param + " = " + l.value + " 🔒"}); })) : null,
      n.scope ? el("div", {"class": "row", style: "margin-top:6px"}, lockParamSelect(n.scope)) : null
    ]));
    add(body, section("Protected", [el("div", {"class": "taglist"}, n.protected.map(function (p) { return el("span", {"class": "chip", text: p}); })),
      el("p", {"class": "muted small", style: "margin:6px 0 0", text: "Layout and style can change here; content, data and behaviour change only through the Agent and Design-to-Code (preview, approval, tests, rollback)."})]));
    add(body, section("AI Assistant", [btn("Ask the Agent about " + n.label, {cls: "outline", icon: "sparkle", text: "Ask about this component…", on: function () { U.right = "assistant"; renderRight(); var t = $("#chatbox"); if (t) t.focus(); }})]));
  }
  function spanBar(val, on) {
    var bar = el("div", {"class": "span-bar", role: "slider", tabindex: "0", "aria-label": "Column span", "aria-valuemin": "1", "aria-valuemax": "12", "aria-valuenow": String(val)});
    for (var i = 1; i <= 12; i++) (function (i) { bar.appendChild(el("i", {"class": i <= val ? "on" : "", onclick: function () { on(i); }})); })(i);
    bar.addEventListener("keydown", function (e) { if (e.key === "ArrowRight" || e.key === "ArrowUp") { e.preventDefault(); on(clamp(val + 1, 1, 12)); } if (e.key === "ArrowLeft" || e.key === "ArrowDown") { e.preventDefault(); on(clamp(val - 1, 1, 12)); } });
    return bar;
  }
  var GROUPS = [["Typography", ["font", "heading_font", "heading", "font_size"]], ["Color", ["accent", "neutral", "theme", "backdrop"]], ["Spacing", ["spacing", "density"]],
                ["Border", ["radius", "card", "button", "badge"]], ["Shadow", ["shadow"]], ["Component style", ["kpi_style", "chart_style", "chart", "table", "table_layout", "form_layout", "calendar_view", "icon", "motion"]],
                ["Structure", ["layout", "nav", "nav_style"]]];
  function styleSections(body, scope) {
    if (!REG || !ENGINE) return add(body, section("Style", [el("div", {"class": "note", text: "Style controls need the Studio engine (studio/engine.js + state.js) next to this session."})]));
    var kind = scope ? scope.split(":")[0] : "global";
    GROUPS.forEach(function (g) {
      var ps = g[1].filter(function (p) { return REG[p] && (REG[p].scopes || ["global"]).indexOf(kind) >= 0; });
      if (!ps.length) return;
      add(body, section(g[0], ps.map(function (p) { return paramRow(scope || "global", p); })));
    });
  }
  function paramRow(scope, p) {
    var spec = REG[p], cur = paramValue(scope, p), name = (spec.label || p.replace(/_/g, " ")).replace(/^./, function (x) { return x.toUpperCase(); });
    var setter = function (v) {
      begin();
      D.ops = D.ops.filter(function (o) { return !((o.scope || "global") === scope && o.param === p); });
      var headVal = null; try { headVal = ENGINE.resolve(REG, headConfig(), scope)[p]; } catch (e) { /* ignore */ }
      if (v !== headVal) D.ops.push({scope: scope, param: p, value: v});
      commit(name + " → " + v + (scope !== "global" ? " (" + scope + ")" : ""));
    };
    var ctl;
    if (spec.values === "hex" || spec.type === "color") ctl = el("label", {"class": "field"}, el("input", {type: "color", "class": "swatch-in", value: cur || "#3b5bdb", "aria-label": name, onchange: function (e) { setter(e.target.value.toLowerCase()); }}), el("code", {"class": "small", text: cur || ""}));
    else ctl = el("select", {"class": "select", "aria-label": name, onchange: function (e) { var v = e.target.value; setter(/^\d+$/.test(v) ? Number(v) : v); }},
      (spec.values || []).map(function (v) { return el("option", {value: v, selected: String(v) === String(cur)}, String(v)); }));
    var locked = S.locks.concat(S.brandLocks).filter(function (l) { return l.param === p && (l.scope === scope || l.scope === "global"); })[0];
    return el("div", {"class": "row"}, el("label", {text: name}), ctl, locked ? el("span", {title: "Locked: " + locked.reason}, icon("lock")) : null);
  }
  function lockParamSelect(scope) {
    var kind = scope.split(":")[0];
    var opts = REG ? Object.keys(REG).filter(function (p) { return (REG[p].scopes || ["global"]).indexOf(kind) >= 0 && REG[p].lockable !== false; }) : [];
    var s = el("select", {"class": "select", "aria-label": "Lock a property"}, el("option", {value: ""}, "Lock a property…"), opts.map(function (p) { return el("option", {value: p}, p.replace(/_/g, " ")); }));
    s.addEventListener("change", function () {
      var p = s.value; if (!p) return;
      if (!S.head) return toast("Approve a design first; locks keep approved values.", true);
      act("lock", {scope: scope, param: p, reason: "locked in the workspace"}).then(function (r) { toast("Locked " + p + " at " + scope + " (" + r.result + ")"); return loadState(); });
    });
    return s;
  }
  function decoInspector(body, d) {
    if (!d) return pageInspector(body);
    var upd = function (fn) { editDeco(d.id, fn); };
    var tokenSel = function (val, on, aria) {
      return el("select", {"class": "select", "aria-label": aria, onchange: function (e) { on(e.target.value); }},
        ["none"].concat(S.tokens.map(function (t) { return "token:" + t; })).concat(/^#/.test(val || "") ? [val] : []).map(function (t) { return el("option", {value: t, selected: t === val}, t.replace("token:", "")); }));
    };
    var p0 = d.paths[0] || {};
    add(body, el("div", {"class": "sel-head"}, el("div", {"class": "ic"}, icon("deco")), el("div", {"class": "t"}, el("b", {text: d.name || d.id}), el("code", {text: d.id + " · in " + d.anchor})),
      el("span", {"class": "chip", text: "Free canvas"})));
    add(body, [section("Position · % of " + label(d.anchor), [
      el("div", {"class": "grid2"}, numField(d.box.x, "X %", function (v) { upd(function (x) { x.box.x = clamp(v || 0, -50, 150); }); }, {aria: "X", step: 0.5}),
        numField(d.box.y, "Y %", function (v) { upd(function (x) { x.box.y = clamp(v || 0, -50, 150); }); }, {aria: "Y", step: 0.5})),
      el("div", {"class": "grid2", style: "margin-top:6px"}, numField(d.box.w, "W %", function (v) { upd(function (x) { x.box.w = clamp(v || 1, 0.5, 200); }); }, {aria: "Width", step: 0.5}),
        numField(d.box.h, "H %", function (v) { upd(function (x) { x.box.h = clamp(v || 1, 0.5, 200); }); }, {aria: "Height", step: 0.5})),
      el("div", {"class": "grid2", style: "margin-top:6px"}, numField(d.rotate || 0, "°", function (v) { upd(function (x) { x.rotate = clamp(v || 0, -360, 360); }); }, {aria: "Rotation"}),
        el("select", {"class": "select", "aria-label": "Anchor", onchange: function (e) { upd(function (x) { x.anchor = e.target.value; }); }}, Object.keys(mapped().nodes).map(function (n) { return el("option", {value: n, selected: n === d.anchor}, label(n)); }))),
      el("p", {"class": "muted small", style: "margin:6px 0 0", text: "Positions are relative to the anchor, so the decoration scales with it on every device. Drag on the canvas; Alt disables snapping."})]),
    section("Appearance", [
      el("div", {"class": "row"}, el("label", {text: "Opacity"}), el("input", {type: "range", min: "5", max: "100", value: String(Math.round((d.opacity || 1) * 100)), "aria-label": "Opacity", onchange: function (e) { upd(function (x) { x.opacity = Number(e.target.value) / 100; }); }})),
      el("div", {"class": "row"}, el("label", {text: "Layer"}), seg(["back", "front"], d.layer || "back", function (v) { upd(function (x) { x.layer = v; }); }, ["Behind content", "Above content"])),
      el("div", {"class": "row"}, el("label", {text: "Stroke"}), tokenSel(p0.stroke, function (v) { upd(function (x) { x.paths.forEach(function (p) { if (p.stroke !== "none" || v !== "none") p.stroke = v; }); }); }, "Stroke colour")),
      el("div", {"class": "row"}, el("label", {text: "Fill"}), tokenSel(p0.fill, function (v) { upd(function (x) { x.paths.forEach(function (p) { if (p.fill !== "none") p.fill = v; }); x.paths[0].fill = v; }); }, "Fill colour")),
      el("div", {"class": "row"}, el("label", {text: "Stroke width"}), numField(p0.strokeWidth, "px", function (v) { upd(function (x) { x.paths.forEach(function (p) { if (p.stroke !== "none") p.strokeWidth = clamp(v || 1, 0, 64); }); }); }, {aria: "Stroke width", step: 0.5})),
      d.layer === "front" ? el("div", {"class": "note warn small", style: "margin-top:6px", text: "Above content: it never takes clicks, but Evaluate warns if it covers buttons, links or inputs."}) : null]),
    section("Arrange", [el("div", {"class": "row"},
      btn("Send backward", {icon: "down", kbd: "[", on: function () { orderDeco(-1); }}), btn("Bring forward", {icon: "up", kbd: "]", on: function () { orderDeco(1); }}),
      btn("Duplicate", {icon: "copy", kbd: "Ctrl+D", on: duplicateDeco}), btn(d.locked ? "Unlock" : "Lock", {icon: d.locked ? "lock" : "unlock", kbd: "Ctrl+L", on: toggleLock}),
      btn(d.hidden ? "Show" : "Hide", {icon: d.hidden ? "eyeOff" : "eye", kbd: "Ctrl+Shift+H", on: toggleHidden}), el("span", {"class": "grow"}), btn("Delete", {icon: "trash", cls: "danger", kbd: "Del", on: deleteSelection}))]),
    section("Source", [el("dl", {"class": "kv"}, el("dt", {text: "Method"}), el("dd", {text: (d.source || {}).method || "—"}), el("dt", {text: "Sketch"}), el("dd", {text: (d.source || {}).sketchId || "—"}),
      el("dt", {text: "Paths"}), el("dd", {text: String(d.paths.length)}))])]);
  }
  function multiInspector(body) {
    add(body, [el("div", {"class": "sel-head"}, el("div", {"class": "ic"}, icon("group")), el("div", {"class": "t"}, el("b", {text: (U.sel.length + U.deco.length) + " selected"}), el("code", {text: U.sel.concat(U.deco).join(", ")}))),
      section("Selection", [el("div", {"class": "row"}, btn("Hide on " + U.device, {cls: "outline", icon: "eyeOff", text: "Hide / show", on: toggleHidden}), btn("Lock", {cls: "outline", icon: "lock", text: "Lock / unlock", on: toggleLock})),
        U.deco.length ? el("div", {"class": "row"}, btn("Delete decorations", {cls: "outline danger", icon: "trash", text: "Delete decorations", on: deleteSelection})) : null])]);
  }
  function pageInspector(body) {
    var m = mapped();
    add(body, el("div", {"class": "sel-head"}, el("div", {"class": "ic"}, icon("page")), el("div", {"class": "t"}, el("b", {text: m ? m.label : U.page}), el("code", {text: m ? "page:" + U.page : "preview only"})),
      el("span", {"class": "chip" + (pageLayout() ? " sel" : ""), text: pageLayout() ? "Arranged" : "Template"})));
    if (m) add(body, section("Page layout", [
      el("p", {"class": "muted small", style: "margin:0 0 6px", text: pageLayout() ? "Mapped components follow your arranged layout on this page." : "The template's composition applies. Select a component to start arranging."}),
      el("div", {"class": "row"}, btn("Select page", {cls: "outline", text: "Select page container", on: function () { U.sel = [m.root]; renderPanels(); drawOverlay(); }}),
        pageLayout() ? btn("Reset", {cls: "outline", text: "Reset to template", on: function () { begin(); delete D.layout.pages[U.page]; if (!Object.keys(D.layout.pages).length) D.layout = null; commit("Page reset to the template composition"); }}) : null)]));
    styleSections(body, m ? null : null);
    if (D.ops.length) add(body, section("Edited parameters", [el("ul", {"class": "difflist"}, D.ops.map(function (o) { return el("li", null, el("code", {text: o.scope || "global"}), el("code", {text: o.param}), el("code", {text: String(o.value)})); }))]));
  }

  // ---------------------------------------------------------------- assistant (deterministic first, Agent task second)
  var WORDS = {"dashboard.chart": ["chart", "graph", "图表", "图"], "dashboard.kpis": ["kpi", "key figure", "metrics", "指标", "数字"], "dashboard.recent": ["recent", "list", "records", "列表", "记录"],
               "dashboard.upcoming": ["upcoming", "schedule", "日程", "待办"], "dashboard.periods": ["summary", "period", "汇总"], "dashboard.head": ["header", "title", "标题"],
               "analytics.spend": ["spend", "chart", "图表"], "analytics.trend": ["trend", "趋势"], "analytics.categories": ["categor", "分类"]};
  function findComp(text) {
    var m = mapped(); if (!m) return null;
    var hits = Object.keys(WORDS).filter(function (id) { return m.nodes[id] && WORDS[id].some(function (w) { return text.indexOf(w) >= 0; }); });
    return hits[0] || (U.sel[0] && m.nodes[U.sel[0]] ? U.sel[0] : null);
  }
  function localCommand(raw) {
    var t = raw.toLowerCase(), id = findComp(t), pl, it;
    if (!id) return null;
    var right = /right|右/.test(t), left = /left|左/.test(t), top = /top|first|上|顶|前/.test(t), bottom = /bottom|last|下|底|后/.test(t);
    var wider = /wider|bigger|full|宽|大|整行/.test(t), narrower = /narrow|smaller|half|窄|小|一半/.test(t), hide = /hide|隐藏/.test(t), show = /show|显示/.test(t);
    if (!(right || left || top || bottom || wider || narrower || hide || show)) return null;
    pl = ensurePage(); if (!pl) return null; it = pl.items[id];
    if (it.locked) return "“" + label(id) + "” is locked; unlock it first.";
    begin();
    var did = [];
    if (right || left) {
      if (it.parent !== pl.root) { var old = it.parent; it.parent = pl.root; renumber(pl, old); }
      var sib = kids(pl, pl.root).filter(function (i) { return i !== id; });
      var nb = sib.filter(function (i) { return pl.items[i].span.desktop < 12 && !pl.items[i].hidden.desktop; })[0] || sib.filter(function (i) { return i !== pl.root; }).slice(-1)[0];
      var half = 6; it.span[U.device] = half;
      if (nb) { pl.items[nb].span[U.device] = 12 - half; var k = kids(pl, pl.root).filter(function (i) { return i !== id; }), j = k.indexOf(nb); k.splice(right ? j + 1 : j, 0, id); k.forEach(function (i, n) { pl.items[i].order = n; }); }
      did.push("placed " + label(id) + " on the " + (right ? "right" : "left") + (nb ? " of " + label(nb) : "") + " (span 6/12 on " + U.device + ")");
    }
    if (top || bottom) { var s2 = kids(pl, it.parent).filter(function (i) { return i !== id; }); s2.splice(top ? (pl.items[pl.root + ".head"] && it.parent === pl.root ? 1 : 0) : s2.length, 0, id); s2.forEach(function (i, n) { pl.items[i].order = n; }); did.push("moved " + label(id) + " to the " + (top ? "top" : "bottom")); }
    if (wider) { it.span[U.device] = /full|整行/.test(t) ? 12 : clamp(it.span[U.device] + 3, 1, 12); did.push("width " + it.span[U.device] + "/12"); }
    if (narrower) { it.span[U.device] = /half|一半/.test(t) ? 6 : clamp(it.span[U.device] - 3, 1, 12); did.push("width " + it.span[U.device] + "/12"); }
    if (hide || show) { it.hidden[U.device] = hide; did.push((hide ? "hidden" : "shown") + " on " + U.device); }
    U.sel = [id]; commit();
    return "Done locally (no AI used): " + did.join("; ") + ". Undo with Ctrl+Z.";
  }
  function assistant(R, body) {
    var chat = el("div", {"class": "chat", id: "chat"});
    if (!U.chat.length) chat.appendChild(el("div", {"class": "msg-a"}, el("b", {text: "Design assistant"}), el("div", {text: "Layout requests (“move the chart to the right”, “make the KPI row full width”) and style requests (“make the table more compact, keep the colours”) are done here instantly, without an AI model. Requests that need understanding — sketches, new components, redesigns — become a task for your Agent (Claude Code or Codex)."})));
    U.chat.forEach(function (m) { chat.appendChild(el("div", {"class": m.who === "u" ? "msg-u" : "msg-a"}, m.text, m.extra ? m.extra() : null)); });
    body.appendChild(chat);
    tasksSection(body);
    var ta = el("textarea", {"class": "ta", id: "chatbox", placeholder: U.sel[0] ? "Ask about “" + label(U.sel[0]) + "”…" : "Describe a change…", "aria-label": "Message to the design assistant"});
    var send = function () { var v = ta.value.trim(); if (!v) return; ta.value = ""; converse(v); };
    ta.addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
    R.appendChild(el("div", {"class": "composer"}, ta, el("div", {"class": "row"}, el("span", {"class": "muted small grow", text: U.sel.length ? "Context: " + U.sel.map(label).join(", ") : "Context: whole page"}),
      btn("Send", {cls: "primary", icon: "send", text: "Send", tip: "Enter", on: send}))));
  }
  function say(who, text, extra) { U.chat.push({who: who, text: text, extra: extra}); if (U.right === "assistant") renderRight(); }
  function converse(text) {
    say("u", text);
    var local = localCommand(text);
    if (local) return say("a", local);
    act("interpret", {text: text}, true).then(function (r) {
      var it = r.intent || {}, ops = it.ops || [];
      if (ops.length) {
        begin();
        ops.forEach(function (o) {
          var sc = U.sel[0] && node(U.sel[0]) && node(U.sel[0]).scope && REG && REG[o.param] && (REG[o.param].scopes || []).indexOf(node(U.sel[0]).scope.split(":")[0]) >= 0 && o.scope === "global" ? node(U.sel[0]).scope : o.scope || "global";
          D.ops = D.ops.filter(function (x) { return !((x.scope || "global") === sc && x.param === o.param); });
          D.ops.push({scope: sc, param: o.param, value: o.value});
        });
        commit();
        say("a", "Applied locally (no AI used): " + ops.map(function (o) { return o.param + " → " + o.value; }).join(", ") + (it.notes && it.notes.length ? ". " + it.notes.join("; ") : "") + ". Review to approve, or Ctrl+Z to undo.");
      } else {
        say("a", "This needs your Agent: it can't be done with layout or design parameters alone.", function () {
          return el("div", {"class": "row", style: "margin-top:6px"}, btn("Send to Agent", {cls: "outline", icon: "agent", text: "Create Agent task", on: function () { createTask("instruction", text); }}));
        });
      }
    }, function (e) { say("a", "Could not interpret: " + e.message); });
  }
  function createTask(kind, instruction, extra) {
    extra = extra || {};
    return act("task-create", Object.assign({kind: kind, page: U.page, selection: U.sel.slice(), instruction: instruction}, extra)).then(function (r) {
      toast("Task " + r.task.taskId + " is waiting for your Agent");
      say("a", "Task " + r.task.taskId + " created (Pending). No Agent is connected to this window: in Claude Code or Codex, say “process MapleStruct workspace task " + r.task.taskId + "”. This window updates when the Agent finishes.");
      return loadState();
    });
  }
  function tasksSection(body) {
    if (!S.tasks.length) return;
    var sect = el("div", {"class": "sect"}, el("h3", null, icon("agent"), "Agent tasks"));
    S.tasks.slice().reverse().slice(0, 8).forEach(function (t) {
      var cls = {pending: "warn", processing: "sel", completed: "ok", failed: "bad", blocked: "bad"}[t.status];
      var hint = {pending: "Waiting — ask your Agent: “process MapleStruct workspace task " + t.taskId + "”", processing: "The Agent claimed it (" + (t.claimedBy || "?") + ")",
                  completed: (t.result && t.result.summary) || "Result ready", failed: t.error || "Failed", blocked: t.error || "Blocked"}[t.status];
      sect.appendChild(el("div", {"class": "card", style: "margin:0 0 6px"}, el("div", {"class": "ch"}, el("span", {"class": "chip " + cls, text: t.status}), el("b", {text: t.taskId + " · " + t.kind})),
        el("div", {"class": "cb small"}, el("div", {text: t.instruction || "(no instruction)"}), el("div", {"class": "muted", text: hint})),
        t.status === "pending" ? el("div", {"class": "cf"}, btn("Copy request", {cls: "outline", icon: "copy", text: "Copy request for the Agent", on: function () {
          var s = "Process MapleStruct workspace task " + t.taskId + " in " + S.project.sessionDir + " (maplestruct design workspace tasks … show " + t.taskId + ").";
          navigator.clipboard.writeText(s).then(function () { toast("Copied"); }, function () { toast(s); }); }})) : null,
        t.status === "completed" && t.result ? el("div", {"class": "cf"}, btn("Open result", {cls: "primary", text: t.result.plan ? "Read plan" : "Open as proposal", on: function () { window.ADE_WS_SKETCH.openTaskResult(t); }})) : null));
    });
    body.appendChild(sect);
  }

  // ---------------------------------------------------------------- review / approve / reject / export
  function layoutChanges() {
    var out = [], a = (S.headLayout || {pages: {}}).pages, b = (D.layout || {pages: {}}).pages;
    Object.keys(Object.assign({}, a, b)).sort().forEach(function (p) {
      var x = a[p] || S.defaultLayout.pages[p], y = b[p];
      if (!y) { if (a[p]) out.push(["layout:" + p, "custom", "template"]); return; }
      Object.keys(y.items).sort().forEach(function (id) {
        var ix = (x.items || {})[id] || {}, iy = y.items[id];
        Object.keys(iy).forEach(function (k) { if (JSON.stringify(ix[k]) !== JSON.stringify(iy[k])) out.push([id, k, JSON.stringify(ix[k]) + " → " + JSON.stringify(iy[k])]); });
      });
      Object.keys(y.containers).forEach(function (c) { if (JSON.stringify((x.containers || {})[c]) !== JSON.stringify(y.containers[c])) out.push([c, "container", JSON.stringify(y.containers[c])]); });
      var dx = {}; (x.decorations || []).forEach(function (d) { dx[d.id] = d; });
      (y.decorations || []).forEach(function (d) { if (JSON.stringify(dx[d.id]) !== JSON.stringify(d)) out.push(["decoration " + d.id, dx[d.id] ? "changed" : "added", d.name || ""]); delete dx[d.id]; });
      Object.keys(dx).forEach(function (id) { out.push(["decoration " + id, "removed", ""]); });
    });
    D.ops.forEach(function (o) { out.push([o.scope || "global", o.param, String(o.value)]); });
    return out;
  }
  function difflist(rows) { return el("ul", {"class": "difflist"}, rows.slice(0, 120).map(function (r) { return el("li", null, el("code", {text: r[0]}), el("code", {text: r[1]}), el("code", {text: r[2]})); })); }
  function review() {
    if (!D.dirty) return S.pending ? approveDialog() : toast("Nothing to review");
    if (S.pending) return dialog("A change is already pending", el("p", {text: "Change " + S.pending.changeId + " (" + S.pending.kind + ") is waiting for your decision. Approve or reject it first (History), then review your edits."}), [{label: "Open History", cls: "primary", on: function () { U.left = "history"; renderLeft(); }}]);
    var rows = layoutChanges(), note = el("input", {"class": "", placeholder: "Note (optional)", "aria-label": "Note"});
    dialog("Review your changes", el("div", null, el("p", {text: rows.length + " change(s) on top of approved " + S.head + ". Saving creates a pending change; approving makes it the official design (new version, reversible)."}),
      difflist(rows), el("label", {"class": "field"}, note)),
      [{label: "Keep editing"}, {label: "Save as pending", on: function () { propose(note.value, false); }}, {label: "Save and approve", cls: "primary", on: function () { propose(note.value, true); }}]);
  }
  function propose(note, approve) {
    var body = {layout: D.layout, ops: D.ops, note: note};
    if (D.layout && JSON.stringify(D.layout) === JSON.stringify(S.headLayout) && !D.ops.length) return toast("No difference from the approved design");
    return act("propose-layout", body).then(function (r) {
      D.layout = null; D.ops = []; D.dirty = false; D.baseHead = null; U.hist = []; U.fut = [];
      if (!approve) { toast("Pending change " + r.result + " saved — approve it when ready"); return loadState(); }
      return act("accept", {confirm: true, note: note}).then(function (a) { toast("Approved as " + a.result + " (user-confirmed)"); U.view = "draft"; return loadState(); });
    });
  }
  function approveDialog() {
    if (!S.pending) return toast("Nothing pending");
    var p = S.pending, note = el("input", {placeholder: "Note (optional)", "aria-label": "Note"});
    dialog("Approve " + p.changeId + "?", el("div", null, el("p", {text: "This becomes the official design (a new approved version, marked as confirmed by you). You can roll back later."}),
      difflist(p.diff.map(function (d) { return [d.scope, d.param, (typeof d.from === "object" ? JSON.stringify(d.from) : String(d.from)) + " → " + (typeof d.to === "object" ? JSON.stringify(d.to) : String(d.to))]; })),
      el("label", {"class": "field"}, note)),
      [{label: "Cancel"}, {label: "Approve", cls: "primary", on: function () { act("accept", {confirm: true, note: note.value}).then(function (r) { toast("Approved as " + r.result); U.view = "draft"; return loadState(); }); }}]);
  }
  function rejectPending() {
    var reason = el("input", {placeholder: "Reason (optional)", "aria-label": "Reason"});
    dialog("Reject " + S.pending.changeId + "?", el("div", null, el("p", {text: "The approved design stays as it is."}), el("label", {"class": "field"}, reason)),
      [{label: "Cancel"}, {label: "Reject", cls: "primary", on: function () { act("reject", {reason: reason.value}).then(function () { toast("Rejected"); U.view = "draft"; return loadState(); }); }}]);
  }
  function discardDraft() {
    dialog("Discard unsaved edits?", el("p", {text: "Your workspace edits since " + (D.baseHead || S.head) + " will be removed. The approved design is not affected."}),
      [{label: "Cancel"}, {label: "Discard", cls: "primary", on: function () { begin(); D.layout = null; D.ops = []; D.dirty = false; D.baseHead = null; saveDraft(); push(); renderPanels(); }}]);
  }
  function exportDesign() {
    if (!S.head) return toast("Approve a design first", true);
    dialog("Export approved design " + S.head, el("div", null, el("p", {text: "Writes the official design system (tokens, layout.css, layout.js, DESIGN.md) from the approved version. Unsaved or pending edits are not exported."}),
      D.dirty ? el("div", {"class": "note warn", text: "You have unsaved edits; they are not part of this export."}) : null),
      [{label: "Cancel"}, {label: "Download layout JSON", on: function () { var a = el("a", {href: URL.createObjectURL(new Blob([JSON.stringify(S.headLayout || {}, null, 2)], {type: "application/json"})), download: "layout-" + S.head + ".json"}); a.click(); }},
       {label: "Export", cls: "primary", on: function () { act("export", {}).then(function (r) { toast("Exported " + r.exported + " to " + r.to); }); }}]);
  }

  // ---------------------------------------------------------------- compare directions
  function closeCompare() { var c = $(".compare"); if (c) c.remove(); renderTop(); }
  function toggleCompare() {
    if ($(".compare")) return closeCompare();
    var ids = U.compare.length ? U.compare : S.candidates.slice(0, 3).map(function (c) { return c.candidateId; });
    if (!ids.length) return toast("No candidate directions to compare");
    var wrap = el("div", {"class": "compare", role: "region", "aria-label": "Compare directions"});
    ids.forEach(function (cid) {
      var c = S.candidates.filter(function (x) { return x.candidateId === cid; })[0]; if (!c) return;
      var fr = el("iframe", {title: "Preview " + (c.name || cid), src: "/p/site/index.html?embed=workspace#/" + U.page, tabindex: "-1"});
      fr.addEventListener("load", function () {
        var msg = {adeWorkspace: 1, route: U.page, layout: effLayout(), layoutCss: LCSS.css(effLayout())};
        if (ENGINE && REG) msg.css = ENGINE.compile(REG, {template: cid, global: c.params, pages: {}, components: {}}).css;
        fr.contentWindow.postMessage(msg, location.origin);
      });
      wrap.appendChild(el("div", {"class": "cmp"}, el("div", {"class": "cmp-head"}, swatches(c.params || {}), el("b", {text: c.name || cid}),
        btn("Use", {cls: "outline", text: "Use this direction", on: function () { closeCompare(); chooseDirection(c); }})), el("div", {"class": "cmp-frame"}, fr)));
    });
    wrap.appendChild(el("div", {"class": "cmp"}, btn("Close comparison", {cls: "outline", icon: "x", text: "Close", on: closeCompare})));
    $("#stage").appendChild(wrap); renderTop();
  }

  // ---------------------------------------------------------------- evaluation (real browser, all devices)
  function evaluate() {
    var results = {}, pending = DEVICES.slice(), host = el("div", {style: "position:fixed;left:-20000px;top:0;width:1px;height:1px;overflow:hidden", "aria-hidden": "true"});
    document.body.appendChild(host);
    var dlg = dialog("Evaluating on desktop, tablet and mobile…", el("div", {id: "evalbody"}, el("div", {"class": "spinner"})), [{label: "Close"}], {wide: true});
    var contrast = [];
    if (ENGINE && REG) { try { contrast = ENGINE.compile(REG, viewConfig()).failures; } catch (e) { contrast = [{fg: "compile", bg: e.message, ratio: 0, min: 0}]; } }
    DEVICES.forEach(function (d) {
      var fr = el("iframe", {src: "/p/site/index.html?embed=workspace#/" + U.page, style: "width:" + DEVICE_W[d] + "px;height:" + DEVICE_H[d] + "px;border:0"});
      var sent = false;
      function onMsg(e) {
        if (e.source !== fr.contentWindow || !e.data || !e.data.adeRendered) return;
        if (!sent) return;
        window.removeEventListener("message", onMsg);
        setTimeout(function () { results[d] = check(fr.contentDocument, d); pending.splice(pending.indexOf(d), 1); if (!pending.length) done(); }, 120);
      }
      window.addEventListener("message", onMsg);
      fr.addEventListener("load", function () { sent = true; var lay = viewLayout(), msg = {adeWorkspace: 1, route: U.page, layout: lay, layoutCss: LCSS.css(lay)};
        if (ENGINE && REG) msg.css = ENGINE.compile(REG, viewConfig()).css; fr.contentWindow.postMessage(msg, location.origin); });
      host.appendChild(fr);
    });
    function check(doc, d) {
      var out = [], de = doc.documentElement, m = mapped();
      if (de.scrollWidth > de.clientWidth + 1) out.push(["bad", "Horizontal overflow: the page is " + de.scrollWidth + " px wide in a " + de.clientWidth + " px viewport."]);
      var rs = {};
      $$("[data-ade-id]", doc).forEach(function (n) { var r = n.getBoundingClientRect(); if (r.width && r.height && doc.defaultView.getComputedStyle(n).display !== "none") rs[n.getAttribute("data-ade-id")] = r; });
      var ids = Object.keys(rs);
      for (var i = 0; i < ids.length; i++) for (var j = i + 1; j < ids.length; j++) {
        var a = rs[ids[i]], b = rs[ids[j]], ea = doc.querySelector('[data-ade-id="' + ids[i] + '"]'), eb = doc.querySelector('[data-ade-id="' + ids[j] + '"]');
        if (ea.contains(eb) || eb.contains(ea)) continue;
        var ox = Math.min(a.right, b.right) - Math.max(a.left, b.left), oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ox > 2 && oy > 2) out.push(["bad", label(ids[i]) + " overlaps " + label(ids[j]) + "."]);
      }
      ids.forEach(function (id) { if (m && m.nodes[id] && rs[id].width < 140 && m.nodes[id].kind !== "kpi") out.push(["warn", label(id) + " is only " + Math.round(rs[id].width) + " px wide."]); });
      var controls = $$("a, button, input, select, textarea", doc).map(function (c) { return c.getBoundingClientRect(); }).filter(function (r) { return r.width && r.height; });
      $$("[data-ade-deco]", doc).forEach(function (s) {
        var r = s.getBoundingClientRect(), front = s.classList.contains("ade-deco-front");
        var covered = controls.filter(function (c) { return Math.min(r.right, c.right) - Math.max(r.left, c.left) > 2 && Math.min(r.bottom, c.bottom) - Math.max(r.top, c.top) > 2; }).length;
        if (covered && front) out.push(["warn", "Decoration " + s.getAttribute("data-ade-deco") + " is above content and covers " + covered + " control(s) (clicks still pass through)."]);
      });
      var pl = pageLayout();
      if (pl) Object.keys(pl.items).forEach(function (id) { var it = pl.items[id]; if (DEVICES.every(function (x) { return it.hidden[x]; })) out.push(["warn", label(id) + " is hidden on every device."]); });
      if (!out.length) out.push(["ok", "No layout problems found."]);
      return out;
    }
    function done() {
      host.remove();
      var b = $("#evalbody", dlg.el); if (!b) return;
      clear(b);
      $("header h2", dlg.el).textContent = "Evaluation — " + (mapped() ? mapped().label : U.page);
      b.appendChild(el("p", {text: "Real browser rendering of the current " + (U.view === "draft" ? "working draft" : U.view) + " at 1280, 820 and 390 px. Objective checks only — the aesthetic judgement is yours."}));
      DEVICES.forEach(function (d) {
        b.appendChild(el("h3", {style: "margin:12px 0 6px;font-size:12px", text: d[0].toUpperCase() + d.slice(1) + " · " + DEVICE_W[d] + " px"}));
        results[d].forEach(function (r) { b.appendChild(el("div", {"class": "note " + r[0], style: "margin-bottom:4px"}, r[1])); });
      });
      b.appendChild(el("h3", {style: "margin:12px 0 6px;font-size:12px", text: "Colour contrast (WCAG)"}));
      b.appendChild(el("div", {"class": "note " + (contrast.length ? "bad" : "ok")}, contrast.length ? contrast.map(function (c) { return c.fg + " on " + c.bg + ": " + (c.ratio || 0).toFixed(2) + " (needs " + c.min + ")"; }).join("; ") : "All token pairs meet their minimum contrast."));
    }
  }

  // ---------------------------------------------------------------- status bar, banners, shortcuts
  function status(msg) {
    var s = $("#statusbar"); if (!s || !S) return;
    clear(s);
    var nt = S.tasks.filter(function (t) { return t.status === "pending" || t.status === "processing"; }).length;
    add(s, [el("span", null, el("i", {"class": "dot " + (CONNECTED ? "ok" : "bad")}), CONNECTED ? "Live · synced with session" : "Disconnected — retrying"),
      el("span", null, "Approved ", el("b", {text: S.head || "none"})),
      S.pending ? el("span", null, "Pending ", el("b", {text: S.pending.changeId})) : null,
      el("span", null, D.dirty ? el("b", {text: "Unsaved edits" + (D.savedAt ? " · kept locally " + D.savedAt.slice(11) : "")}) : "No unsaved edits"),
      nt ? el("span", null, el("i", {"class": "dot warn"}), nt + " Agent task(s) waiting") : null,
      el("span", {"class": "sp"}), msg ? el("span", {text: msg}) : null,
      el("span", {text: (U.sel.length + U.deco.length ? (U.sel.length + U.deco.length) + " selected · " : "") + U.device + " · " + Math.round(U.zoom * 100) + "%"})]);
  }
  var bannerEl = null;
  function banner(html, actions) {
    if (bannerEl) bannerEl.remove();
    bannerEl = el("div", {"class": "banner", role: "alert"}, icon("info"), el("div", {"class": "msg"}, html), (actions || []).map(function (a) { return btn(a.label, {cls: a.cls || "outline", text: a.label, tip: false, on: function () { bannerEl.remove(); bannerEl = null; if (a.on) a.on(); }}); }));
    $("#stage").appendChild(bannerEl);
  }
  function conflictBanner(msg) {
    banner([el("b", {text: "The design changed outside this window. "}), msg || "Your unsaved edits are kept as a draft; nothing was overwritten."],
      [{label: "Keep my edits on the new version", on: function () { D.baseHead = S.head; saveDraft(); toast("Your draft now builds on " + S.head); }},
       {label: "Discard my edits", on: function () { D.layout = null; D.ops = []; D.dirty = false; saveDraft(); push(); renderPanels(); }}, {label: "Later", cls: ""}]);
  }
  function shortcuts() {
    var rows = [["Select / move", "V"], ["Pan", "H or hold Space"], ["Pencil · Rectangle · Ellipse", "P · R · O"], ["Line · Arrow · Text note · Eraser", "L · A · T · E"],
                ["Desktop · Tablet · Mobile", "1 · 2 · 3"], ["Undo · Redo", "Ctrl+Z · Ctrl+Shift+Z"], ["Zoom in · out · fit · 100%", "Ctrl+= · Ctrl+− · Ctrl+0 · Ctrl+1"],
                ["Reorder selected component", "← / →"], ["Narrower / wider (this device)", "Shift+← / Shift+→"], ["Select parent / first child", "Shift+Enter / Enter"],
                ["Nudge decoration", "Arrows (Shift = 10 px)"], ["Layer backward / forward", "[ / ]"], ["Behind / above content", "Shift+[ / Shift+]"],
                ["Duplicate · Delete decoration", "Ctrl+D · Del"], ["Lock · Hide on this device", "Ctrl+L · Ctrl+Shift+H"], ["Review & approve", "Ctrl+Enter"],
                ["Toggle panels", "Ctrl+B · Ctrl+I"], ["Save draft now", "Ctrl+S"], ["Clear selection / leave tool", "Esc"]];
    dialog("Keyboard shortcuts", el("div", {"class": "kbdlist"}, rows.map(function (r) { return [el("span", {text: r[0]}), el("span", null, r[1].split(" ").map(function (p) { return /^[·/]|^or$|^=$|^hold$/.test(p) ? " " + p + " " : el("kbd", {text: p}); }))]; })), [{label: "Close", cls: "primary"}]);
  }

  // ---------------------------------------------------------------- load / poll
  function renderPanels() { renderLeft(); renderRight(); renderTop(); status(); }
  function loadState() {
    return api("GET", "/api/state").then(function (st) {
      var headChanged = S && S.head !== st.head;
      S = st; ETAG = st.etag; CSRF = st.csrf;
      if (D.dirty && D.baseHead && D.baseHead !== S.head && headChanged) conflictBanner("Approved design is now " + S.head + " (your edits were based on " + D.baseHead + ").");
      if (U.view === "pending" && !S.pending) U.view = "draft";
      renderPanels(); push();
    });
  }
  function poll() {
    api("GET", "/api/etag").then(function (r) {
      if (r.etag !== ETAG || r.tasks !== MARK.tasks || r.proposals !== MARK.proposals) {
        var tasksChanged = MARK.tasks && r.tasks !== MARK.tasks;
        MARK.tasks = r.tasks; MARK.proposals = r.proposals;
        return loadState().then(function () { if (tasksChanged) { var done = S.tasks.filter(function (t) { return t.status === "completed"; }).slice(-1)[0]; if (done) toast("Agent task " + done.taskId + ": " + done.status); } });
      }
      status();
    }, function () { status(); }).then(function () { setTimeout(poll, 1500); }, function () { setTimeout(poll, 3000); });
  }
  function loadEngine() {
    return new Promise(function (res) {
      var a = el("script", {src: "/p/studio/state.js"}), b = el("script", {src: "/p/studio/engine.js"}), n = 0;
      var ok = function () { if (++n === 2) { ENGINE = window.ADE_ENGINE || null; REG = window.ADE_STUDIO && window.ADE_STUDIO.registry || null; res(); } };
      [a, b].forEach(function (s) { s.addEventListener("load", ok); s.addEventListener("error", ok); document.head.appendChild(s); });
    });
  }
  function boot() {
    var th = null; try { th = localStorage.getItem("ade-ws-theme"); } catch (e) { /* ignore */ }
    document.documentElement.setAttribute("data-theme", th || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
    Promise.all([api("GET", "/api/state"), loadEngine()]).then(function (r) {
      S = r[0]; ETAG = S.etag; CSRF = S.csrf;
      if (!S.manifest.pages[U.page] && mappedRoutes().indexOf(U.page) < 0) U.page = "dashboard";
      if (S.draft && (S.draft.layout || (S.draft.ops || []).length)) {
        D.layout = S.draft.layout; D.ops = S.draft.ops || []; D.dirty = true; D.baseHead = S.draft.baseHead; D.savedAt = S.draft.savedAt;
        if (D.baseHead !== S.head) conflictBanner("Restored your unsaved edits from " + (D.savedAt || "an earlier session") + "; they were based on " + D.baseHead + ", the approved design is now " + S.head + ".");
        else setTimeout(function () { banner([el("b", {text: "Restored your unsaved edits "}), "from " + (D.savedAt || "").replace("T", " ") + "."], [{label: "OK", cls: "primary"}, {label: "Discard them", on: discardDraft}]); }, 300);
      }
      $("#loading") && $("#loading").remove();
      buildStage(); renderPanels(); fit();
      var st = $("#stage");
      st.addEventListener("pointerdown", stageDown); st.addEventListener("pointermove", stageMove); st.addEventListener("pointerup", stageUp);
      st.addEventListener("pointercancel", stageUp);
      st.addEventListener("pointerleave", function () { if (!DRAG && HOVER) { HOVER = null; drawOverlay(); } });
      st.addEventListener("pointerup", function () { st.classList.remove("panning"); });
      st.addEventListener("wheel", function (e) {
        e.preventDefault();
        if (e.ctrlKey || e.metaKey) { var r = st.getBoundingClientRect(); zoomTo(U.zoom * Math.pow(1.0015, -e.deltaY), e.clientX - r.left, e.clientY - r.top); }
        else { U.panX -= e.shiftKey ? e.deltaY : e.deltaX; U.panY -= e.shiftKey ? 0 : e.deltaY; applyView(); }
      }, {passive: false});
      window.addEventListener("resize", function () { drawOverlay(); });
      $("#ws").setAttribute("aria-busy", "false");
      poll();
    }, function (e) {
      $("#loading").textContent = "Could not open the workspace: " + e.message + ". Run `maplestruct design workspace open <session>` again.";
    });
  }
  // API for sketch.js and for tests (window.ADE_WS)
  window.ADE_WS = {el: el, icon: icon, btn: btn, add: add, clear: clear, toast: toast, dialog: dialog, menu: menu, act: act, api: api, clone: clone,
    state: function () { return S; }, ui: U, draft: D, rects: function () { return RECTS; }, frame: F, mapped: mapped, label: label, toFrame: toFrame,
    ensurePage: ensurePage, addDecoration: addDecoration, begin: begin, commit: commit, push: push, renderPanels: renderPanels, renderRight: renderRight,
    loadState: loadState, setTool: setTool, createTask: createTask, pageLayout: pageLayout, effLayout: effLayout, drawOverlay: drawOverlay, decoSvg: decoSvg,
    closeProposal: closeProposal, say: say, measure: measure, setDevice: setDevice, goPage: goPage, undo: undo, redo: redo, moveItem: moveItem, review: review};
  function closeProposal() { U.proposal = null; U.right = "design"; push(); renderRight(); }
  function proposalPreviewLayout() {
    var p = U.proposal, c = p && p.candidates[U.propPick]; if (!c) return null;
    var lay = clone(effLayout()) || {schema: "ade.layout/0.1", pages: {}};
    var page = p.page || U.page;
    if (c.layout) { lay.pages[page] = c.layout; return lay; }
    if (c.decoration) {
      if (!lay.pages[page]) lay.pages[page] = clone(S.defaultLayout.pages[page]);
      lay.pages[page].decorations = (lay.pages[page].decorations || []).concat([c.decoration]);
      return lay;
    }
    return null;
  }
  // decoration preview as inline SVG in the GUI (colours resolved from the live site's design tokens)
  function tokenColour(c) {
    if (!c || c === "none") return "none";
    if (c[0] === "#") return c;
    var n = c.slice(6), doc = F.doc, v = "";
    if (doc) v = doc.defaultView.getComputedStyle(doc.documentElement).getPropertyValue(n.indexOf("chart-") === 0 ? "--ade-" + n : "--ade-color-" + n).trim();
    return v || {accent: "#3b5bdb", "accent-subtle": "#e7ecfd", "border-strong": "#b3bbca"}[n] || "#888";
  }
  function decoSvg(d) {
    var NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", d.viewBox.join(" ")); s.setAttribute("aria-hidden", "true");
    s.style.width = "100%"; s.style.height = "100%"; s.style.overflow = "visible";
    d.paths.forEach(function (p) {
      var e = document.createElementNS(NS, "path"); e.setAttribute("d", p.d);
      e.setAttribute("fill", tokenColour(p.fill)); e.setAttribute("stroke", tokenColour(p.stroke)); e.setAttribute("stroke-width", p.strokeWidth || 1);
      e.setAttribute("stroke-linecap", p.cap || "round"); e.setAttribute("stroke-linejoin", "round"); e.setAttribute("opacity", p.opacity === undefined ? 1 : p.opacity);
      if (p.transform) e.setAttribute("transform", p.transform);
      s.appendChild(e);
    });
    return s;
  }
  document.addEventListener("DOMContentLoaded", boot);
})();
