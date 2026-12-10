/* MapleStruct Workspace — sketch layer (Phase 08.1c). Raw strokes are kept as vector data (points with pen pressure),
   drawn with Pointer Events (mouse, pen, touch). Interpretation: local deterministic conversions on the server
   (decoration candidates, wireframe → layout candidates) or an Agent task. Every result is a proposal first. */
(function () {
  "use strict";
  var W = null, NS = "http://www.w3.org/2000/svg";
  var DRAW = {pen: 1, rect: 1, ellipse: 1, line: 1, arrow: 1, text: 1, eraser: 1};
  var COLORS = [["Ink", "#1f2430"], ["Blue", "#3a6df0"], ["Red", "#d6455d"], ["Green", "#1f9d6b"]];
  var K = {strokes: [], sel: [], color: "#1f2430", width: 3, fill: false, note: "", svg: null, cur: null, hist: [], fut: [], bar: null, n: 0, page: null};
  function key() { return "ade-ws-sketch-" + (W.state() ? W.state().project.sessionDir : "") + "-" + W.ui.page; }
  function load() { try { var s = JSON.parse(localStorage.getItem(key()) || "null"); K.strokes = s ? s.strokes : []; K.note = s ? s.note : ""; } catch (e) { K.strokes = []; } K.page = W.ui.page; K.sel = []; }
  function save() { try { localStorage.setItem(key(), JSON.stringify({strokes: K.strokes, note: K.note})); } catch (e) { /* quota */ } }
  function snap() { K.hist.push(JSON.stringify(K.strokes)); if (K.hist.length > 100) K.hist.shift(); K.fut = []; }
  function sv(tag, a) { var e = document.createElementNS(NS, tag); Object.keys(a || {}).forEach(function (k) { e.setAttribute(k, a[k]); }); return e; }

  function mount(F) {
    W = window.ADE_WS;
    load();
    K.svg = sv("svg", {"class": "sketch", "aria-label": "Sketch layer"});
    F.frame.appendChild(K.svg);
    K.svg.addEventListener("pointerdown", down);
    K.svg.addEventListener("pointermove", move);
    K.svg.addEventListener("pointerup", up);
    K.svg.addEventListener("pointercancel", up);
    tool(W.ui.tool);
  }
  function tool(t) {
    if (!K.svg) return;
    if (K.page !== W.ui.page) load();
    K.svg.classList.toggle("active", !!DRAW[t]);
    K.svg.classList.toggle("erase", t === "eraser");
    if (DRAW[t]) K.sel = [];
    redraw(); bar();
  }
  function ptsD(pts) { return pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(""); }
  function shape(s, cls) {
    var g = sv("g", {"data-stroke": s.id, "class": cls || ""}), st = s.stroke || "#1f2430", w = s.width || 3, p = s.points;
    if (s.tool === "pen") {
      // pressure-aware: wider where the pen pressed harder (pressure kept in the data; mouse = 0.5)
      var avg = p.reduce(function (a, q) { return a + (q[2] === undefined ? 0.5 : q[2]); }, 0) / p.length;
      g.appendChild(sv("path", {d: ptsD(p), fill: "none", stroke: st, "stroke-width": (w * (0.6 + avg * 0.8)).toFixed(2), "stroke-linecap": "round", "stroke-linejoin": "round"}));
    } else if (s.tool === "rect" || s.tool === "ellipse") {
      var x = Math.min(p[0][0], p[p.length - 1][0]), y = Math.min(p[0][1], p[p.length - 1][1]), ww = Math.abs(p[p.length - 1][0] - p[0][0]), hh = Math.abs(p[p.length - 1][1] - p[0][1]);
      var a = {fill: s.fill && s.fill !== "none" ? s.fill : "none", "fill-opacity": "0.18", stroke: st, "stroke-width": w};
      g.appendChild(s.tool === "rect" ? sv("rect", Object.assign({x: x, y: y, width: ww, height: hh, rx: 2}, a)) : sv("ellipse", Object.assign({cx: x + ww / 2, cy: y + hh / 2, rx: ww / 2, ry: hh / 2}, a)));
    } else if (s.tool === "line" || s.tool === "arrow") {
      var a0 = p[0], a1 = p[p.length - 1], d = "M" + a0[0] + " " + a0[1] + "L" + a1[0] + " " + a1[1];
      if (s.tool === "arrow") { var ang = Math.atan2(a1[1] - a0[1], a1[0] - a0[0]); [-0.45, 0.45].forEach(function (o) { d += "M" + a1[0] + " " + a1[1] + "L" + (a1[0] - 14 * Math.cos(ang + o)).toFixed(1) + " " + (a1[1] - 14 * Math.sin(ang + o)).toFixed(1); }); }
      g.appendChild(sv("path", {d: d, fill: "none", stroke: st, "stroke-width": w, "stroke-linecap": "round"}));
    } else if (s.tool === "text") {
      var t = sv("text", {x: p[0][0], y: p[0][1], fill: st}); t.textContent = s.text; g.appendChild(t);
    }
    return g;
  }
  function bbox(s) {
    if (s.tool === "text") return {x: s.points[0][0], y: s.points[0][1] - 14, w: Math.max(20, s.text.length * 8), h: 18};
    var xs = s.points.map(function (q) { return q[0]; }), ys = s.points.map(function (q) { return q[1]; });
    var x = Math.min.apply(null, xs), y = Math.min.apply(null, ys);
    return {x: x, y: y, w: Math.max.apply(null, xs) - x, h: Math.max.apply(null, ys) - y};
  }
  function redraw() {
    if (!K.svg) return;
    while (K.svg.firstChild) K.svg.removeChild(K.svg.firstChild);
    var hide = W.ui.proposal && W.ui.propAfter && W.ui.proposal.kind !== "plan";
    K.svg.style.opacity = hide ? "0" : "1"; // After = the result only; Before = the page with your sketch
    K.strokes.forEach(function (s) { K.svg.appendChild(shape(s)); });
    if (K.cur) K.svg.appendChild(shape(K.cur));
  }
  function overlay(ov) {
    K.sel.forEach(function (id) {
      var s = K.strokes.filter(function (x) { return x.id === id; })[0]; if (!s) return;
      var b = bbox(s);
      ov.appendChild(W.el("div", {"class": "box sel", style: "left:" + (b.x - 4) + "px;top:" + (b.y - 4) + "px;width:" + (b.w + 8) + "px;height:" + (b.h + 8) + "px"}, W.el("span", {"class": "tag", text: "Sketch · " + s.tool})));
    });
  }
  function near(p, tol) {
    for (var i = K.strokes.length - 1; i >= 0; i--) {
      var s = K.strokes[i], b = bbox(s);
      if (s.tool === "pen" || s.tool === "line" || s.tool === "arrow") {
        var pts = s.tool === "pen" ? s.points : [s.points[0], s.points[s.points.length - 1]];
        for (var j = 0; j < pts.length - 1; j++) if (segDist(p, pts[j], pts[j + 1]) < tol) return s;
        if (pts.length === 1 && Math.hypot(p.x - pts[0][0], p.y - pts[0][1]) < tol) return s;
      } else if (p.x >= b.x - tol && p.x <= b.x + b.w + tol && p.y >= b.y - tol && p.y <= b.y + b.h + tol) {
        var edge = s.tool === "text" || s.fill && s.fill !== "none" || Math.min(Math.abs(p.x - b.x), Math.abs(p.x - b.x - b.w), Math.abs(p.y - b.y), Math.abs(p.y - b.y - b.h)) < tol;
        if (edge) return s;
      }
    }
    return null;
  }
  function segDist(p, a, b) {
    var dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((p.x - a[0]) * dx + (p.y - a[1]) * dy) / l)) : 0;
    return Math.hypot(p.x - a[0] - t * dx, p.y - a[1] - t * dy);
  }
  function pt(e) { var p = W.toFrame(e); return [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10, e.pointerType === "pen" ? Math.round(e.pressure * 100) / 100 : 0.5]; }
  function down(e) {
    var t = W.ui.tool; if (!DRAW[t] || e.button > 0) return;
    e.preventDefault(); e.stopPropagation();
    K.svg.setPointerCapture(e.pointerId);
    var p = pt(e);
    if (t === "eraser") { snap(); erase({x: p[0], y: p[1]}); K.erasing = true; return; }
    if (t === "text") return textInput(e, p);
    K.cur = {id: "k" + Date.now().toString(36) + (K.n++), tool: t, points: [p], stroke: K.color, width: K.width, fill: K.fill && (t === "rect" || t === "ellipse") ? K.color : "none"};
    redraw();
  }
  function move(e) {
    if (K.erasing) { var q = pt(e); erase({x: q[0], y: q[1]}); return; }
    if (!K.cur) return;
    var evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
    if (K.cur.tool === "pen") evs.forEach(function (ev) { var p = pt(ev), l = K.cur.points[K.cur.points.length - 1]; if (Math.hypot(p[0] - l[0], p[1] - l[1]) > 1.2) K.cur.points.push(p); });
    else { var p2 = pt(e); if (e.shiftKey && K.cur.tool !== "pen") p2 = constrain(K.cur.points[0], p2, K.cur.tool); K.cur.points = [K.cur.points[0], p2]; }
    redraw();
  }
  function constrain(a, b, t) {
    if (t === "rect" || t === "ellipse") { var d = Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1])); return [a[0] + Math.sign(b[0] - a[0]) * d, a[1] + Math.sign(b[1] - a[1]) * d, b[2]]; }
    var ang = Math.round(Math.atan2(b[1] - a[1], b[0] - a[0]) / (Math.PI / 4)) * Math.PI / 4, r = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return [a[0] + r * Math.cos(ang), a[1] + r * Math.sin(ang), b[2]];
  }
  function up(e) {
    if (K.erasing) { K.erasing = false; save(); bar(); return; }
    if (!K.cur) return;
    try { K.svg.releasePointerCapture(e.pointerId); } catch (err) { /* not captured */ }
    var s = K.cur; K.cur = null;
    var b = bbox(s);
    if (s.tool === "pen" ? s.points.length > 1 : b.w + b.h > 6) { snap(); K.strokes.push(s); save(); }
    redraw(); bar();
  }
  function erase(p) { var s = near(p, 8 / W.ui.zoom); if (s) { K.strokes = K.strokes.filter(function (x) { return x !== s; }); redraw(); } }
  function textInput(e, p) {
    var st = document.getElementById("stage"), r = st.getBoundingClientRect();
    var inp = W.el("input", {"class": "field", style: "position:absolute;z-index:9;left:" + (e.clientX - r.left) + "px;top:" + (e.clientY - r.top - 14) + "px;width:220px;height:28px",
                             placeholder: "Text note, e.g. “chart”, “list”, “波浪装饰”", "aria-label": "Text note"});
    st.appendChild(inp); setTimeout(function () { inp.focus(); });
    var done = false;
    function fin(keep) {
      if (done) return; done = true;
      var v = inp.value.trim().slice(0, 200); inp.remove();
      if (keep && v) { snap(); K.strokes.push({id: "k" + Date.now().toString(36) + (K.n++), tool: "text", points: [[p[0], p[1] + 14]], text: v, stroke: K.color, width: 2, fill: "none"}); save(); redraw(); bar(); }
    }
    inp.addEventListener("keydown", function (ev) { ev.stopPropagation(); if (ev.key === "Enter") fin(true); if (ev.key === "Escape") fin(false); });
    inp.addEventListener("blur", function () { fin(true); });
  }
  // select tool on the canvas: pick / move / scale sketch strokes (they sit above the page)
  function pick(p, e) {
    var s = near(p, 6 / W.ui.zoom);
    if (!s) { if (K.sel.length) { K.sel = []; } return false; }
    if (e.shiftKey) { var i = K.sel.indexOf(s.id); if (i >= 0) K.sel.splice(i, 1); else K.sel.push(s.id); } else if (K.sel.indexOf(s.id) < 0) K.sel = [s.id];
    W.ui.sel = []; W.ui.deco = []; W.drawOverlay(); W.renderPanels();
    var start = p, moved = false, orig = JSON.stringify(K.strokes), resize = e.altKey;
    var b0 = bbox(s);
    function mv(ev) {
      var q = W.toFrame(ev), dx = q.x - start.x, dy = q.y - start.y;
      if (!moved && Math.hypot(dx, dy) < 2) return;
      moved = true;
      var base = JSON.parse(orig);
      K.strokes = base.map(function (st) {
        if (K.sel.indexOf(st.id) < 0) return st;
        if (resize) { var k = Math.max(0.1, (b0.w + dx) / Math.max(1, b0.w)), kh = Math.max(0.1, (b0.h + dy) / Math.max(1, b0.h));
          st.points = st.points.map(function (pp) { return [b0.x + (pp[0] - b0.x) * k, b0.y + (pp[1] - b0.y) * kh].concat(pp.length > 2 ? [pp[2]] : []); }); }
        else st.points = st.points.map(function (pp) { return [pp[0] + dx, pp[1] + dy].concat(pp.length > 2 ? [pp[2]] : []); });
        return st;
      });
      redraw(); W.drawOverlay();
    }
    function upx() { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", upx); if (moved) { K.hist.push(orig); K.fut = []; save(); } }
    window.addEventListener("pointermove", mv); window.addEventListener("pointerup", upx);
    return true;
  }
  function key(e) {
    if (K.sel.length && (e.key === "Delete" || e.key === "Backspace")) { e.preventDefault(); snap(); K.strokes = K.strokes.filter(function (s) { return K.sel.indexOf(s.id) < 0; }); K.sel = []; save(); redraw(); W.drawOverlay(); bar(); return true; }
    if (K.sel.length && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") return undo();
    return false;
  }
  function undo() { if (!K.hist.length) return false; K.fut.push(JSON.stringify(K.strokes)); K.strokes = JSON.parse(K.hist.pop()); K.sel = []; save(); redraw(); bar(); W.drawOverlay(); return true; }

  // ---------------------------------------------------------------- floating sketch bar + interpretation
  function bar() {
    if (K.bar) { K.bar.remove(); K.bar = null; }
    var drawing = !!DRAW[W.ui.tool];
    if ((!drawing && !K.strokes.length) || W.ui.proposal) return;
    var el = W.el, btn = W.btn;
    var note = el("input", {"class": "", style: "border:1px solid var(--line);border-radius:6px;height:28px;padding:0 8px;width:220px;background:var(--panel)", value: K.note,
                            placeholder: "Describe it (optional)…", "aria-label": "Sketch description"});
    note.addEventListener("input", function () { K.note = note.value; save(); });
    note.addEventListener("keydown", function (e) { e.stopPropagation(); });
    var interpret = btn("Interpret sketch", {cls: "primary", icon: "sparkle", text: "Interpret…", disabled: !K.strokes.length, tip: "Turn the sketch into a proposal", on: function () {
      W.menu(interpret, [
        {label: "Keep as vector (as drawn)", icon: "pen", on: function () { convert("decoration", 0); }},
        {label: "Convert to decoration", icon: "deco", on: function () { convert("decoration", 1); }},
        {label: "Convert to layout (wireframe)", icon: "grid", on: function () { convert("layout", 0); }},
        "-",
        {label: "Refine with AI (Agent task)", icon: "agent", on: function () { agentTask("sketch-decoration"); }},
        {label: "Convert to component (Agent task)", icon: "components", on: function () { agentTask("sketch-component"); }},
        {label: "Interpret as layout with AI (Agent task)", icon: "agent", on: function () { agentTask("sketch-layout"); }},
        "-",
        {label: "Clear sketch", icon: "trash", on: function () { snap(); K.strokes = []; K.sel = []; save(); redraw(); bar(); }}
      ]);
    }});
    K.bar = el("div", {"class": "canvas-hint", role: "toolbar", "aria-label": "Sketch"},
      el("span", {"class": "lbl2 small", text: K.strokes.length + " stroke" + (K.strokes.length === 1 ? "" : "s")}),
      el("div", {"class": "colors", role: "group", "aria-label": "Colour"}, COLORS.map(function (c) {
        return el("button", {type: "button", "aria-label": c[0], "aria-pressed": String(K.color === c[1]), style: "background:" + c[1], onclick: function () { K.color = c[1]; bar(); }});
      })),
      el("div", {"class": "seg", role: "group", "aria-label": "Stroke width"}, [[2, "Thin"], [3, "Regular"], [6, "Bold"]].map(function (w) {
        return btn(w[1] + " stroke", {text: w[1][0], pressed: K.width === w[0], tip: w[1] + " stroke", on: function () { K.width = w[0]; bar(); }});
      })),
      btn("Fill shapes", {icon: "rect", pressed: K.fill, tip: "Fill rectangles and ellipses", on: function () { K.fill = !K.fill; bar(); }}),
      el("div", {"class": "sep"}), note, interpret,
      btn("Done drawing", {icon: "cursor", tip: "Back to select (V)", on: function () { W.setTool("select"); }}));
    document.getElementById("stage").appendChild(K.bar);
  }
  function sketchDoc() {
    return {schema: "ade.sketch/0.1", page: W.ui.page, strokes: K.strokes.map(function (s) {
      var o = {tool: s.tool, points: s.points.map(function (q) { return q.slice(0, 3); }), stroke: s.stroke, width: s.width};
      if (s.fill && s.fill !== "none") o.fill = s.fill; if (s.text) o.text = s.text; return o;
    }), note: K.note || "", viewport: {device: W.ui.device}};
  }
  function anchorFor() {
    var U = W.ui, m = W.mapped(), R = W.rects();
    if (U.sel[0] && m.nodes[U.sel[0]]) return U.sel[0];
    var xs = [], ys = [];
    K.strokes.forEach(function (s) { var b = bbox(s); xs.push(b.x, b.x + b.w); ys.push(b.y, b.y + b.h); });
    var cx = (Math.min.apply(null, xs) + Math.max.apply(null, xs)) / 2, cy = (Math.min.apply(null, ys) + Math.max.apply(null, ys)) / 2;
    var best = m.root, area = Infinity;
    Object.keys(R).forEach(function (id) { var r = R[id]; if (m.nodes[id] && r.visible && cx >= r.x && cx <= r.x + r.w && cy >= r.y && cy <= r.y + r.h && r.w * r.h < area && m.nodes[id].kind !== "kpi") { best = id; area = r.w * r.h; } });
    return best;
  }
  function convert(mode, pickIndex) {
    if (!W.mapped()) return W.toast("This page is preview-only; sketches can be interpreted on mapped pages.", true);
    if (!K.strokes.length) return;
    if (mode === "layout" && !K.strokes.some(function (s) { return s.tool === "rect"; })) return W.toast("Draw boxes with the Rectangle tool (R) for a page layout; text notes inside boxes name them.", true);
    var anchor = anchorFor(), r = W.rects()[anchor];
    W.act("sketch-save", {sketch: sketchDoc()}).then(function (s) {
      var body = {sketchId: s.sketchId, mode: mode};
      if (mode === "decoration") { body.anchor = anchor; body.anchorRect = [r.x, r.y, r.w, r.h]; }
      else body.currentLayout = W.pageLayout() || null;
      return W.act("sketch-convert", body);
    }).then(function (res) { open(res.proposal, pickIndex); }, function () {});
  }
  function agentTask(kind) {
    if (!K.strokes.length) return;
    W.act("sketch-save", {sketch: sketchDoc()}).then(function (s) {
      return png().then(function (shot) {
        return W.createTask(kind, K.note || {"sketch-decoration": "Turn this sketch into a decoration that fits the current design.", "sketch-component": "Propose a component for this sketch.",
                                             "sketch-layout": "Interpret this wireframe as a page layout."}[kind], {sketchId: s.sketchId, screenshot: shot});
      });
    }).then(function () { W.ui.right = "assistant"; W.renderRight(); }, function () {});
  }
  function png() { // the sketch itself as a local PNG reference for the Agent (stays in the session folder; never uploaded)
    return new Promise(function (res) {
      try {
        var xs = [], ys = [];
        K.strokes.forEach(function (s) { var b = bbox(s); xs.push(b.x, b.x + b.w); ys.push(b.y, b.y + b.h); });
        var x0 = Math.min.apply(null, xs) - 12, y0 = Math.min.apply(null, ys) - 12, w = Math.max.apply(null, xs) - x0 + 12, h = Math.max.apply(null, ys) - y0 + 12;
        var s = sv("svg", {xmlns: NS, viewBox: x0 + " " + y0 + " " + w + " " + h, width: Math.round(w), height: Math.round(h)});
        s.appendChild(sv("rect", {x: x0, y: y0, width: w, height: h, fill: "#ffffff"}));
        K.strokes.forEach(function (st) { s.appendChild(shape(st)); });
        var img = new Image(), url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(s)], {type: "image/svg+xml"}));
        img.onload = function () { var c = document.createElement("canvas"); c.width = Math.min(1600, Math.round(w)); c.height = Math.round(h * c.width / w);
          c.getContext("2d").drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url); res(c.toDataURL("image/png")); };
        img.onerror = function () { res(null); };
        img.src = url;
      } catch (e) { res(null); }
    });
  }

  // ---------------------------------------------------------------- proposals: compare, before/after, accept/reject
  function open(p, pick) {
    var U = W.ui; U.proposal = p; U.propPick = Math.min(pick || 0, Math.max(0, p.candidates.length - 1)); U.propAfter = true; U.right = "proposal";
    if (document.getElementById("ws").classList.contains("right-collapsed")) document.getElementById("ws").classList.remove("right-collapsed");
    W.setTool("select"); W.push(); W.renderPanels(); redraw(); bar();
  }
  function wire(pl) {
    var s = sv("svg", {viewBox: "0 0 240 150", "aria-hidden": "true"}), x = 0, y = 4, rowH = 0;
    var items = pl.items, top = Object.keys(items).filter(function (i) { return items[i].parent === pl.root && !items[i].hidden.desktop; }).sort(function (a, b) { return items[a].order - items[b].order; });
    top.forEach(function (id) {
      var sp = items[id].span.desktop, h = {"dashboard.head": 12, "dashboard.kpis": 18, "dashboard.chart": 34}[id] || 26;
      if (x + sp > 12) { x = 0; y += rowH + 4; rowH = 0; }
      s.appendChild(sv("rect", {x: 4 + x * 19.33, y: y, width: sp * 19.33 - 4, height: h, rx: 2, fill: "var(--sel-soft)", stroke: "var(--sel)", "stroke-width": 0.8}));
      var t = sv("text", {x: 8 + x * 19.33, y: y + 10, "font-size": 7, fill: "var(--text-2)"}); t.textContent = W.label(id).slice(0, 18); s.appendChild(t);
      x += sp; rowH = Math.max(rowH, h);
    });
    return s;
  }
  function proposalPanel(body, p) {
    var el = W.el, btn = W.btn, U = W.ui;
    var chosen = p.candidates[U.propPick];
    body.appendChild(el("div", {"class": "sel-head"}, el("div", {"class": "ic"}, W.icon(p.kind === "layout" ? "grid" : "deco")),
      el("div", {"class": "t"}, el("b", {text: (p.kind === "layout" ? "Layout" : "Decoration") + " proposal " + (p.id || "")}), el("code", {text: (p.method || "") + (p.sketchId ? " · " + p.sketchId : "")})),
      el("span", {"class": "chip " + (p.status === "open" ? "warn" : p.status === "accepted" ? "ok" : ""), text: p.status || "open"})));
    var sect = el("div", {"class": "sect"},
      el("div", {"class": "row"}, el("span", {"class": "lbl", text: "Canvas"}), el("div", {"class": "seg"},
        btn("Before", {text: "Before", pressed: !U.propAfter, tip: false, on: function () { U.propAfter = false; W.push(); W.renderRight(); redraw(); }}),
        btn("After", {text: "After", pressed: U.propAfter, tip: false, on: function () { U.propAfter = true; W.push(); W.renderRight(); redraw(); }}))),
      p.note ? el("div", {"class": "note small", style: "margin-top:6px", text: "Your note: " + p.note}) : null);
    body.appendChild(sect);
    if (K.strokes.length) {
      var orig = sv("svg", {"aria-hidden": "true"}), xs = [], ys = [];
      K.strokes.forEach(function (s) { var b = bbox(s); xs.push(b.x, b.x + b.w); ys.push(b.y, b.y + b.h); orig.appendChild(shape(s)); });
      var x0 = Math.min.apply(null, xs) - 8, y0 = Math.min.apply(null, ys) - 8;
      orig.setAttribute("viewBox", x0 + " " + y0 + " " + (Math.max.apply(null, xs) - x0 + 8) + " " + (Math.max.apply(null, ys) - y0 + 8));
      orig.style.cssText = "width:100%;height:100%";
      body.appendChild(el("div", {"class": "sect"}, el("h3", null, "Your sketch (kept unchanged)"), el("div", {"class": "pv", style: "height:84px;background:var(--panel-2);border:1px solid var(--line);border-radius:6px;display:grid;place-items:center;padding:6px"}, orig)));
    }
    var list = el("div", {"class": "sect"}, el("h3", null, p.candidates.length + " interpretation" + (p.candidates.length === 1 ? "" : "s")));
    var grid = el("div", {"class": "cands", style: "grid-template-columns:1fr;margin:0"});
    p.candidates.forEach(function (c, i) {
      var pv = c.decoration ? W.decoSvg(c.decoration) : c.layout ? wire(c.layout) : W.icon("info");
      grid.appendChild(el("button", {"class": "cand", type: "button", "aria-pressed": String(i === U.propPick), onclick: function () { U.propPick = i; U.propAfter = true; W.push(); W.renderRight(); }},
        el("div", {"class": "pv"}, pv), el("div", {"class": "cl"}, el("b", {text: c.label}),
          el("span", {"class": "muted small", text: c.decoration ? ((c.decoration.source || {}).method || "") + " · " + c.decoration.paths.length + " path(s) · behind content" :
            c.rows ? c.rows.join(" · ") + (c.undrawn && c.undrawn.length ? " · kept after: " + c.undrawn.map(W.label).join(", ") : "") : ""}))));
    });
    list.appendChild(grid); body.appendChild(list);
    var closed = p.status && p.status !== "open";
    body.appendChild(el("div", {"class": "sect"}, el("div", {"class": "grid2"},
      btn("Accept", {cls: "primary", icon: "check", text: "Accept", disabled: closed || !chosen, tip: "Add to your working draft (you still review and approve it)", on: function () { accept(p, chosen); }}),
      btn("Reject", {cls: "outline", icon: "x", text: "Reject", disabled: closed, on: function () { setStatus(p, "rejected"); W.closeProposal(); W.toast("Proposal rejected; your sketch is kept"); bar(); }})),
      el("div", {"class": "grid2", style: "margin-top:6px"},
        btn("Regenerate with Agent", {cls: "outline", icon: "agent", text: "Regenerate…", tip: "Ask your Agent for other interpretations (creates a task)", on: function () { W.closeProposal(); agentTask(p.kind === "layout" ? "sketch-layout" : "sketch-decoration"); }}),
        btn("Continue editing", {cls: "outline", icon: "pen", text: "Keep sketching", on: function () { W.closeProposal(); W.setTool("pen"); }})),
      el("p", {"class": "muted small", style: "margin:8px 0 0", text: "Accepting changes only your working draft. The site changes after you review and approve, and code is written only through Design-to-Code."})));
  }
  function setStatus(p, st) { if (p.id && /^P-/.test(p.id)) W.act("proposal-status", {id: p.id, status: st, candidate: W.ui.propPick}, true).then(W.loadState, function () {}); p.status = st; }
  function accept(p, c) {
    if (c.decoration) {
      var d = W.clone(c.decoration); d.source = Object.assign({}, d.source || {}, {proposal: p.id || null});
      W.addDecoration(d);
    } else if (c.layout) {
      var page = p.page || W.ui.page;
      W.begin(); var pl = W.ensurePage(); if (!pl) return;
      var decos = pl.decorations || [];
      W.draft.layout.pages[page] = W.clone(c.layout); W.draft.layout.pages[page].decorations = decos;
      W.commit("Applied layout proposal");
    }
    setStatus(p, "accepted");
    snap(); K.strokes = []; K.sel = []; save();
    W.closeProposal(); redraw(); bar();
    W.toast("Added to your draft — review and approve when ready (Ctrl+Enter)");
  }
  function openTaskResult(t) {
    var r = t.result;
    if (r.plan) {
      var pre = W.el("pre", {style: "white-space:pre-wrap;font:12px/1.55 var(--font);margin:0", text: r.plan});
      return W.dialog("Agent plan · " + t.taskId, W.el("div", null, W.el("p", {text: "A proposal only: nothing has been changed. Ask the Agent to implement it through Design-to-Code when you agree."}), pre),
        [{label: "Copy", on: function () { navigator.clipboard.writeText(r.plan); W.toast("Copied"); return false; }}, {label: "Close", cls: "primary"}], {wide: true});
    }
    open({id: t.taskId, kind: r.candidates[0] && r.candidates[0].layout ? "layout" : "decoration", page: t.page, sketchId: t.sketch, method: "Agent (" + (t.claimedBy || "agent") + ")",
          note: t.instruction, candidates: r.candidates, status: "open"}, 0);
  }
  window.ADE_WS_SKETCH = {mount: mount, tool: tool, redraw: redraw, overlay: overlay, pick: pick, key: key, undo: undo, proposalPanel: proposalPanel, openTaskResult: openTaskResult,
                          strokes: function () { return K.strokes; }, open: open};
})();
