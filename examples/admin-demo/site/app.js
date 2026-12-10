/* ADE preview application (design-to-code demo). Vanilla JS, no network, DOM built with textContent (no innerHTML of data).
   Content comes from content.js (scenario + language); structure variants come from the design tokens:
   --ade-layout / --ade-layout-nav (page composition, navigation) and, per scope, --ade-table-layout, --ade-kpi-style,
   --ade-chart-style, --ade-form-layout, --ade-calendar-view (Phase 08 component library). */
(function () {
  "use strict";
  var D = window.ADE_DATA, T = window.ADE_T, I = window.ADE_ICONS, SVGNS = "http://www.w3.org/2000/svg";
  var PREFS = {zebra: false, summaryLayout: "horizontal"}; // from design/preferences.json (P-004 revoked, P-006)
  var S = {sort: {key: "date", dir: "desc"}, query: "", status: "all", page: 1, perPage: 10, selected: {}, tasks: D.tasks.slice(), month: [2026, 11],
           orders: D.orders.slice(), focus: null};
  var STATUSES = ["pending", "approved", "ordered", "received", "rejected"];

  // ---------- helpers ----------
  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "text") el.textContent = v;
      else if (k === "class") el.className = v;
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    });
    // Component scope hook: every card is a design component unless it declares a more specific one (ADE Phase 03).
    if (/(^| )card( |$)/.test(el.className) && !el.hasAttribute("data-component")) {
      el.setAttribute("data-component", /(^| )kpi( |$)/.test(el.className) ? "kpi" : "card");
    }
    for (var i = 2; i < arguments.length; i++) append(el, arguments[i]);
    return el;
  }
  function append(el, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) c.forEach(function (x) { append(el, x); });
    else el.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
  }
  function s(tag, attrs) {
    var el = document.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === "text") el.textContent = attrs[k]; else el.setAttribute(k, attrs[k]); });
    for (var i = 2; i < arguments.length; i++) if (arguments[i]) el.appendChild(arguments[i]);
    return el;
  }
  function icon(name, label) {
    var svg = s("svg", {"class": "icon", viewBox: "0 0 24 24", "aria-hidden": label ? "false" : "true", focusable: "false"}, s("path", {d: I[name]}));
    if (label) { svg.setAttribute("role", "img"); svg.appendChild(s("title", {text: label})); }
    return svg;
  }
  var fmt0 = new Intl.NumberFormat("en-US", {maximumFractionDigits: 0});
  function money(v) { return D.value(v); }
  function stat(k) { return T.status[k] || k; }
  function f(str, v) { return T.fmt(str, v); }
  function monthTitle(y, m) { return D.lang === "zh" ? y + " 年 " + (m + 1) + " 月" : D.months[m] + " " + y; }
  function toast(msg) {
    var t = h("div", {"class": "toast", role: "status"}, icon("check"), msg);
    document.getElementById("toasts").appendChild(t);
    setTimeout(function () { t.remove(); }, 4000);
  }
  // Structure variant at the scope of `parent` (global ← page ← component), read from the compiled design tokens.
  function variant(parent, comp, name, allowed) {
    var probe = h("i", {"data-component": comp, hidden: true});
    parent.appendChild(probe);
    var v = getComputedStyle(probe).getPropertyValue("--ade-" + name).trim();
    probe.remove();
    return allowed.indexOf(v) >= 0 ? v : allowed[0];
  }
  function innerWidth(el) {
    var cs = getComputedStyle(el), w = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    return Math.max(300, Math.round(w > 0 ? w : document.getElementById("view").clientWidth - 42));
  }

  // ---------- shell ----------
  var ROUTES = [["dashboard", T.nav[0], "dashboard"], ["orders", T.nav[1], "table"], ["request", T.nav[2], "form"],
                ["schedule", T.nav[3], "calendar"], ["analytics", T.nav[4], "chart"]];
  function brand() {
    return h("div", {"class": "brand"}, h("span", {"class": "brand-mark", "aria-hidden": "true"}), h("div", null, T.brand, h("small", {text: T.brandSub})));
  }
  function notifications() {
    var pend = S.orders.filter(function (o) { return o.status === "pending"; }).slice(-2).reverse();
    var next = S.tasks.filter(function (t) { return !t.done && t.date >= D.today; })[0];
    return pend.map(function (o) { return [o.id + " · " + stat(o.status), o.item]; }).concat(next ? [[next.date.slice(5) + " " + next.time, next.title]] : []);
  }
  function shell() {
    var app = document.getElementById("app");
    var nav = h("nav", {"class": "nav", "aria-label": T.mainNav}, ROUTES.map(function (r) {
      return h("a", {href: "#/" + r[0], "data-route": r[0], title: r[1]}, icon(r[2]), h("span", {"class": "nav-label", text: r[1]}));
    }));
    var panel = h("div", {"class": "notif-panel", id: "notif-panel", role: "region", "aria-label": T.notifications, hidden: true},
      h("b", {text: T.notifications}), h("ul", null, notifications().map(function (n) { return h("li", null, h("span", {"class": "muted", text: n[0]}), h("span", {text: n[1]})); })));
    var bell = h("button", {"class": "btn btn-ghost btn-icon", "aria-label": T.notifications, "aria-expanded": "false", "aria-controls": "notif-panel", onclick: function () {
      var open = panel.hidden; panel.hidden = !open; bell.setAttribute("aria-expanded", String(open));
    }}, icon("bell"));
    panel.addEventListener("keydown", function (e) { if (e.key === "Escape") { panel.hidden = true; bell.setAttribute("aria-expanded", "false"); bell.focus(); } });
    var gq = h("input", {"class": "input", id: "gq", type: "search", placeholder: T.searchAll});
    var appbar = h("header", {"class": "appbar"}, brand(),
      h("form", {"class": "search app-search", role: "search", onsubmit: function (e) {
        e.preventDefault(); S.query = gq.value; S.status = "all"; S.page = 1; location.hash = "#/orders"; render();
      }}, icon("search"), h("label", {"class": "sr-only", "for": "gq", text: T.searchAll}), gq),
      h("div", {"class": "appbar-tools"}, h("div", {"class": "notif"}, bell, panel), h("span", {"class": "user-chip", text: T.user})));
    var collapse = h("button", {"class": "btn btn-ghost btn-icon collapse-btn", "aria-label": T.collapse, "aria-expanded": "true", "aria-controls": "sidebar", onclick: function () {
      var c = app.classList.toggle("nav-collapsed");
      collapse.setAttribute("aria-expanded", String(!c)); collapse.setAttribute("aria-label", c ? T.expand : T.collapse);
    }}, icon("panel"));
    append(app, [
      appbar,
      h("aside", {"class": "sidebar", id: "sidebar", "data-component": "nav"}, h("div", {"class": "side-head"}, brand(), collapse),
        nav, h("div", {"class": "sidebar-foot", text: f(T.signedIn, {u: T.user})})),
      h("div", {"class": "scrim", onclick: function () { app.classList.remove("nav-open"); }}),
      h("div", {"class": "main-wrap"},
        h("header", {"class": "topbar"},
          h("button", {"class": "btn btn-ghost btn-icon", "aria-label": T.openNav, "aria-controls": "sidebar", onclick: function () { app.classList.add("nav-open"); }}, icon("menu")),
          h("b", {text: T.brand})),
        h("main", {"class": "main", id: "main", tabindex: "-1"}, h("div", {"class": "content", id: "view"})))
    ]);
  }
  // Re-rendering replaces DOM nodes; without this, keyboard focus falls back to <body> (found by the Phase 03.1
  // real-keyboard test). The focused control is re-found by a stable attribute and focused again.
  function focusKey(container) {
    var a = document.activeElement;
    if (!a || a === container || !container.contains(a)) return null;
    var attr = a.id ? ["id", a.id] : a.getAttribute("aria-label") ? ["aria-label", a.getAttribute("aria-label")] : a.getAttribute("data-sort") ? ["data-sort", a.getAttribute("data-sort")] : a.getAttribute("data-status") ? ["data-status", a.getAttribute("data-status")] : null;
    return attr ? "[" + attr[0] + "=\"" + attr[1].replace(/["\\]/g, "\\$&") + "\"]" : null;
  }
  function restoreFocus(container, key) { if (key) { var el = container.querySelector(key); if (el) el.focus({preventScroll: true}); } }
  function route() { var r = (location.hash.replace(/^#\/?/, "") || "dashboard").split("?")[0]; return VIEWS[r] ? r : "dashboard"; }
  function render() {
    var r = route(), view = document.getElementById("view");
    // in-place re-render (same route): keep keyboard focus on the equivalent control and keep the scroll position
    var same = view.getAttribute("data-page") === r, key = same ? focusKey(view) : null;
    document.getElementById("app").classList.remove("nav-open");
    while (view.firstChild) view.removeChild(view.firstChild);
    view.setAttribute("data-page", r); // page scope hook: [data-page="x"] design overrides apply only here
    REDRAW = [];
    VIEWS[r](view);
    applyStructure(r, view); // Phase 08.1: arranged layout + decorations (no-op without a layout for this page)
    if (!same) window.scrollTo(0, 0);
    restoreFocus(view, key);
    document.querySelectorAll(".nav a").forEach(function (a) { if (a.getAttribute("data-route") === r) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    var rt = ROUTES.filter(function (x) { return x[0] === r; })[0];
    document.title = (rt ? rt[1] : T.components) + " · " + T.brand;
    if (EMBED_WS) window.parent.postMessage({adeRendered: r}, location.origin);
  }

  // ---------- structured layout + decorations (ADE Phase 08.1) ----------
  // window.ADE_LAYOUT comes from design-system/layout.js (approved design) or from the ADE workspace (embed=workspace).
  // Mapped components (data-ade-id) are re-parented and ordered as the layout says, so reading and keyboard order follow
  // the visual order; spans and breakpoints come from layout.css. Decorations are data: path strings checked against the
  // SVG path grammar, colours against hex/design tokens, drawn with createElementNS only, aria-hidden, no pointer events.
  var LAYOUT = window.ADE_LAYOUT || null, REDRAW = [];
  var PATH_OK = /^[MmLlHhVvCcSsQqTtAaZz0-9eE.,+\-\s]*$/, HEX_OK = /^#[0-9a-fA-F]{6}$/;
  var TOKEN_OK = /^token:(accent|accent-subtle|fg|fg-muted|fg-subtle|border|border-strong|surface|surface-subtle|success|warning|danger|info|chart-[1-5])$/;
  var TRANSFORM_OK = /^(\s*(translate|scale|rotate)\(\s*[-+0-9.eE,\s]{1,80}\)\s*)*$/;
  function colourOf(c) {
    if (!c || c === "none") return "none";
    if (HEX_OK.test(c)) return c;
    if (TOKEN_OK.test(c)) { var n = c.slice(6); return "var(" + (n.indexOf("chart-") === 0 ? "--ade-" : "--ade-color-") + n + ")"; }
    return "none";
  }
  function num(x, lo, hi, d) { return typeof x === "number" && isFinite(x) ? Math.max(lo, Math.min(hi, x)) : d; }
  function applyStructure(r, view) {
    var pl = LAYOUT && LAYOUT.pages && LAYOUT.pages[r];
    if (!pl) return;
    var byId = {};
    view.querySelectorAll("[data-ade-id]").forEach(function (el) { byId[el.getAttribute("data-ade-id")] = el; });
    byId[pl.root] = view;
    var items = pl.items || {};
    Object.keys(pl.containers || {}).forEach(function (cid) {
      var c = byId[cid];
      if (!c) return;
      Object.keys(items).filter(function (i) { return items[i].parent === cid; })
        .sort(function (a, b) { return items[a].order - items[b].order || (a < b ? -1 : 1); })
        .forEach(function (i) { if (byId[i] && byId[i] !== c && !byId[i].contains(c)) c.appendChild(byId[i]); });
    });
    (pl.decorations || []).forEach(function (d) {
      var a = byId[d.anchor];
      if (!a || d.hidden || !d.box || !Array.isArray(d.viewBox) || !Array.isArray(d.paths)) return;
      a.classList.add("ade-deco-anchor");
      var svg = s("svg", {"class": "ade-deco " + (d.layer === "front" ? "ade-deco-front" : "ade-deco-back"),
                         viewBox: d.viewBox.map(function (x) { return num(x, -1e5, 1e5, 0); }).join(" "),
                         preserveAspectRatio: d.aspect === "stretch" ? "none" : "xMidYMid meet", "aria-hidden": "true",
                         focusable: "false", "data-ade-deco": String(d.id).slice(0, 64)});
      svg.style.left = num(d.box.x, -50, 150, 0) + "%"; svg.style.top = num(d.box.y, -50, 150, 0) + "%";
      svg.style.width = num(d.box.w, 0.5, 200, 10) + "%"; svg.style.height = num(d.box.h, 0.5, 200, 10) + "%";
      svg.style.opacity = num(d.opacity, 0.05, 1, 1); svg.style.transform = "rotate(" + num(d.rotate, -360, 360, 0) + "deg)";
      d.paths.slice(0, 64).forEach(function (p) {
        if (typeof p.d !== "string" || p.d.length > 20000 || !PATH_OK.test(p.d)) return;
        var el = s("path", {d: p.d, "stroke-linecap": p.cap === "butt" || p.cap === "square" ? p.cap : "round", "stroke-linejoin": "round"});
        el.style.fill = colourOf(p.fill); el.style.stroke = colourOf(p.stroke);
        el.style.strokeWidth = num(p.strokeWidth, 0, 200, 1); el.style.opacity = num(p.opacity, 0, 1, 1);
        if (typeof p.transform === "string" && TRANSFORM_OK.test(p.transform)) el.setAttribute("transform", p.transform);
        svg.appendChild(el);
      });
      a.insertBefore(svg, a.firstChild);
    });
    REDRAW.forEach(function (f) { f(); });
  }
  function tag(el, id) { el.setAttribute("data-ade-id", id); return el; }
  function head(title, sub, actions) {
    return h("div", {"class": "page-head"}, h("div", null, h("h1", {text: title}), sub ? h("p", {text: sub}) : null), actions ? h("div", {"class": "actions"}, actions) : null);
  }

  // ---------- dashboard ----------
  function sum(a) { return a.reduce(function (x, y) { return x + (y || 0); }, 0); }
  function spark(values, cls, label) { // tiny trend line; gaps stay gaps
    var W = 120, H = 32, vals = values.filter(function (x) { return x !== null; }), lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    var d = "", pen = false;
    values.forEach(function (v, i) {
      if (v === null) { pen = false; return; }
      var x = (i / (values.length - 1) * (W - 4) + 2).toFixed(1), y = (H - 3 - (v - lo) / ((hi - lo) || 1) * (H - 6)).toFixed(1);
      d += (pen ? "L" : "M") + x + " " + y; pen = true;
    });
    return s("svg", {"class": "spark " + (cls || ""), viewBox: "0 0 " + W + " " + H, preserveAspectRatio: "none", role: "img", "aria-label": label}, s("path", {d: d}));
  }
  function segbar(parts) { // composition (not a trend): one segment per category, named for assistive technology
    var total = parts.reduce(function (a, p) { return a + p[2]; }, 0) || 1;
    return h("div", {"class": "segbar", role: "img", "aria-label": parts.map(function (p) { return p[1] + " " + p[2]; }).join(", ")},
      parts.filter(function (p) { return p[2]; }).map(function (p) { return h("span", {"class": "seg " + p[0], style: "width:" + (p[2] / total * 100).toFixed(1) + "%", title: p[1] + " " + p[2]}); }));
  }
  function meter(frac, label) {
    var pct = Math.max(0, Math.min(100, Math.round(frac * 100)));
    return h("div", {"class": "meter", role: "img", "aria-label": label + ": " + pct + "%"}, h("div", {"class": "meter-fill", style: "width:" + pct + "%"}));
  }
  function dashboard(v) {
    var pending = S.orders.filter(function (o) { return o.status === "pending"; });
    var open = S.tasks.filter(function (t) { return !t.done; });
    var dec = D.spend[11], nov = D.spend[10], delta = (dec - nov) / nov * 100, used = sum(D.spend) / sum(D.budget);
    append(v, tag(head(T.overview, T.dashSub, [h("a", {"class": "btn btn-primary", href: "#/request"}, icon("plus"), T.newAction)]), "dashboard.head"));
    var kpis = h("section", {"class": "kpis", "aria-label": T.keyFigures, "data-ade-id": "dashboard.kpis"});
    append(v, kpis);
    var style = variant(kpis, "kpi", "kpi-style", ["stat", "trend", "meter", "strip"]);
    kpis.setAttribute("data-kpi-style", style);
    var cum = [], acc = 0, accB = 0, cumB = [];
    D.spend.forEach(function (x, i) { acc += x || 0; accB += D.budget[i]; cum.push(acc); cumB.push(accB); });
    function kpi(label, value, d, good, extra) {
      return h("div", {"class": "card kpi"}, h("div", {"class": "kpi-label", text: label}), h("div", {"class": "kpi-value", text: value}),
        d && d.dir ? h("div", {"class": "delta " + (good === null ? "flat" : good ? "up" : "down")}, icon(d.dir), d.text)
                   : h("div", {"class": "delta muted", text: d ? d.text : " "}), extra || null);
    }
    var vis = {
      trend: [spark(D.spend, "", T.kpi1 + " · " + T.trend),
              segbar(STATUSES.map(function (st) { return [st, stat(st), S.orders.filter(function (o) { return o.status === st; }).length]; })),
              segbar([["received", T.done, S.tasks.length - open.length], ["pending", T.kpi3, open.length]]),
              spark(cum, "", T.kpi4 + " · " + T.trend)],
      meter: [meter(dec / D.budget[11], T.s0), meter(pending.length / S.orders.length, T.kpi2), meter(open.length / S.tasks.length, T.kpi3), meter(used, T.kpi4)]
    }[style] || [];
    append(kpis, [
      // colour follows the scenario's meaning of "better" (spend down = good, revenue down = bad, hours = neutral)
      kpi(T.kpi1, money(dec), {dir: delta < 0 ? "down" : "up", text: f(T.delta, {p: Math.abs(delta).toFixed(1)})},
          D.better ? (D.better === "down") === (delta < 0) : null, vis[0]),
      kpi(T.kpi2, String(pending.length), null, false, vis[1]),
      kpi(T.kpi3, String(open.length), null, false, vis[2]),
      kpi(T.kpi4, Math.round(used * 100) + "%", {dir: null, text: f(T.kpi4Sub, {v: money(sum(D.budget))})}, false, vis[3])]);
    Array.prototype.forEach.call(kpis.children, function (el, i) { el.setAttribute("data-ade-id", "dashboard.kpi-" + (i + 1)); });
    var q4 = D.spend[9] === null ? (D.spend[10] + D.spend[11]) : sum(D.spend.slice(9));
    append(v, h("section", {"class": "card periods-card", "aria-labelledby": "periods-h", "data-ade-id": "dashboard.periods"},
      h("div", {"class": "card-head"}, h("h2", {id: "periods-h", text: T.periodsH}), h("span", {text: T.periodsNote})),
      h("div", {"class": "card-body"}, h("dl", {"class": "periods" + (PREFS.summaryLayout === "horizontal" ? "" : " vertical")},
        h("div", null, h("dt", {text: T.perMonth}), h("dd", {text: money(dec)})),
        h("div", null, h("dt", {text: T.perQuarter}), h("dd", {text: money(q4)})),
        h("div", null, h("dt", {text: T.perYear}), h("dd", {text: money(sum(D.spend))}))))));
    var recent = S.orders.slice().sort(function (a, b) { return a.date < b.date ? 1 : -1; }).slice(0, 5);
    var upcoming = S.tasks.filter(function (t) { return !t.done && t.date >= D.today; }).slice(0, 4);
    append(v, h("div", {"class": "grid grid-2", "data-ade-id": "dashboard.pair"},
      h("section", {"class": "card recent-card", "data-ade-id": "dashboard.recent"}, h("div", {"class": "card-head"}, h("h2", {text: T.recentH}), h("a", {"class": "btn btn-ghost", href: "#/orders"}, T.viewAll, icon("right"))),
        h("div", {"class": "card-body"}, h("ul", {"class": "list"}, recent.map(function (o) {
          return h("li", null, h("div", {"class": "grow"}, h("div", {"class": "title", text: o.item}), h("div", {"class": "muted", text: o.id + " · " + o.requester})),
            h("span", {"class": "badge " + o.status, text: stat(o.status)}), h("b", {text: money(o.total)}));
        })))),
      h("section", {"class": "card upcoming-card", "data-ade-id": "dashboard.upcoming"}, h("div", {"class": "card-head"}, h("h2", {text: T.upcomingH}), h("a", {"class": "btn btn-ghost", href: "#/schedule"}, T.scheduleLink, icon("right"))),
        h("div", {"class": "card-body"}, h("ul", {"class": "list"}, upcoming.map(function (t) {
          var d = new Date(t.date + "T00:00:00");
          return h("li", null, h("div", {"class": "date-chip"}, h("b", {text: String(d.getDate())}), h("small", {text: D.months[d.getMonth()]})),
            h("div", {"class": "grow"}, h("div", {"class": "title", text: t.title}), h("div", {"class": "muted", text: t.time + " · " + t.owner})));
        }))))));
    var body = h("div", {"class": "card-body"});
    var chartCard = h("section", {"class": "card chart", "data-ade-id": "dashboard.chart"}, h("div", {"class": "card-head"}, h("h2", {text: T.chartH})), body);
    append(v, chartCard);
    var cs = variant(body, "chart", "chart-style", ["bars", "bullet", "lollipop", "area"]);
    chartCard.querySelector(".card-head").appendChild(legend(cs));
    body.appendChild(barChart(D.spend, D.budget, innerWidth(body), cs));
    REDRAW.push(function () { body.replaceChild(barChart(D.spend, D.budget, innerWidth(body), cs), body.lastChild); }); // width may change with the layout
  }

  // ---------- records (orders) ----------
  var COLS = [["id", 0], ["item", 1], ["requester", 2], ["date", 3], ["status", 4], ["qty", 5, 1], ["total", 6, 1]];
  function col(c) { return T.cols[c[1]]; }
  function filtered() {
    var q = S.query.trim().toLowerCase();
    var rows = S.orders.filter(function (o) {
      return (S.status === "all" || o.status === S.status) && (!q || (o.id + " " + o.item + " " + o.requester).toLowerCase().indexOf(q) >= 0);
    });
    var k = S.sort.key, dir = S.sort.dir === "asc" ? 1 : -1;
    return rows.sort(function (a, b) { return (a[k] > b[k] ? 1 : a[k] < b[k] ? -1 : 0) * dir || (a.id > b.id ? 1 : -1); });
  }
  function orders(v) {
    append(v, head(T.listTitle, T.listSub, [
      h("button", {"class": "btn", onclick: function () { toast(T.exportDone); }}, icon("download"), T.export),
      h("a", {"class": "btn btn-primary", href: "#/request"}, icon("plus"), T.newAction)]));
    var wrap = h("div", {"class": "records"});
    var card = h("section", {"class": "card", "aria-label": T.listTitle});
    wrap.appendChild(card);
    append(v, wrap);
    drawTable(card);
  }
  function drawTable(card) {
    var key = focusKey(card.parentNode);
    drawTableInner(card);
    restoreFocus(card.parentNode, key);
  }
  function sortButton(c, asTh) {
    var active = S.sort.key === c[0];
    return h("button", {"data-sort": c[0], "aria-pressed": asTh ? null : String(active), "class": asTh ? null : "chip", onclick: function () {
      S.sort = {key: c[0], dir: active && S.sort.dir === "asc" ? "desc" : "asc"}; drawTable(document.querySelector(".records > .card"));
    }}, col(c), icon(active ? (S.sort.dir === "asc" ? "up" : "down") : "sort"));
  }
  function checkbox(o, card) {
    return h("input", {type: "checkbox", "aria-label": f(T.selectRow, {id: o.id}), checked: !!S.selected[o.id],
      onchange: function (e) { S.selected[o.id] = e.target.checked; drawTable(card); }});
  }
  function badge(o) { return h("span", {"class": "badge " + o.status, text: stat(o.status)}); }
  function drawTableInner(card) {
    while (card.firstChild) card.removeChild(card.firstChild);
    var wrap = card.parentNode, old = wrap.querySelector(".detail");
    if (old) old.remove();
    var layout = variant(card, "table", "table-layout", ["standard", "grid", "cards", "split", "grouped"]);
    wrap.setAttribute("data-table-layout", layout);
    var rows = filtered();
    if (layout === "grouped") rows.sort(function (a, b) { return STATUSES.indexOf(a.status) - STATUSES.indexOf(b.status); }); // stable: keeps the sort inside a group
    var pages = Math.max(1, Math.ceil(rows.length / S.perPage));
    if (S.page > pages) S.page = pages;
    var pageRows = rows.slice((S.page - 1) * S.perPage, S.page * S.perPage);
    var nSel = Object.keys(S.selected).filter(function (k) { return S.selected[k]; }).length;
    if (nSel) {
      append(card, h("div", {"class": "toolbar batchbar", role: "region", "aria-label": T.batchRegion},
        h("b", {text: f(T.selected, {n: nSel})}), h("span", {"class": "spacer"}),
        h("button", {"class": "btn", "data-test": "batch-approve", onclick: function () {
          S.orders.forEach(function (o) { if (S.selected[o.id] && o.status === "pending") o.status = "approved"; });
          S.selected = {}; toast(T.batchDone); drawTable(card);
        }}, icon("check"), T.batch),
        h("button", {"class": "btn", onclick: function () { S.selected = {}; drawTable(card); }}, T.cancel)));
    } else {
      append(card, h("div", {"class": "toolbar"},
        h("div", {"class": "search"}, icon("search"), h("label", {"class": "sr-only", "for": "q", text: T.searchLabel}),
          h("input", {"class": "input", id: "q", type: "search", placeholder: T.searchPh, value: S.query,
            oninput: function (e) { S.query = e.target.value; S.page = 1; drawTable(card); var q = document.getElementById("q"); q.focus(); q.setSelectionRange(q.value.length, q.value.length); }})),
        h("div", {"class": "chips", role: "group", "aria-label": T.filterStatus}, ["all"].concat(STATUSES).map(function (st) {
          return h("button", {"class": "chip", "aria-pressed": String(S.status === st), "data-status": st, onclick: function () { S.status = st; S.page = 1; drawTable(card); }}, st === "all" ? T.all : stat(st));
        }))));
    }
    if (!rows.length) {
      append(card, h("div", {"class": "empty", role: "status"}, icon("inbox"), h("b", {text: T.empty}),
        h("span", {text: T.tryAnother}), h("button", {"class": "btn btn-ghost", onclick: function () { S.query = ""; S.status = "all"; drawTable(card); }}, T.clearFilters)));
      return;
    }
    if (layout === "cards") {
      append(card, h("div", {"class": "sortbar", role: "group", "aria-label": T.sort},
        COLS.filter(function (c) { return c[0] !== "status"; }).map(function (c) { return sortButton(c, false); })));
      append(card, h("div", {id: "orders-table", "data-component": "table", "class": "rowcards"},
        h("ul", {"class": "row-group", "aria-label": f(T.caption, {n: rows.length})}, pageRows.map(function (o) {
          return h("li", {"data-id": o.id, "class": "rowcard" + (S.selected[o.id] ? " selected" : "")},
            h("div", {"class": "rowcard-top"}, checkbox(o, card), h("b", {text: o.id}), badge(o)),
            h("div", {"class": "rowcard-title", text: o.item}), h("div", {"class": "muted", text: o.category + " · " + o.requester + " · " + o.date}),
            h("div", {"class": "rowcard-foot"}, h("span", {"class": "muted", text: col(COLS[5]) + " " + o.qty}), h("b", {"class": "total", text: money(o.total)})));
        }))));
    } else {
      var cols = layout === "split" ? COLS.filter(function (c) { return ["id", "item", "status", "total"].indexOf(c[0]) >= 0; }) : COLS;
      var allOnPage = pageRows.every(function (o) { return S.selected[o.id]; });
      var groups = [];
      pageRows.forEach(function (o) {
        var g = layout === "grouped" ? o.status : "all";
        if (!groups.length || groups[groups.length - 1].key !== g) groups.push({key: g, rows: []});
        groups[groups.length - 1].rows.push(o);
      });
      var table = h("table", {"class": (PREFS.zebra ? "zebra " : "") + (layout === "grid" ? "tbl-grid" : ""), id: "orders-table", "data-component": "table"},
        h("caption", {"class": "sr-only", text: f(T.caption, {n: rows.length})}),
        h("thead", null, h("tr", null,
          h("th", {"class": "check", scope: "col"}, h("input", {type: "checkbox", "aria-label": T.selectAll, checked: allOnPage,
            onchange: function (e) { pageRows.forEach(function (o) { S.selected[o.id] = e.target.checked; }); drawTable(card); }})),
          cols.map(function (c) {
            var active = S.sort.key === c[0];
            return h("th", {scope: "col", "class": c[2] ? "num" : null, "aria-sort": active ? (S.sort.dir === "asc" ? "ascending" : "descending") : "none"}, sortButton(c, true));
          }))),
        groups.map(function (g) {
          var total = rows.filter(function (o) { return o.status === g.key; }).length;
          return h("tbody", {"class": "row-group"}, layout === "grouped" ? h("tr", {"class": "group-row"}, h("th", {colspan: String(cols.length + 1), scope: "rowgroup"},
              h("span", {"class": "badge " + g.key, text: stat(g.key)}), h("span", {"class": "muted", text: f(T.group, {n: total})}))) : null,
            g.rows.map(function (o) {
              var cells = {
                id: h("td", null, h("b", {text: o.id})),
                item: layout === "split" ? h("td", null, h("button", {"class": "linklike", "aria-pressed": String(S.focus === o.id), onclick: function () { S.focus = o.id; drawTable(card); }}, o.item))
                                         : h("td", null, o.item, h("div", {"class": "sub", text: o.category})),
                requester: h("td", {text: o.requester}), date: h("td", {text: o.date}), status: h("td", null, badge(o)),
                qty: h("td", {"class": "num", text: String(o.qty)}), total: h("td", {"class": "num total", text: money(o.total)})};
              return h("tr", {"aria-selected": String(!!S.selected[o.id]), "data-id": o.id, "class": S.focus === o.id ? "focused" : null},
                h("td", {"class": "check"}, checkbox(o, card)), cols.map(function (c) { return cells[c[0]]; }));
            }));
        }));
      append(card, h("div", {"class": "table-scroll"}, table));
    }
    append(card, h("div", {"class": "pager"},
      h("span", {"aria-live": "polite", text: f(T.showing, {a: (S.page - 1) * S.perPage + 1, b: Math.min(S.page * S.perPage, rows.length), n: rows.length})}),
      h("div", {"class": "actions"},
        h("button", {"class": "btn btn-icon", "aria-label": T.prevPage, disabled: S.page <= 1, onclick: function () { S.page--; drawTable(card); }}, icon("left")),
        h("span", {style: "align-self:center", text: f(T.page, {p: S.page, n: pages})}),
        h("button", {"class": "btn btn-icon", "aria-label": T.nextPage, disabled: S.page >= pages, onclick: function () { S.page++; drawTable(card); }}, icon("right")))));
    if (layout === "split") {
      var o = S.orders.filter(function (x) { return x.id === S.focus; })[0] || pageRows[0];
      wrap.appendChild(h("aside", {"class": "card detail", "aria-label": T.details},
        h("div", {"class": "card-head"}, h("h2", {text: o.id}), badge(o)),
        h("div", {"class": "card-body"}, h("p", {"class": "detail-title", text: o.item}),
          h("dl", null, [[T.cols[2], o.requester], [T.cols[3], o.date], [T.cols[5], String(o.qty)], [T.unit, money(o.unitPrice)], [T.cols[6], money(o.total)]].map(function (r) {
            return [h("dt", {text: r[0]}), h("dd", {text: r[1]})];
          })),
          o.status === "pending" ? h("div", {"class": "actions"}, h("button", {"class": "btn btn-primary", onclick: function () { o.status = "approved"; toast(T.batchDone); drawTable(card); }}, icon("check"), T.confirm)) : null)));
    }
  }

  // ---------- request form (validation → review → submit) ----------
  function request(v) {
    append(v, head(T.formTitle, T.formSub));
    var wrap = h("div", {"class": "form-wrap"});
    append(v, wrap);
    formStep(wrap, {});
  }
  function field(id, label, hint, control, opt) {
    return h("div", {"class": "field", id: "f-" + id},
      h("label", {"for": id, text: label + (opt ? T.optional : "")}), hint ? h("span", {"class": "hint", id: id + "-hint", text: hint}) : null,
      h("span", {"class": "error-text", id: id + "-err"}, icon("alert"), h("span", {"class": "msg"})), control);
  }
  function stepper(n) {
    return h("ol", {"class": "stepper", "aria-label": f(T.step, {a: n, b: 3})}, [T.stepDetails, T.stepReview, T.stepDone].map(function (lbl, i) {
      return h("li", {"class": i + 1 < n ? "done" : i + 1 === n ? "current" : null, "aria-current": i + 1 === n ? "step" : null}, h("span", {"class": "step-n", text: String(i + 1)}), lbl);
    }));
  }
  function aside() {
    return h("aside", {"class": "card card-body aside-note", "aria-label": T.asideH}, h("b", {text: T.asideH}),
      h("ul", null, T.aside.map(function (x) { return h("li", {text: x}); })));
  }
  function formStep(wrap, val) {
    while (wrap.firstChild) wrap.removeChild(wrap.firstChild);
    var layout = variant(wrap, "form", "form-layout", ["split", "focused", "stepper", "inline", "sectioned"]);
    wrap.setAttribute("data-form-layout", layout);
    var form = h("form", {"class": "card card-body", novalidate: true, id: "request-form", "data-component": "form"});
    var itemSel = h("select", {"class": "select", id: "item", name: "item", "aria-describedby": "item-hint item-err"},
      h("option", {value: "", text: T.fChoose}), D.items.map(function (it, i) { return h("option", {value: String(i), selected: String(val.item) === String(i), text: it[0] + " — " + money(it[2])}); }));
    var F = {
      item: field("item", T.fItem, T.fItemHint, itemSel),
      qty: field("qty", T.fQty, T.fQtyHint, h("input", {"class": "input", id: "qty", name: "qty", inputmode: "numeric", value: val.qty || "", "aria-describedby": "qty-hint qty-err"})),
      needed: field("needed", T.fDate, null, h("input", {"class": "input", id: "needed", name: "needed", type: "date", value: val.needed || "", "aria-describedby": "needed-err"})),
      urgency: h("fieldset", null, h("legend", {text: T.fUrg}), T.urg.map(function (u, i) {
        return h("label", {"class": "radio"}, h("input", {type: "radio", name: "urgency", value: u, checked: (val.urgency || T.urg[0]) === u}), u);
      })),
      channel: field("channel", T.fOpt, T.fOptHint, h("input", {"class": "input", id: "channel", name: "channel", value: val.channel || "", "aria-describedby": "channel-hint"}), true),
      note: field("note", T.fNote, T.fNoteHint, h("textarea", {"class": "textarea", id: "note", name: "note", "aria-describedby": "note-hint note-err", text: val.note || ""}))
    };
    var actions = h("div", {"class": "actions"}, h("button", {"class": "btn btn-primary", type: "submit", id: "continue"}, T.continue),
      h("a", {"class": "btn btn-ghost", href: "#/orders"}, T.cancel));
    append(form, h("div", {id: "summary-slot"}));
    if (layout === "sectioned" || layout === "stepper") {
      // section headings name the group, not a field (a heading "Item" above a label "Item" reads as a duplicate);
      // the stepper already numbers the steps, so sections are not numbered again
      [[T.secWhat, [F.item, F.qty]], [T.secWhen, [F.needed, F.urgency]], [T.secWhy, [F.note, F.channel]]].forEach(function (sec) {
        append(form, h("section", {"class": "form-section"}, h("h2", null, sec[0]), sec[1]));
      });
    } else if (layout === "inline") {
      append(form, [F.item, F.qty, F.needed, F.urgency, F.channel, F.note]);
    } else {
      append(form, [F.item, h("div", {"class": "row-2"}, F.qty, F.needed), F.urgency, F.channel, F.note]);
    }
    append(form, actions);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var data = {item: itemSel.value, qty: form.qty.value.trim(), needed: form.needed.value, urgency: (form.querySelector("input[name=urgency]:checked") || {}).value,
                  channel: form.channel.value.trim(), note: form.note.value.trim()};
      var errs = validate(data);
      ["item", "qty", "needed", "note"].forEach(function (k) {
        var fl = document.getElementById("f-" + k), ctl = document.getElementById(k);
        fl.classList.toggle("has-error", !!errs[k]); fl.querySelector(".msg").textContent = errs[k] || "";
        if (errs[k]) ctl.setAttribute("aria-invalid", "true"); else ctl.removeAttribute("aria-invalid");
      });
      var slot = document.getElementById("summary-slot");
      while (slot.firstChild) slot.removeChild(slot.firstChild);
      var keys = Object.keys(errs);
      if (keys.length) {
        var sm = h("div", {"class": "error-summary", role: "alert", tabindex: "-1", id: "error-summary"}, h("h2", {text: T.problem}),
          h("ul", null, keys.map(function (k) { return h("li", null, h("a", {href: "#" + k, onclick: function (ev) { ev.preventDefault(); document.getElementById(k).focus(); }, text: errs[k]})); })));
        slot.appendChild(sm); sm.focus();
        return;
      }
      reviewStep(wrap, data, layout);
    });
    if (layout === "stepper") wrap.appendChild(stepper(1));
    if (layout === "focused") wrap.appendChild(aside());
    wrap.appendChild(form);
    if (layout !== "focused") wrap.appendChild(aside());
  }
  function validate(d) {
    var e = {};
    if (!d.item) e.item = T.fChoose;
    if (!d.qty) e.qty = T.eQty;
    else if (!/^\d+$/.test(d.qty) || +d.qty < 1 || +d.qty > 500) e.qty = T.eQtyRange;
    if (!d.needed) e.needed = T.eDate;
    else if (d.needed < D.today) e.needed = T.eDatePast;
    if (!d.note) e.note = T.eNote;
    return e;
  }
  function reviewStep(wrap, d, layout) {
    while (wrap.firstChild) wrap.removeChild(wrap.firstChild);
    var it = D.items[+d.item], total = Math.round(it[2] * +d.qty * 100) / 100, sending = false;
    var submit = h("button", {"class": "btn btn-primary", id: "submit", onclick: function () {
      if (sending) return; sending = true; submit.disabled = true; submit.textContent = T.submitting; // duplicate-submit guard
      setTimeout(function () {
        var id = D.idPrefix + (D.idStart + S.orders.length);
        S.orders.push({id: id, item: it[0], category: it[1], requester: D.people[0], qty: +d.qty, unitPrice: it[2], total: total, status: "pending", date: D.today});
        toast(f(T.submitted, {id: id})); location.hash = "#/orders";
      }, 250);
    }}, T.submit);
    if (layout === "stepper") wrap.appendChild(stepper(2));
    append(wrap, h("section", {"class": "card card-body review", "aria-labelledby": "review-h", id: "review"},
      h("h2", {id: "review-h", style: "margin-bottom:16px", text: T.reviewH}),
      h("dl", null, h("dt", {text: T.fItem}), h("dd", {text: it[0]}), h("dt", {text: T.fQty}), h("dd", {text: d.qty}),
        h("dt", {text: T.unit}), h("dd", {text: money(it[2]) + T.snapshot}), h("dt", {text: T.total}), h("dd", null, h("b", {text: money(total)})),
        h("dt", {text: T.fDate}), h("dd", {text: d.needed}), h("dt", {text: T.fUrg}), h("dd", {text: d.urgency}),
        h("dt", {text: T.fOpt}), h("dd", {text: d.channel ? T.optGiven : T.optNone}),
        h("dt", {text: T.fNote}), h("dd", {text: d.note})),
      h("div", {"class": "actions"}, submit, h("button", {"class": "btn", onclick: function () { formStep(wrap, d); }}, T.change))));
  }

  // ---------- schedule (calendar + tasks) ----------
  function iso(d) { return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); }
  function eventsOn(day) { return S.tasks.filter(function (t) { return t.date === day; }); }
  function agendaList(monthTasks, m) {
    return h("ul", {"class": "list agenda", "aria-label": T.agenda}, monthTasks.length ? monthTasks.map(function (t) {
      return h("li", null, h("div", {"class": "date-chip"}, h("b", {text: String(+t.date.slice(8))}), h("small", {text: D.months[m]})),
        h("div", {"class": "grow"}, h("div", {"class": "title", text: t.title}), h("div", {"class": "muted", text: t.time + " · " + t.owner})));
    }) : h("li", {"class": "muted", text: T.noTasks}));
  }
  function monthGrid(y, m, mini) {
    var first = new Date(y, m, 1), offset = (first.getDay() + 6) % 7, days = new Date(y, m + 1, 0).getDate();
    var cal = h("div", {"class": "cal" + (mini ? " cal-mini" : ""), "data-component": "calendar", role: "grid", "aria-label": monthTitle(y, m)});
    // ARIA grid: columnheaders and gridcells sit inside role=row wrappers (display: contents keeps the CSS grid);
    // a cell is named by its visible day number + visually hidden month/year and its task text (label-in-name, WCAG 2.5.3)
    var row = h("div", {"class": "cal-row", role: "row"});
    T.dow.forEach(function (d) { row.appendChild(h("div", {"class": "dow", role: "columnheader", text: d})); });
    cal.appendChild(row);
    var cells = Math.ceil((offset + days) / 7) * 7;
    for (var i = 0; i < cells; i++) {
      var d = new Date(y, m, i - offset + 1), day = iso(d), ev = eventsOn(day);
      if (i % 7 === 0) { row = h("div", {"class": "cal-row", role: "row"}); cal.appendChild(row); }
      row.appendChild(h("div", {"class": "day" + (d.getMonth() !== m ? " out" : "") + (day === D.today ? " today" : "") + (ev.length ? " has-ev" : ""), role: "gridcell",
          tabindex: d.getMonth() === m ? "0" : "-1", "data-date": day},
        h("span", {"class": "n", text: String(d.getDate())}), h("span", {"class": "sr-only", text: " " + monthTitle(d.getFullYear(), d.getMonth()) + (ev.length ? ", " + ev.length + ":" : "")}),
        ev.map(function (t) { return mini ? h("span", {"class": "sr-only", text: " " + t.title}) : h("div", {"class": "event" + (t.done ? " done" : ""), title: t.title, text: t.time + " " + t.title}); }),
        mini && ev.length ? h("span", {"class": "ev-dot", "aria-hidden": "true"}) : null));
    }
    return cal;
  }
  function timeline(y, m, monthTasks) {
    var days = new Date(y, m + 1, 0).getDate(), tags = [];
    monthTasks.forEach(function (t) { if (tags.indexOf(t.tag) < 0) tags.push(t.tag); });
    var grid = h("div", {"class": "timeline", "data-component": "calendar", role: "table", "aria-label": monthTitle(y, m), style: "--days:" + days});
    var hdr = h("div", {"class": "tl-row tl-head", role: "row"}, h("span", {"class": "tl-lane", role: "columnheader", text: T.tasks}));
    for (var d = 1; d <= days; d++) {
      var day = y + "-" + String(m + 1).padStart(2, "0") + "-" + String(d).padStart(2, "0");
      hdr.appendChild(h("span", {"class": "tl-day" + (day === D.today ? " today" : ""), "data-date": day, role: "columnheader", text: String(d)}));
    }
    grid.appendChild(hdr);
    tags.forEach(function (tag) {
      var lane = h("div", {"class": "tl-row", role: "row"}, h("span", {"class": "tl-lane", role: "rowheader", text: tag}));
      var mine = monthTasks.filter(function (t) { return t.tag === tag; }).sort(function (a, b) { return a.date < b.date ? -1 : 1; });
      mine.forEach(function (t, i) {
        // a bar runs until the next event in the same lane (max 7 days, never past month end); long titles end in "…"
        var d0 = +t.date.slice(8), next = i + 1 < mine.length ? +mine[i + 1].date.slice(8) : days + 1;
        var span = Math.max(1, Math.min(7, next - d0, days - d0 + 1));
        lane.appendChild(h("span", {"class": "tl-ev" + (t.done ? " done" : ""), role: "cell", style: "grid-row:1;grid-column:" + (d0 + 1) + " / span " + span, title: t.title},
          h("b", {text: t.time}), h("span", {"class": "tl-t", text: t.title})));
      });
      grid.appendChild(lane);
    });
    // scrollable on narrow screens → must be reachable by keyboard (axe scrollable-region-focusable, Phase 08)
    return h("div", {"class": "tl-scroll", tabindex: "0", role: "region", "aria-label": T.nav[3]}, grid);
  }
  function agendaView(y, m, monthTasks) {
    var out = h("div", {"class": "agenda-view", "data-component": "calendar"}), last = null, todayShown = false;
    function todayRow() { out.appendChild(h("div", {"class": "ag-today today", "data-date": D.today}, h("span", {text: T.today + " · " + (+D.today.slice(8)) + " " + D.months[+D.today.slice(5, 7) - 1]}))); todayShown = true; }
    monthTasks.forEach(function (t) {
      if (!todayShown && t.date > D.today && D.today.slice(0, 7) === t.date.slice(0, 7)) todayRow();
      if (t.date !== last) {
        var d = new Date(t.date + "T00:00:00");
        out.appendChild(h("h3", {"class": "ag-date"}, h("b", {text: String(d.getDate())}), " " + D.months[d.getMonth()] + " · " + T.dow[(d.getDay() + 6) % 7]));
        last = t.date;
      }
      out.appendChild(h("div", {"class": "ag-item" + (t.done ? " done" : "")}, h("span", {"class": "ag-time", text: t.time}),
        h("div", {"class": "grow"}, h("div", {"class": "title", text: t.title}), h("div", {"class": "muted ag-who", text: t.owner})), h("span", {"class": "ag-tag", text: t.tag})));
    });
    if (!todayShown && D.today.slice(0, 7) === y + "-" + String(m + 1).padStart(2, "0")) todayRow();
    if (!monthTasks.length) out.appendChild(h("p", {"class": "muted", text: T.noTasks}));
    return out;
  }
  function schedule(v) {
    var y = S.month[0], m = S.month[1];
    function shift(n) { var d = new Date(y, m + n, 1); S.month = [d.getFullYear(), d.getMonth()]; render(); }
    append(v, head(T.nav[3], T.schedSub, [h("button", {"class": "btn", onclick: function () { S.month = [2026, 11]; render(); }}, T.today)]));
    var monthTasks = S.tasks.filter(function (t) { return t.date.slice(0, 7) === y + "-" + String(m + 1).padStart(2, "0"); });
    var grid = h("div", {"class": "grid grid-2 sched"});
    append(v, grid);
    var view = variant(grid, "calendar", "calendar-view", ["month", "agenda", "timeline", "split"]);
    grid.setAttribute("data-calendar-view", view);
    var body = h("div", {"class": "card-body"});
    if (view === "month") append(body, [monthGrid(y, m, false), agendaList(monthTasks, m)]);
    else if (view === "agenda") append(body, agendaView(y, m, monthTasks));
    else if (view === "timeline") append(body, [timeline(y, m, monthTasks), agendaList(monthTasks, m)]);
    else append(body, h("div", {"class": "split-cal"}, monthGrid(y, m, true), agendaView(y, m, monthTasks)));
    append(grid, [
      h("section", {"class": "card"}, h("div", {"class": "card-head cal-head"},
          h("button", {"class": "btn btn-icon", "aria-label": T.prevMonth, onclick: function () { shift(-1); }}, icon("left")),
          h("h2", {text: monthTitle(y, m)}),
          h("button", {"class": "btn btn-icon", "aria-label": T.nextMonth, onclick: function () { shift(1); }}, icon("right"))), body),
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.tasks}), h("span", {id: "task-count", text: f(T.open, {n: monthTasks.filter(function (t) { return !t.done; }).length})})),
        h("div", {"class": "card-body"}, h("ul", {"class": "list"}, monthTasks.map(function (t) {
          return h("li", {"class": "task" + (t.done ? " done" : "")}, h("input", {type: "checkbox", id: "chk-" + t.id, checked: t.done,
            onchange: function (e) { t.done = e.target.checked; render(); }}),
            h("label", {"class": "grow", "for": "chk-" + t.id}, h("div", {"class": "title", text: t.title}), h("div", {"class": "muted", text: t.date.slice(5) + " " + t.time + " · " + t.tag})));
        }))))]);
  }

  // ---------- analytics ----------
  function legend(style) {
    return h("div", {"class": "legend legend-" + (style || "bars")}, h("span", null, h("i", {"class": "s1"}), T.s1), h("span", null, h("i", {"class": "s0"}), T.s0));
  }
  function niceMax(v) { var p = Math.pow(10, Math.floor(Math.log10(v))); return Math.ceil(v / p) * p; }
  function tick(v, big) { return v === 0 ? "0" : big ? fmt0.format(v / 1000) + "k" : fmt0.format(v); }
  // Charts use a viewBox equal to their measured pixel width so 11px axis text stays 11px at every viewport and layout.
  // narrow charts (phones): a 12 px month label needs ~36 px, so label every other month; tooltips and the table keep all twelve
  function monthTick(i, step) { return step >= 36 || i % 2 === 0; }
  function barChart(values, budget, W, style) { // R-CHART-01: comparison → bars/marks from a zero baseline. R-CHART-02: missing month is a labelled gap.
    var H = 240, L = 48, B = 28, T0 = 8, max = niceMax(Math.max.apply(null, budget.concat(values.filter(function (x) { return x !== null; })))), big = max >= 10000;
    var svg = s("svg", {viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": T.barAria, "data-chart-style": style});
    function Y(val) { return H - B - (H - T0 - B) * val / max; }
    for (var g = 0; g <= 4; g++) {
      var yv = T0 + (H - T0 - B) * (1 - g / 4);
      svg.appendChild(s("line", {"class": g ? "grid-line" : "axis", x1: L, x2: W, y1: yv, y2: yv}));
      svg.appendChild(s("text", {x: L - 8, y: yv + 4, "text-anchor": "end", text: tick(max * g / 4, big)}));
    }
    var step = (W - L) / values.length, bw = Math.min(28, step * 0.32);
    if (style === "area") {
      var seg = "", segs = [], line = "", pen = false;
      values.forEach(function (val, i) {
        var cx = L + step * (i + .5);
        if (val === null) { if (seg) segs.push(seg); seg = ""; pen = false; return; }
        seg += (seg ? "L" : "M") + cx.toFixed(1) + " " + Y(val).toFixed(1) + (seg ? "" : "");
        line += (pen ? "L" : "M") + cx.toFixed(1) + " " + Y(val).toFixed(1); pen = true;
        if (i === values.length - 1 || values[i + 1] === null) { segs.push(seg); seg = ""; }
      });
      segs.forEach(function (sg) {
        var xs = sg.match(/[ML]([\d.]+)/g).map(function (p) { return p.slice(1); });
        svg.appendChild(s("path", {"class": "area", d: sg + "L" + xs[xs.length - 1] + " " + (H - B) + "L" + xs[0] + " " + (H - B) + "Z"}));
      });
      var bl = "";
      budget.forEach(function (b, i) { var x0 = L + step * i, x1 = L + step * (i + 1); bl += (i ? "L" : "M") + x0.toFixed(1) + " " + Y(b).toFixed(1) + "L" + x1.toFixed(1) + " " + Y(b).toFixed(1); });
      svg.appendChild(s("path", {"class": "target-line", d: bl}));
      svg.appendChild(s("path", {"class": "line", d: line}));
    }
    values.forEach(function (val, i) {
      var cx = L + step * (i + .5), hb = (H - T0 - B) * budget[i] / max, tip = s("title", {text: D.months[i] + ": " + (val === null ? T.noData : money(val)) + " / " + money(budget[i])});
      if (style === "bars") svg.appendChild(s("rect", {"class": "bar muted", x: cx - bw - 1, y: H - B - hb, width: bw, height: hb})); // radius: --ade-chart-bar-radius
      if (val === null) svg.appendChild(s("text", {"class": "gap-label", x: cx, y: style === "bars" ? H - B - hb - 6 : H - B - 6, "text-anchor": "middle", text: T.noData})); // bars: above the pair, clear of the budget outline
      else {
        var hv = (H - T0 - B) * val / max;
        if (style === "bars") svg.appendChild(s("rect", {"class": "bar", x: cx + 1, y: H - B - hv, width: bw, height: hv}, tip));
        else if (style === "bullet") svg.appendChild(s("rect", {"class": "bar", x: cx - bw * 0.45, y: H - B - hv, width: bw * 0.9, height: hv}, tip));
        else if (style === "lollipop") { svg.appendChild(s("line", {"class": "stem", x1: cx, x2: cx, y1: H - B, y2: H - B - hv})); svg.appendChild(s("circle", {"class": "dot big", cx: cx, cy: H - B - hv, r: 5}, tip)); }
        else svg.appendChild(s("circle", {"class": "dot", cx: cx, cy: Y(val), r: 3}, tip));
      }
      if (style === "bullet" || style === "lollipop") svg.appendChild(s("line", {"class": "target", x1: cx - bw * 0.8, x2: cx + bw * 0.8, y1: Y(budget[i]), y2: Y(budget[i])}));
      if (monthTick(i, step)) svg.appendChild(s("text", {x: cx, y: H - 8, "text-anchor": "middle", text: D.months[i]}));
    });
    return h("div", {"class": "chart-scroll", "data-component": "chart"}, svg);
  }
  function niceStep(x) { var p = Math.pow(10, Math.floor(Math.log10(x))); return [1, 2, 2.5, 4, 5, 10].map(function (k) { return k * p; }).filter(function (v) { return v >= x; })[0]; }
  function lineChart(values, W, style) { // R-CHART-01: trend → line; R-CHART-02: break the path at null, never interpolate.
    var vals = values.filter(function (x) { return x !== null; }), mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
    var st = niceStep((mx - mn) / 3), lo = Math.floor(mn / st) * st, hi = lo + 4 * st;
    while (hi < mx) { st = niceStep(st * 1.01); lo = Math.floor(mn / st) * st; hi = lo + 4 * st; }
    var H = 220, L = 48, B = 28, T0 = 8, big = hi >= 10000; // non-zero baseline is labelled: trend chart, not comparison
    var svg = s("svg", {"data-component": "chart", viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": T.lineAria});
    for (var g = 0; g <= 4; g++) {
      var yv = T0 + (H - T0 - B) * (1 - g / 4);
      svg.appendChild(s("line", {"class": "grid-line", x1: L, x2: W, y1: yv, y2: yv}));
      svg.appendChild(s("text", {x: L - 8, y: yv + 4, "text-anchor": "end", text: tick(lo + (hi - lo) * g / 4, big)}));
    }
    var step = (W - L) / values.length, d = "", pen = false, segs = [], seg = [];
    function pt(i) { return [L + step * (i + .5), T0 + (H - T0 - B) * (1 - (values[i] - lo) / (hi - lo))]; }
    values.forEach(function (v, i) {
      if (v === null) { pen = false; if (seg.length) segs.push(seg); seg = []; svg.appendChild(s("text", {"class": "gap-label", x: L + step * (i + .5), y: H - B - 8, "text-anchor": "middle", text: T.gap})); return; }
      var p = pt(i); d += (pen ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); pen = true; seg.push(p);
    });
    if (seg.length) segs.push(seg);
    if (style === "area") segs.forEach(function (sg) {
      svg.appendChild(s("path", {"class": "area", d: sg.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join("") +
        "L" + sg[sg.length - 1][0].toFixed(1) + " " + (H - B) + "L" + sg[0][0].toFixed(1) + " " + (H - B) + "Z"}));
    });
    svg.appendChild(s("path", {"class": "line", d: d}));
    values.forEach(function (v, i) { if (v !== null) { var p = pt(i); svg.appendChild(s("circle", {"class": "dot", cx: p[0], cy: p[1], r: 3}, s("title", {text: D.months[i] + ": " + money(v)}))); } });
    D.months.forEach(function (mn2, i) { if (monthTick(i, step)) svg.appendChild(s("text", {x: L + step * (i + .5), y: H - 8, "text-anchor": "middle", text: mn2})); });
    return svg;
  }
  function dataTable(caption) { // R-CHART-03: accessible alternative
    return h("details", {style: "margin-top:12px"}, h("summary", {"class": "muted", text: T.viewTable}),
      h("div", {"class": "table-scroll"}, h("table", {"data-component": "table"}, h("caption", {"class": "sr-only", text: caption}),
        h("thead", null, h("tr", null, h("th", {scope: "col", text: T.month}), h("th", {scope: "col", "class": "num", text: T.s1}), h("th", {scope: "col", "class": "num", text: T.s0}))),
        h("tbody", null, D.months.map(function (mn, i) { return h("tr", null, h("td", {text: mn}), h("td", {"class": "num", text: D.spend[i] === null ? T.noData : money(D.spend[i])}), h("td", {"class": "num", text: money(D.budget[i])})); })))));
  }
  function analytics(v) {
    append(v, tag(head(T.anTitle, T.anSub), "analytics.head"));
    var byCat = {};
    S.orders.forEach(function (o) { byCat[o.category] = (byCat[o.category] || 0) + o.total; });
    var cats = Object.keys(byCat).sort(function (a, b) { return byCat[b] - byCat[a]; }), top = byCat[cats[0]];
    var body1 = h("div", {"class": "card-body"}), c1 = h("section", {"class": "card chart", "data-ade-id": "analytics.spend"}, h("div", {"class": "card-head"}, h("h2", {text: T.anChart})), body1);
    append(v, c1);
    var cs = variant(body1, "chart", "chart-style", ["bars", "bullet", "lollipop", "area"]);
    c1.querySelector(".card-head").appendChild(legend(cs));
    append(body1, [barChart(D.spend, D.budget, innerWidth(body1), cs), dataTable(T.anCaption)]);
    var body2 = h("div", {"class": "card-body"});
    append(v, h("div", {"class": "grid grid-2", "data-ade-id": "analytics.pair"},
      h("section", {"class": "card chart", "data-ade-id": "analytics.trend"}, h("div", {"class": "card-head"}, h("h2", {text: T.anTrend}), h("span", {text: T.anTrendNote})), body2),
      h("section", {"class": "card", "data-ade-id": "analytics.categories"}, h("div", {"class": "card-head"}, h("h2", {text: T.anCat}), h("span", {text: T.anCatNote})),
        h("div", {"class": "card-body", "data-chart-style": cs}, cats.map(function (c) {
          return h("div", {"class": "hbar"}, h("span", {text: c}), h("div", {"class": "track", role: "img", "aria-label": c + " " + money(byCat[c])}, h("div", {"class": "fill", style: "width:" + (byCat[c] / top * 100).toFixed(1) + "%"})), h("span", {"class": "num", text: money(byCat[c])}));
        })))));
    body2.appendChild(lineChart(D.spend, innerWidth(body2), cs));
    REDRAW.push(function () { body2.replaceChild(lineChart(D.spend, innerWidth(body2), cs), body2.lastChild); });
  }

  // ---------- component states (not in the navigation; opened from the Gallery for component comparison) ----------
  function components(v) {
    append(v, head(T.components, T.componentsSub));
    var dlg = h("dialog", {"class": "card dialog", "aria-labelledby": "dlg-h"},
      h("div", {"class": "card-body"}, h("h2", {id: "dlg-h", text: f(T.dialogTitle, {n: 3})}), h("p", {"class": "muted", text: T.dialogBody}),
        h("div", {"class": "actions"}, h("button", {"class": "btn btn-primary", onclick: function () { dlg.close(); toast(T.batchDone); }}, T.confirm),
          h("button", {"class": "btn", onclick: function () { dlg.close(); }}, T.cancel))));
    var tones = [["success", T.status.received], ["info", T.status.approved], ["warning", T.status.pending], ["danger", T.status.rejected]];
    append(v, h("div", {"class": "grid comp-grid"},
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.statusH})),
        h("div", {"class": "card-body"}, h("div", {"class": "badge-row"}, STATUSES.map(function (st) { return h("span", {"class": "badge " + st, text: stat(st)}); })),
          h("div", {"class": "state-meters"}, meter(0.83, T.kpi4), h("span", {"class": "muted", text: T.kpi4 + " · 83%"})))),
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.feedbackH})),
        h("div", {"class": "card-body alerts"}, tones.map(function (t, i) {
          return h("div", {"class": "alert " + t[0], role: i === 3 ? "alert" : "status"}, icon(t[0] === "danger" || t[0] === "warning" ? "alert" : t[0] === "success" ? "check" : "info"),
            h("span", null, h("b", {text: t[1]}), " · " + S.orders[i].id + " " + S.orders[i].item));
        }))),
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.loadingH}), h("span", {text: T.loadingNote})),
        h("div", {"class": "card-body", "aria-busy": "true"}, [0, 1, 2].map(function () { return h("div", {"class": "skeleton-row", "aria-hidden": "true"}, h("i", {"class": "sk sk-a"}), h("i", {"class": "sk sk-b"}), h("i", {"class": "sk sk-c"})); }))),
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.emptyH})),
        h("div", {"class": "empty", role: "status"}, icon("inbox"), h("b", {text: T.empty}), h("span", {text: T.tryAnother}), h("button", {"class": "btn btn-ghost"}, T.clearFilters))),
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.errorH})),
        h("div", {"class": "card-body"}, h("div", {"class": "alert danger"}, icon("alert"), h("span", {text: T.errorMsg})), h("div", {"class": "actions", style: "margin-top:12px"}, h("button", {"class": "btn"}, icon("refresh"), T.retry)))),
      h("section", {"class": "card"}, h("div", {"class": "card-head"}, h("h2", {text: T.dialogH})),
        h("div", {"class": "card-body"}, h("button", {"class": "btn btn-primary", onclick: function () { dlg.showModal(); }}, T.openDialog), dlg)),
      h("section", {"class": "card comp-wide"}, h("div", {"class": "card-head"}, h("h2", {text: T.buttonsH})),
        h("div", {"class": "card-body"}, h("div", {"class": "actions"}, h("button", {"class": "btn btn-primary"}, icon("plus"), T.primary), h("button", {"class": "btn"}, T.secondary),
          h("button", {"class": "btn btn-ghost"}, T.viewAll, icon("right")), h("button", {"class": "btn", disabled: true}, T.submitting)),
          h("div", {"class": "row-2", style: "margin-top:16px"}, h("div", {"class": "field"}, h("label", {"for": "cmp-in", text: T.search}), h("input", {"class": "input", id: "cmp-in", placeholder: T.placeholder})),
            h("div", {"class": "field"}, h("label", {"for": "cmp-sel", text: T.fItem}), h("select", {"class": "select", id: "cmp-sel"}, D.items.slice(0, 4).map(function (it) { return h("option", {text: it[0]}); }))))))));
  }

  var VIEWS = {dashboard: dashboard, orders: orders, request: request, schedule: schedule, analytics: analytics, components: components};

  // Rendered contrast: computed text colour (SVG text: fill) vs the first opaque ancestor background, for representative text.
  function rgb(str) { var m = str.match(/rgba?\(([^)]+)\)/); if (!m) return null; var p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; }
  function lum(c) { return [c.r, c.g, c.b].map(function (v) { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); })
                      .reduce(function (s0, v, i) { return s0 + v * [0.2126, 0.7152, 0.0722][i]; }, 0); }
  function bgOf(el) { for (; el && el.nodeType === 1; el = el.parentElement) { var c = rgb(getComputedStyle(el).backgroundColor); if (c && c.a > 0.9) return c; } return rgb(getComputedStyle(document.body).backgroundColor); }
  function renderedContrast() {
    var sel = ["#view h1", ".page-head p", ".nav a[aria-current]", ".nav a:not([aria-current])", ".btn-primary", ".badge", "th", "td",
               ".kpi-label", ".kpi-value", ".muted", ".hint", ".event", "label", ".chip", ".legend", ".btn:not(.btn-primary)", ".brand small",
               ".chart text", ".chart .gap-label", ".ag-tag", ".tl-ev", ".user-chip", ".alert", ".stepper li"];
    var out = [];
    sel.forEach(function (q) {
      var el = document.querySelector(q);
      if (!el || !el.getClientRects().length) return;
      var cs = getComputedStyle(el), fg = rgb(el instanceof SVGElement ? cs.fill : cs.color), bg = bgOf(el), a = lum(fg), b = lum(bg);
      out.push([q, (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)]);
    });
    return out;
  }

  // ---------- self-test (used by tests/test_demo_browser.py through headless Edge --dump-dom) ----------
  function selftest() {
    var R = [], doc = document.documentElement;
    // Measure settled styles: colour transitions (motion ≠ reduced) would otherwise be sampled mid-animation.
    document.head.appendChild(h("style", {id: "ade-selftest-static", text: "*,*::before,*::after{transition:none!important;animation:none!important}"}));
    function ok(name, cond, info) { R.push({check: name, pass: !!cond, info: info || ""}); }
    function overflow() { return doc.scrollWidth - doc.clientWidth; }
    Object.keys(VIEWS).forEach(function (r) {
      location.hash = "#/" + r; render();
      var h1 = document.querySelector("#view h1"), box = h1 && h1.getBoundingClientRect();
      ok("render:" + r, h1, "");
      // Layout check added after a real defect: content rendered in the DOM but was pushed below the first screen.
      ok("heading-in-first-viewport:" + r, box && box.top >= 0 && box.bottom <= window.innerHeight && box.left >= 0 && box.right <= window.innerWidth,
         box ? "top=" + Math.round(box.top) + " left=" + Math.round(box.left) : "missing");
      var main = document.getElementById("main").getBoundingClientRect();
      ok("main-beside-or-below-nav:" + r, main.top < window.innerHeight / 2 && main.width >= Math.min(window.innerWidth, 320) * 0.6, "main " + Math.round(main.width) + "px wide at top " + Math.round(main.top));
      ok("no-horizontal-overflow:" + r, overflow() <= 1, "overflow=" + overflow() + "px at " + window.innerWidth + "px");
      var bad = Array.prototype.filter.call(document.querySelectorAll("button, a[href], input, select"), function (el) {
        return !(el.textContent.trim() || el.getAttribute("aria-label") || (el.id && document.querySelector("label[for='" + el.id + "']")) || el.closest("label"));
      });
      ok("accessible-names:" + r, bad.length === 0, bad.length + " unnamed controls");
      ok("page-scope-hook:" + r, document.getElementById("view").getAttribute("data-page") === r, "");
      var low = renderedContrast(), worst = low.sort(function (a, b) { return a[1] - b[1]; })[0];
      ok("rendered-text-contrast:" + r, low.every(function (x) { return x[1] >= 4.5; }),
         worst ? "min " + worst[1].toFixed(2) + " on " + worst[0] : "no samples");
    });
    var wantLayout = getComputedStyle(doc).getPropertyValue("--ade-layout").trim() || "cards";
    ok("layout-applied", document.getElementById("app").getAttribute("data-layout") === wantLayout, wantLayout);
    location.hash = "#/orders"; render();
    var firstId = function () { var tr = document.querySelector("#orders-table [data-id]"); return tr && tr.getAttribute("data-id"); };
    document.querySelector("[data-sort=total]").click();
    var groups = Array.prototype.map.call(document.querySelectorAll("#orders-table .row-group"), function (g) {
      return Array.prototype.map.call(g.querySelectorAll("[data-id] .total"), function (td) { return +td.textContent.replace(/[^\d.]/g, ""); });
    });
    ok("table-sort-ascending", groups.length && groups.every(function (asc) { return asc.every(function (v, i) { return !i || asc[i - 1] <= v; }); }), groups.map(function (g) { return g.slice(0, 3).join(","); }).join(" | "));
    ok("aria-sort-set", document.querySelector("th[aria-sort=ascending] button[data-sort=total], button[data-sort=total][aria-pressed=true]"), "");
    document.querySelector(".chip[data-status=pending]").click();
    ok("filter-status", Array.prototype.every.call(document.querySelectorAll("#orders-table .badge"), function (b) { return b.classList.contains("pending"); }), "");
    var q = document.getElementById("q"); q.value = "zzz-no-match"; q.dispatchEvent(new Event("input"));
    ok("empty-state", document.querySelector(".empty"), "");
    S.query = ""; S.status = "all"; render();
    var cb = document.querySelector("#orders-table [data-id] input[type=checkbox]"); cb.click();
    ok("batch-bar-on-select", document.querySelector(".batchbar"), firstId());
    S.selected = {}; render();
    location.hash = "#/request"; render();
    document.getElementById("continue").click();
    ok("form-errors-shown", document.querySelectorAll(".field.has-error").length === 4 && document.getElementById("error-summary"), document.querySelectorAll(".field.has-error").length + " errors");
    ok("no-asterisks", document.querySelectorAll("#request-form label").length && !/\*/.test(document.getElementById("request-form").textContent), "");
    document.getElementById("item").value = "1"; document.getElementById("qty").value = "3"; document.getElementById("needed").value = "2026-12-20"; document.getElementById("note").value = "Year-end stock";
    document.getElementById("continue").click();
    ok("form-review-step", document.getElementById("review"), "");
    var n0 = S.orders.length, sb = document.getElementById("submit"); sb.click(); sb.click();
    ok("duplicate-submit-guard", sb.disabled, "");
    location.hash = "#/schedule"; render();
    ok("calendar-today", document.querySelector(".today[data-date='" + D.today + "']"), document.querySelector(".sched").getAttribute("data-calendar-view"));
    var chk = document.querySelector(".task input[type=checkbox]:not(:checked)"), open0 = parseInt(document.getElementById("task-count").textContent.replace(/\D+/g, " "), 10);
    chk.click();
    ok("task-toggle", parseInt(document.getElementById("task-count").textContent.replace(/\D+/g, " "), 10) === open0 - 1, open0 + "→" + document.getElementById("task-count").textContent);
    location.hash = "#/analytics"; render();
    ok("chart-gap-not-interpolated", (document.querySelector(".chart path.line").getAttribute("d").match(/M/g) || []).length === 2, "");
    ok("chart-table-alternative", document.querySelector("details table"), "");
    setTimeout(function () {
      ok("submit-created-once", S.orders.length === n0 + 1, (S.orders.length - n0) + " created");
      var pass = R.every(function (x) { return x.pass; });
      var payload = JSON.stringify({viewport: [window.innerWidth, window.innerHeight], scenario: D.scenario, lang: D.lang, results: R});
      if (window.parent !== window) window.parent.postMessage({adeSelftest: pass ? "PASS" : "FAIL", payload: payload}, "*");
      var pre = h("pre", {id: "ade-selftest", "data-result": pass ? "PASS" : "FAIL", text: payload});
      document.body.appendChild(pre); document.title = "SELFTEST:" + (pass ? "PASS" : "FAIL");
    }, 400);
  }

  // ---------- structure probe (evals/phase08_diversity.py): measured layout signature of the rendered design ----------
  function probe() {
    var out = {viewport: [window.innerWidth, window.innerHeight], scenario: D.scenario, lang: D.lang, pages: {}};
    function box(el) { if (!el || !el.getClientRects().length) return null; var b = el.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)]; }
    Object.keys(VIEWS).forEach(function (r) {
      location.hash = "#/" + r; render();
      var app = document.getElementById("app"), side = document.getElementById("sidebar"), bar = document.querySelector(".appbar");
      var cards = Array.prototype.filter.call(document.querySelectorAll("#view .card, #view .kpi"), function (c) { return c.getClientRects().length; });
      var tops = {}, lefts = {};
      cards.forEach(function (c) { var b = c.getBoundingClientRect(); tops[Math.round(b.top / 8)] = 1; lefts[Math.round(b.left / 8)] = 1; });
      var cs = cards.length ? getComputedStyle(cards[0]) : null, row = document.querySelector("#orders-table [data-id]");
      out.pages[r] = {nav: box(side), appbar: box(bar), main: box(document.getElementById("main")), content: box(document.getElementById("view")),
        cards: cards.length, rows: Object.keys(tops).length, columns: Object.keys(lefts).length,
        cardBorder: cs ? cs.borderTopWidth : null, cardRadius: cs ? cs.borderTopLeftRadius : null, cardShadow: cs ? cs.boxShadow !== "none" : null,
        h1: (function () { var e = document.querySelector("#view h1"); if (!e) return null; var c = getComputedStyle(e); return [c.fontSize, c.fontWeight, c.fontFamily.split(",")[0], c.textTransform]; })(),
        rowHeight: row ? Math.round(row.getBoundingClientRect().height) : null,
        variants: {layout: app.getAttribute("data-layout"), nav: app.getAttribute("data-nav"),
          table: (document.querySelector(".records") || {getAttribute: function () { return null; }}).getAttribute("data-table-layout"),
          kpi: (document.querySelector(".kpis") || {getAttribute: function () { return null; }}).getAttribute("data-kpi-style"),
          form: (document.querySelector(".form-wrap") || {getAttribute: function () { return null; }}).getAttribute("data-form-layout"),
          calendar: (document.querySelector(".sched") || {getAttribute: function () { return null; }}).getAttribute("data-calendar-view"),
          chart: (document.querySelector("svg[data-chart-style]") || {getAttribute: function () { return null; }}).getAttribute("data-chart-style")},
        bg: getComputedStyle(document.body).backgroundColor, fg: getComputedStyle(document.body).color, font: getComputedStyle(document.body).fontFamily.split(",")[0]};
    });
    var pre = h("pre", {id: "ade-probe", text: JSON.stringify(out)});
    document.body.appendChild(pre); document.title = "PROBE:DONE";
    if (window.parent !== window) window.parent.postMessage({adeProbe: JSON.stringify(out)}, "*");
  }

  // ---------- design selection (ADE Phase 03) ----------
  // ?candidate=<id> | ?preview=pending | ?version=<vN> load a generated preview stylesheet INSTEAD of the approved tokens.css.
  // Preview stylesheets are complete themes; the approved tokens.css is disabled once one has loaded, because its
  // [data-page]/[data-component] overrides are more specific than :root and would leak into every preview (Phase 07 fix).
  // ?embed=studio accepts live token CSS from the parent Studio page (postMessage), nothing else.
  var Q = new URLSearchParams(location.search), EMBED_WS = Q.get("embed") === "workspace";
  function previewHref() {
    var clean = function (x) { return (Q.get(x) || "").replace(/[^a-z0-9-]/g, "").slice(0, 40); };
    if (clean("candidate")) return "../design-session/preview/candidate-" + clean("candidate") + ".css";
    if (Q.get("preview") === "pending") return "../design-session/preview/pending.css";
    if (clean("version")) return "../design-session/preview/version-" + clean("version") + ".css";
    if (clean("library")) return "../design-session/preview/library-" + clean("library") + ".css"; // Phase 08: more directions
    return null;
  }
  var NAVS = "sidebar|topbar|rail|hybrid|collapsible|tabs".split("|"), LAYOUTS = "cards|editorial|panels|bento|stack|workspace|grid".split("|");
  function applyLayout() {
    var cs = getComputedStyle(document.documentElement), app = document.getElementById("app");
    var nav = cs.getPropertyValue("--ade-layout-nav").trim(), layout = cs.getPropertyValue("--ade-layout").trim();
    app.setAttribute("data-nav", NAVS.indexOf(nav) >= 0 ? nav : "sidebar");
    app.setAttribute("data-layout", LAYOUTS.indexOf(layout) >= 0 ? layout : "cards"); // page composition (Phase 03.1, Phase 08)
  }
  var SAFE_CSS = /^[\s\S]{0,200000}$/, UNSAFE_CSS = /url\s*\(|@import|expression\s*\(|javascript:|<\/?\s*style|\\/i;
  function acceptStudioCss(css) {
    if (typeof css !== "string" || !SAFE_CSS.test(css) || UNSAFE_CSS.test(css)) return false;
    var el = document.getElementById("ade-studio-css") || document.head.appendChild(h("style", {id: "ade-studio-css"}));
    el.textContent = css;
    var approved = document.querySelector('link[href$="tokens.css"]');
    if (approved) approved.disabled = !!css.trim(); // live Studio CSS is a complete theme: same reason as previews
    applyLayout(); render();
    return true;
  }
  if (EMBED_WS) { // ADE workspace (same origin, local server): live tokens, layout CSS and layout data from the parent only
    window.addEventListener("message", function (e) {
      if (e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.adeWorkspace !== 1) return;
      var ok = true;
      if (typeof e.data.route === "string" && VIEWS[e.data.route] && route() !== e.data.route) location.hash = "#/" + e.data.route;
      if ("layout" in e.data) LAYOUT = e.data.layout && typeof e.data.layout === "object" ? e.data.layout : null;
      if ("layoutCss" in e.data) {
        if (typeof e.data.layoutCss !== "string" || !SAFE_CSS.test(e.data.layoutCss) || UNSAFE_CSS.test(e.data.layoutCss)) ok = false;
        else {
          var el = document.getElementById("ade-layout-css") || document.head.appendChild(h("style", {id: "ade-layout-css"}));
          el.textContent = e.data.layoutCss;
          var lk = document.querySelector('link[href$="layout.css"]'); if (lk) lk.disabled = true;
        }
      }
      if (typeof e.data.css === "string") ok = acceptStudioCss(e.data.css) && ok; // re-renders
      else render();
      window.parent.postMessage({adeWorkspaceAck: ok ? "applied" : "rejected"}, location.origin);
    });
  }
  if (Q.get("embed") === "studio") {
    window.addEventListener("message", function (e) {
      if (e.source !== window.parent || !e.data || e.data.adeStudio !== 1) return;
      if (typeof e.data.route === "string" && VIEWS[e.data.route]) location.hash = "#/" + e.data.route;
      if ("css" in e.data) {
        var ok = acceptStudioCss(e.data.css);
        window.parent.postMessage({adeStudioAck: ok ? "applied" : "rejected"}, "*");
      }
    });
  }

  var wantSelftest = /[?&]selftest=1/.test(location.search), wantProbe = /[?&]probe=1/.test(location.search);
  function start() { document.documentElement.removeAttribute("data-ade-pending-css"); applyLayout(); render(); if (wantSelftest) selftest(); else if (wantProbe) probe(); }
  shell(); window.addEventListener("hashchange", render);
  document.addEventListener("click", function (e) { // close the notification panel on an outside click
    var p = document.getElementById("notif-panel");
    if (p && !p.hidden && !e.target.closest(".notif")) { p.hidden = true; document.querySelector(".notif .btn").setAttribute("aria-expanded", "false"); }
  });
  var href = previewHref();
  if (href) LAYOUT = null; // a candidate/version preview shows its own stylesheet, not the approved page structure
  if (href) { // wait for the preview stylesheet so layout and self-test see the selected design
    // Phase 08: stay invisible until then — otherwise the approved design flashes and the page jumps (layout shift 0.8)
    document.documentElement.setAttribute("data-ade-pending-css", "");
    setTimeout(function () { document.documentElement.removeAttribute("data-ade-pending-css"); }, 4000); // never stay hidden
    var tokensLink = document.querySelector('link[href$="tokens.css"]');
    var link = h("link", {rel: "stylesheet", href: href, id: "ade-preview-css"});
    link.addEventListener("load", function () { tokensLink.disabled = true; var lc = document.querySelector('link[href$="layout.css"]'); if (lc) lc.disabled = true; start(); });
    link.addEventListener("error", function () { document.title = "PREVIEW CSS MISSING"; start(); });
    tokensLink.parentNode.insertBefore(link, tokensLink.nextSibling);
    applyLayout(); render();
  } else {
    start();
  }
  var resizeTimer, lastW = window.innerWidth;
  window.addEventListener("resize", function () { // redraw charts only (other views keep form/table state)
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      if (window.innerWidth !== lastW && (route() === "analytics" || route() === "dashboard")) { lastW = window.innerWidth; render(); }
    }, 150);
  });
})();
