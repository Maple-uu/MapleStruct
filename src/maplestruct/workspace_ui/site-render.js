/* MapleStruct site renderer (Phase 08.2). ONE renderer for the builder canvas, the preview ("放映") and the exported prototype, so
   what is edited is exactly what is delivered. Input: an ade.site/0.1 document (see src/maplestruct/site.py).
   - DOM is built with createElement + textContent only: user text is never parsed as HTML.
   - Classes are the demo stylesheet's (app.css), so every theme (tokens.css / compiled theme CSS) applies unchanged.
   - Sections are 24-column grids with 8 px rows; a block's height is a minimum (content grows, nothing overlaps).
   - Tablet / mobile placement is derived from the desktop arrangement in reading order unless the section has its own.
   - Decorations are absolutely placed inside their section and never take pointer events.
   Also exposes the pure layout functions and the demo migration so the builder uses exactly the same rules. */
(function (root) {
  "use strict";
  var SVGNS = "http://www.w3.org/2000/svg", COLS = 24, ROW = 8, BP = {mobile: 639, tablet: 1023}, DEVICES = ["desktop", "tablet", "mobile"];
  var EXTRA_ICONS = {
    home: "M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-6h4v6", page: "M6 3h8l4 4v14H6zM14 3v4h4", file: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
    users: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20a6.5 6.5 0 0 1 13 0M16 4.3a3.5 3.5 0 0 1 0 6.4M18 14a6.5 6.5 0 0 1 3.5 6",
    user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 21a7.5 7.5 0 0 1 15 0", mail: "M3 6h18v12H3zM3 7l9 7 9-7",
    megaphone: "M4 10v4h3l8 4V6L7 10zM18 9a4 4 0 0 1 0 6M7 14l1 5h3l-1-5", star: "M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8L3.5 9.7l5.9-.8z",
    image: "M4 5h16v14H4zM4 15l5-5 4 4 3-3 4 4M15 9h.01", flask: "M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3M7 15h10",
    link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1", settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2V21a2 2 0 0 1-4 0v-.1a1.7 1.7 0 0 0-2.9-1.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 15.1H3a2 2 0 0 1 0-4h.1a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 3.1V3a2 2 0 0 1 4 0v.1a1.7 1.7 0 0 0 2.9 1.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0 1.2 2.9H21a2 2 0 0 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
    heart: "M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z", book: "M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11",
    flag: "M5 21V4M5 4h11l-2 4 2 4H5", phone: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z",
    "map-pin": "M12 21s-6-5.6-6-11a6 6 0 0 1 12 0c0 5.4-6 11-6 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z", clipboard: "M9 4h6v3H9zM7 5H5v16h14V5h-2M8 12h8M8 16h5",
    microscope: "M9 3l4 2-3 6-4-2zM8 11l-1 2M6 21h13M12 21a6 6 0 0 0 5.6-8.2M10 17h4", box: "M4 7.5L12 4l8 3.5v9L12 20l-8-3.5zM4 7.5l8 3.5 8-3.5M12 11v9",
    globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9S9.5 5.5 12 3z",
    minus: "M6 12h12", header: "M4 6h16M4 10h10M4 15h16v4H4z", kpi: "M4 18h4v-8H4zM10 18h4V6h-4zM16 18h4v-5h-4z"
  };
  var I = {};
  function icons() {
    var base = root.ADE_ICONS || {};
    Object.keys(base).forEach(function (k) { I[k] = base[k]; });
    Object.keys(EXTRA_ICONS).forEach(function (k) { if (!I[k]) I[k] = EXTRA_ICONS[k]; });
    return I;
  }
  icons();

  // ================================================================ pure layout rules (shared with the builder)
  function copyP(p) { return {x: p.x, y: p.y, w: p.w, h: p.h}; }
  function overlaps(a, b) { return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h; }
  function byYX(a, b) { return a.p.y - b.p.y || a.p.x - b.p.x || (a.id < b.id ? -1 : 1); }
  // Bands: blocks whose vertical ranges overlap (directly or through others) belong to one horizontal band.
  function bands(items) {
    var out = [], cur = null, bottom = -1;
    items.slice().sort(byYX).forEach(function (it) {
      if (!cur || it.p.y >= bottom) { cur = []; out.push(cur); bottom = it.p.y + it.p.h; } else bottom = Math.max(bottom, it.p.y + it.p.h);
      cur.push(it);
    });
    return out;
  }
  // Inside a band, blocks stacked in the same columns are read top to bottom, columns left to right (main + side column
  // stays main first, side second); unrelated blocks in one row are read left to right.
  function orderBand(band) {
    var cols = [];
    band.slice().sort(function (a, b) { return a.p.x - b.p.x || a.p.y - b.p.y; }).forEach(function (it) {
      var l = it.p.x, r = it.p.x + it.p.w, hit = cols.filter(function (c) { return l < c.r && r > c.l; });
      if (!hit.length) { cols.push({l: l, r: r, items: [it]}); return; }
      var m = hit[0];
      hit.slice(1).forEach(function (c) { m.items = m.items.concat(c.items); m.l = Math.min(m.l, c.l); m.r = Math.max(m.r, c.r); cols.splice(cols.indexOf(c), 1); });
      m.items.push(it); m.l = Math.min(m.l, l); m.r = Math.max(m.r, r);
    });
    cols.sort(function (a, b) { return a.l - b.l; });
    return [].concat.apply([], cols.map(function (c) { return c.items.sort(byYX); }));
  }
  function readingOrder(items) { return [].concat.apply([], bands(items).map(orderBand)); }
  function mapW(w, dev) { if (dev === "tablet") return w <= 8 ? 12 : COLS; if (dev === "mobile") return w <= 6 ? 12 : COLS; return w; }
  // Tablet / mobile from the desktop arrangement: reading order, then flow into lines; the last block of a short line
  // takes the rest of the line (no ragged half-empty rows). Heights stay minimums, so content still decides.
  function derive(items, dev) {
    var out = {}, y = null, prevBottom = 0, G = dev === "mobile" ? 1 : 2;
    bands(items).forEach(function (band) {
      var top = band.reduce(function (m, it) { return Math.min(m, it.p.y); }, Infinity);
      var bottom = band.reduce(function (m, it) { return Math.max(m, it.p.y + it.p.h); }, 0);
      y = y === null ? Math.min(top, 4) : y + Math.max(G, Math.min(4, top - prevBottom));
      var line = [], x = 0, lineY = y, lineH = 0;
      function flush() {
        if (!line.length) return;
        var used = line.reduce(function (a, p) { return a + p.w; }, 0);
        if (used < COLS) line[line.length - 1].w += COLS - used;
        y = lineY + lineH; line = [];
      }
      orderBand(band).forEach(function (it) {
        var w = mapW(it.p.w, dev);
        if (x + w > COLS) { flush(); lineY = y + G; x = 0; lineH = 0; }
        var p = {x: x, y: lineY, w: w, h: it.p.h};
        out[it.id] = p; line.push(p); x += w; lineH = Math.max(lineH, it.p.h);
      });
      flush();
      prevBottom = bottom;
    });
    return out;
  }
  // Push-down collision resolution: `first` ids keep their place, the rest keep theirs unless that overlaps something
  // already placed, in which case they move down just below it (never up: empty space the user left stays).
  function resolve(items, first) {
    first = first || [];
    var placed = [];
    items.slice().sort(function (a, b) {
      var fa = first.indexOf(a.id) >= 0 ? 0 : 1, fb = first.indexOf(b.id) >= 0 ? 0 : 1;
      return fa - fb || byYX(a, b);
    }).forEach(function (it) {
      for (var guard = 0; guard < 2000; guard++) {
        var hit = null;
        for (var i = 0; i < placed.length; i++) if (overlaps(it.p, placed[i].p)) { hit = placed[i]; break; }
        if (!hit) break;
        it.p.y = hit.p.y + hit.p.h;
      }
      placed.push(it);
    });
    return items;
  }
  function hiddenOn(o, dev) { return (o.hidden || []).indexOf(dev) >= 0; }
  // Roles (D-111): R.role is the account type being previewed (null = everyone, the design view). While designing,
  // everything stays visible and what this role cannot see is marked; in try mode and previews it is left out.
  function roleOf(id) { return ((R.doc && R.doc.roles) || []).filter(function (r) { return r.id === id; })[0] || null; }
  function canSee(o) { var rs = o && o.roles; return !R.role || !rs || !rs.length || rs.indexOf(R.role) >= 0; }
  function roleNames(rs) { return (rs || []).map(function (id) { var r = roleOf(id); return r ? r.name : id; }).join(" / "); }
  function roleUser() { var r = R.role && roleOf(R.role); return r && r.user ? String(r.user) : null; }
  // editRoles: who may add, change, delete or import through a component (the application's server checks it again)
  function canEdit(p) { var rs = p && p.editRoles; return !(p && p._readOnly) && (!R.role || !rs || !rs.length || rs.indexOf(R.role) >= 0); }
  function filtered(t, p) {
    var rows = (t && t.rows) || [];
    if (!p.filterKey) return rows;
    var want = String(p.filterValue == null ? "" : p.filterValue).toLowerCase();
    return rows.filter(function (r) { return String(r[p.filterKey] == null ? "" : r[p.filterKey]).toLowerCase() === want; });
  }
  function notReady(text) { return h("span", {"class": "ade-missing", title: text, text: R.doc && R.doc.lang === "en" ? "Not implemented" : "未实现"}); }
  // Placement of every block of a section that is visible on `dev`: [{id, b, p}] (p is a copy, safe to change).
  function placements(sec, dev) {
    var vis = (sec.blocks || []).filter(function (b) { return !hiddenOn(b, dev); });
    if (dev === "desktop") return resolve(vis.map(function (b) { return {id: b.id, b: b, p: copyP(b.place.desktop)}; }));
    var own = vis.filter(function (b) { return b.place[dev]; }), rest = vis.filter(function (b) { return !b.place[dev]; });
    if (!own.length) {
      var d = derive(vis.map(function (b) { return {id: b.id, p: b.place.desktop}; }), dev);
      return vis.map(function (b) { return {id: b.id, b: b, p: d[b.id]}; });
    }
    var out = resolve(own.map(function (b) { return {id: b.id, b: b, p: copyP(b.place[dev])}; }));
    if (rest.length) { // added on another device after this section was arranged here: appended below, in reading order
      var bottom = out.reduce(function (m, it) { return Math.max(m, it.p.y + it.p.h); }, 0) + 2;
      var dd = derive(rest.map(function (b) { return {id: b.id, p: b.place.desktop}; }), dev);
      rest.forEach(function (b) { var p = dd[b.id]; p.y += bottom; out.push({id: b.id, b: b, p: p}); });
    }
    return out;
  }
  function decoPlace(d, dev) { return d.place[dev] || d.place.desktop; }
  function deviceFor(width) { return width <= BP.mobile ? "mobile" : width <= BP.tablet ? "tablet" : "desktop"; }

  // ================================================================ document helpers
  function uid(prefix, taken) {
    for (;;) {
      var i = prefix + "-" + Math.random().toString(16).slice(2, 8);
      if (/^[a-z][a-z0-9-]{1,39}$/.test(i) && !taken[i]) { taken[i] = 1; return i; }
    }
  }
  function idsOf(doc) {
    var t = {};
    (doc.groups || []).forEach(function (g) { t[g.id] = 1; });
    (doc.pages || []).forEach(function (p) {
      t[p.id] = 1;
      (p.sections || []).forEach(function (s) { t[s.id] = 1; (s.blocks || []).concat(s.decos || []).forEach(function (b) { t[b.id] = 1; }); });
    });
    return t;
  }
  function localise(v, lang) {
    if (Array.isArray(v)) return v.map(function (x) { return localise(x, lang); });
    if (v && typeof v === "object") {
      var k = Object.keys(v);
      if (k.length === 2 && typeof v.zh === "string" && typeof v.en === "string") return v[lang === "en" ? "en" : "zh"];
      var o = {}; k.forEach(function (x) { o[x] = localise(v[x], lang); }); return o;
    }
    return v;
  }
  function getPath(o, path) { return String(path).split(".").reduce(function (a, k) { return a == null ? a : a[k]; }, o); }
  function setPath(o, path, value) {
    var ks = String(path).split("."), last = ks.pop(), cur = o;
    ks.forEach(function (k, i) { if (cur[k] == null) cur[k] = /^\d+$/.test(ks[i + 1] || last) ? [] : {}; cur = cur[k]; });
    cur[last] = value;
  }

  // ================================================================ text for the rendered site (in the site's language)
  var TX = {
    zh: {optional: "（选填）", choose: "请选择", all: "全部", clear: "清除筛选", tryAnother: "换个关键词，或", showing: "第 {a}–{b} 条，共 {n} 条",
         page: "第 {p} / {n} 页", prev: "上一页", next: "下一页", selectAll: "全选本页", selectRow: "选择 {id}", selected: "已选 {n} 项", cancel: "取消",
         batch: "批量操作", filter: "按状态筛选", sort: "排序", details: "详情", problem: "请修改以下问题", required: "请填写{label}",
         number: "{label}必须是数字", range: "{label}必须在 {min} 到 {max} 之间", today: "今天", prevMonth: "上个月", nextMonth: "下个月",
         noTasks: "本月没有任务", open: "{n} 项未完成", viewTable: "以表格查看", noData: "无数据", gap: "缺失", empty: "没有匹配的记录",
         notifications: "通知", menu: "打开导航", mainNav: "主导航", collapse: "收起导航", expand: "展开导航", signedIn: "当前用户：{u}",
         submitting: "正在提交…", from: "开始", to: "结束", image: "图片", noTable: "还没有选择数据表", step: "第 {a} / {b} 步",
         steps: ["填写信息", "核对", "完成"], review: "核对", confirm: "提交", change: "修改", sent: "已提交", search: "搜索", items: "{n} 项",
         ph: {title: "双击添加标题", subtitle: "添加副标题", text: "双击输入文字", note: "添加说明", label: "名称", value: "数值", item: "列表项",
              hint: "添加提示", heading: "标题", caption: "添加图片说明"},
         emptySec: "空白板块 — 从“插入”添加元素，或把元素拖到这里", hiddenHere: "在此设备隐藏：", roleOnly: "仅 {r} 可见", noCols: "这个身份看不到任何列", dow: ["一", "二", "三", "四", "五", "六", "日"],
         month: function (y, m) { return y + " 年 " + (m + 1) + " 月"; }, monthShort: function (m) { return (m + 1) + "月"; }},
    en: {optional: " (optional)", choose: "Choose…", all: "All", clear: "clear filters", tryAnother: "Try another search or ", showing: "Showing {a}–{b} of {n}",
         page: "Page {p} of {n}", prev: "Previous page", next: "Next page", selectAll: "Select all on this page", selectRow: "Select {id}", selected: "{n} selected",
         cancel: "Cancel", batch: "Batch actions", filter: "Filter by status", sort: "Sort", details: "Details", problem: "There is a problem",
         required: "Enter {label}", number: "{label} must be a number", range: "{label} must be from {min} to {max}", today: "Today",
         prevMonth: "Previous month", nextMonth: "Next month", noTasks: "No tasks this month", open: "{n} open", viewTable: "View as table",
         noData: "no data", gap: "gap", empty: "No matching records", notifications: "Notifications", menu: "Open navigation", mainNav: "Main",
         collapse: "Collapse navigation", expand: "Expand navigation", signedIn: "Signed in as {u}", submitting: "Submitting…", from: "From", to: "To",
         image: "Image", noTable: "No data table chosen yet", step: "Step {a} of {b}", steps: ["Details", "Review", "Done"], review: "Review",
         confirm: "Submit", change: "Change", sent: "Submitted", search: "Search", items: "{n} items",
         ph: {title: "Double-click to add a title", subtitle: "Add a subtitle", text: "Double-click to type", note: "Add a note", label: "Label", value: "Value",
              item: "List item", hint: "Add a hint", heading: "Heading", caption: "Add a caption"},
         emptySec: "Empty section — add elements from Insert, or drag them here", hiddenHere: "Hidden on this device: ", roleOnly: "Only {r}", noCols: "No columns are visible to this role",
         dow: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
         month: function (y, m) { return ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][m] + " " + y; },
         monthShort: function (m) { return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m]; }}
  };
  function fmt(s, v) { return String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && k in v ? v[k] : m; }); }

  // ================================================================ migration: the demo pages become ordinary pages
  // Runs where content.js has built window.ADE_DATA / ADE_T (one scenario, one language). Every text comes from there, so
  // the migrated pages say exactly what the demo said; ids are readable and stable.
  function migrate(D, T) {
    var lang = D.lang === "zh" ? "zh" : "en", zh = lang === "zh";
    var probe = D.value(1234.5), money = D.measure === "money";
    var nf = money ? {prefix: probe.replace(/[\d.,\s]+$/, ""), min: 2, max: 2} : {suffix: probe.replace(/^[\d.,]+/, ""), min: 0, max: 1};
    var sum = function (a) { return a.reduce(function (x, y) { return x + (y || 0); }, 0); };
    var STS = ["pending", "approved", "ordered", "received", "rejected"];
    var tables = {
      records: {name: T.listTitle, columns: [
        {key: "id", label: T.cols[0], type: "text"}, {key: "item", label: T.cols[1], type: "text"}, {key: "category", label: zh ? "类别" : "Category", type: "text"},
        {key: "requester", label: T.cols[2], type: "text"}, {key: "date", label: T.cols[3], type: "date"}, {key: "status", label: T.cols[4], type: "status"},
        {key: "qty", label: T.cols[5], type: "number", format: {min: 0, max: 0}}, {key: "unitPrice", label: T.unit, type: "number", format: nf},
        {key: "total", label: T.cols[6], type: "number", format: nf}],
        statuses: STS.map(function (k) { return {key: k, label: T.status[k], tone: k}; }),
        rows: D.orders.map(function (o) { return {id: o.id, item: o.item, category: o.category, requester: o.requester, date: o.date, status: o.status, qty: o.qty, unitPrice: o.unitPrice, total: o.total}; })},
      monthly: {name: T.chartH, columns: [{key: "month", label: T.month, type: "text"}, {key: "value", label: T.s1, type: "number", format: nf},
        {key: "target", label: T.s0, type: "number", format: nf}],
        rows: D.months.map(function (m, i) { return {month: m, value: D.spend[i], target: D.budget[i]}; })},
      events: {name: T.nav[3], columns: [{key: "date", label: T.cols[3], type: "date"}, {key: "time", label: zh ? "时间" : "Time", type: "time"},
        {key: "title", label: T.tasks, type: "text"}, {key: "owner", label: T.cols[2], type: "text"}, {key: "tag", label: zh ? "类别" : "Category", type: "text"},
        {key: "done", label: T.done, type: "bool"}],
        rows: D.tasks.map(function (t) { return {date: t.date, time: t.time, title: t.title, owner: t.owner, tag: t.tag, done: !!t.done}; })}
    };
    var orders = D.orders, tasks = D.tasks;
    var pending = orders.filter(function (o) { return o.status === "pending"; }), open = tasks.filter(function (t) { return !t.done; });
    var dec = D.spend[11], nov = D.spend[10], delta = (dec - nov) / nov * 100, used = sum(D.spend) / sum(D.budget);
    var cum = [], acc = 0; D.spend.forEach(function (x) { acc += x || 0; cum.push(acc); });
    function blk(id, type, name, at, props) { return {id: id, name: name, type: type, props: props, place: {desktop: {x: at[0], y: at[1], w: at[2], h: at[3]}}}; }
    function sec(id, name, blocks) { return {id: id, name: name, blocks: blocks, decos: []}; }
    function header(pid, title, sub, actions) { return sec("s-" + pid + "-head", zh ? "页面标题" : "Page header", [blk("b-" + pid + "-head", "header", zh ? "页面标题" : "Page header", [0, 0, 24, 6], {title: title, subtitle: sub || "", actions: actions || []})]); }
    var q4 = D.spend[9] === null ? (D.spend[10] + D.spend[11]) : sum(D.spend.slice(9));
    var recent = orders.slice().sort(function (a, b) { return a.date < b.date ? 1 : -1; }).slice(0, 5);
    var upcoming = tasks.filter(function (t) { return !t.done && t.date >= D.today; }).slice(0, 4);
    var kpiName = function (n) { return (zh ? "关键指标 " : "Key figure ") + n; };
    var dash = {id: "dashboard", scope: "dashboard", title: T.nav[0], nav: T.nav[0], icon: "dashboard", sections: [
      header("dashboard", T.overview, T.dashSub, [{label: T.newAction, icon: "plus", style: "primary", link: {page: "request"}}]),
      sec("s-dashboard-kpis", T.keyFigures, [
        blk("b-dashboard-kpi1", "kpi", kpiName(1), [0, 0, 6, 12], {label: T.kpi1, value: D.value(dec), note: fmt(T.delta, {p: Math.abs(delta).toFixed(1)}),
          trend: delta < 0 ? "down" : "up", tone: D.better ? ((D.better === "down") === (delta < 0) ? "good" : "bad") : "neutral",
          spark: D.spend.slice(), meter: Math.round(dec / D.budget[11] * 1000) / 10}),
        blk("b-dashboard-kpi2", "kpi", kpiName(2), [6, 0, 6, 12], {label: T.kpi2, value: String(pending.length), note: "", trend: "none", tone: "neutral",
          segments: STS.map(function (st) { return {label: T.status[st], value: orders.filter(function (o) { return o.status === st; }).length, tone: st}; }),
          meter: Math.round(pending.length / orders.length * 1000) / 10}),
        blk("b-dashboard-kpi3", "kpi", kpiName(3), [12, 0, 6, 12], {label: T.kpi3, value: String(open.length), note: "", trend: "none", tone: "neutral",
          segments: [{label: T.done, value: tasks.length - open.length, tone: "received"}, {label: T.kpi3, value: open.length, tone: "pending"}],
          meter: Math.round(open.length / tasks.length * 1000) / 10}),
        blk("b-dashboard-kpi4", "kpi", kpiName(4), [18, 0, 6, 12], {label: T.kpi4, value: Math.round(used * 100) + "%", note: fmt(T.kpi4Sub, {v: D.value(sum(D.budget))}),
          trend: "none", tone: "neutral", spark: cum, meter: Math.round(used * 1000) / 10})]),
      sec("s-dashboard-periods", T.periodsH, [blk("b-dashboard-periods", "summary", T.periodsH, [0, 0, 24, 10], {title: T.periodsH, note: T.periodsNote,
        items: [{label: T.perMonth, value: D.value(dec)}, {label: T.perQuarter, value: D.value(q4)}, {label: T.perYear, value: D.value(sum(D.spend))}]})]),
      sec("s-dashboard-pair", zh ? "最近与即将到来" : "Recent and upcoming", [
        blk("b-dashboard-recent", "list", T.recentH, [0, 0, 16, 30], {title: T.recentH, linkLabel: T.viewAll, link: {page: "orders"},
          items: recent.map(function (o) { return {title: o.item, meta: o.id + " · " + o.requester, badge: T.status[o.status], tone: o.status, value: D.value(o.total)}; })}),
        blk("b-dashboard-upcoming", "list", T.upcomingH, [16, 0, 8, 30], {title: T.upcomingH, linkLabel: T.scheduleLink, link: {page: "schedule"},
          items: upcoming.map(function (t) { return {title: t.title, meta: t.time + " · " + t.owner, date: t.date}; })})]),
      sec("s-dashboard-chart", T.chartH, [blk("b-dashboard-chart", "chart", T.chartH, [0, 0, 24, 30], {title: T.chartH, note: "", kind: "bar", source: "monthly",
        x: "month", y: "value", target: "target", agg: "none", legend: true, dataTable: false})])]};
    var list = {id: "orders", scope: "orders", title: T.nav[1], nav: T.nav[1], icon: "table", sections: [
      header("orders", T.listTitle, T.listSub, [{label: T.export, icon: "download", style: "secondary", message: T.exportDone},
                                                 {label: T.newAction, icon: "plus", style: "primary", link: {page: "request"}}]),
      sec("s-orders-table", T.listTitle, [blk("b-orders-table", "table", T.listTitle, [0, 0, 24, 40], {title: "", source: "records",
        columns: [{key: "id", emphasis: true}, {key: "item", sub: "category"}, {key: "requester"}, {key: "date"}, {key: "status"}, {key: "qty"}, {key: "total"}],
        search: true, searchPlaceholder: T.searchPh, filter: true, pageSize: 10, selectable: true, batchLabel: T.batch, batchMessage: T.batchDone, emptyText: T.empty})])]};
    var form = {id: "request", scope: "request", title: T.nav[2], nav: T.nav[2], icon: "form", sections: [
      header("request", T.formTitle, T.formSub),
      sec("s-request-form", T.formTitle, [
        blk("b-request-form", "form", T.formTitle, [0, 0, 16, 40], {title: "", fields: [
          {id: "item", label: T.fItem, type: "select", required: true, hint: T.fItemHint, placeholder: T.fChoose, w: 12,
           options: D.items.map(function (it) { return it[0] + " — " + D.value(it[2]); })},
          {id: "qty", label: T.fQty, type: "number", required: true, hint: T.fQtyHint, min: 1, max: 500, w: 6},
          {id: "needed", label: T.fDate, type: "date", required: true, w: 6},
          {id: "urgency", label: T.fUrg, type: "radio", required: false, options: T.urg.slice(), w: 12},
          {id: "channel", label: T.fOpt, type: "text", required: false, hint: T.fOptHint, w: 12},
          {id: "note", label: T.fNote, type: "textarea", required: true, hint: T.fNoteHint, w: 12}],
          submitLabel: T.continue, cancelLabel: T.cancel, cancelLink: {page: "orders"}, review: true, reviewTitle: T.reviewH, confirmLabel: T.submit,
          changeLabel: T.change, successText: fmt(T.submitted, {id: ""}).replace(/\s{2,}/g, " ").trim(), doneLink: {page: "orders"}, target: "records"}),
        blk("b-request-aside", "card", T.asideH, [16, 0, 8, 12], {title: T.asideH, text: T.aside.join("\n"), list: "bullet", tone: "note"})])]};
    var sched = {id: "schedule", scope: "schedule", title: T.nav[3], nav: T.nav[3], icon: "calendar", sections: [
      header("schedule", T.nav[3], T.schedSub),
      sec("s-schedule-main", T.nav[3], [
        blk("b-schedule-calendar", "calendar", zh ? "日历" : "Calendar", [0, 0, 16, 40], {title: "", source: "events", month: D.today.slice(0, 7)}),
        blk("b-schedule-tasks", "tasks", T.tasks, [16, 0, 8, 40], {title: T.tasks, source: "events"})])]};
    var an = {id: "analytics", scope: "analytics", title: T.nav[4], nav: T.nav[4], icon: "chart", sections: [
      header("analytics", T.anTitle, T.anSub),
      sec("s-analytics-main", T.anChart, [blk("b-analytics-bars", "chart", T.anChart, [0, 0, 24, 30], {title: T.anChart, note: "", kind: "bar", source: "monthly",
        x: "month", y: "value", target: "target", agg: "none", legend: true, dataTable: true})]),
      sec("s-analytics-pair", zh ? "趋势与分类" : "Trend and categories", [
        blk("b-analytics-trend", "chart", T.anTrend, [0, 0, 16, 26], {title: T.anTrend, note: T.anTrendNote, kind: "line", source: "monthly", x: "month", y: "value",
          target: "", agg: "none", legend: false, dataTable: false}),
        blk("b-analytics-cats", "chart", T.anCat, [16, 0, 8, 26], {title: T.anCat, note: T.anCatNote, kind: "hbar", source: "records", x: "", y: "total", target: "",
          by: "category", agg: "sum", legend: false, dataTable: false})])]};
    var notes = pending.slice(-2).reverse().map(function (o) { return {meta: o.id + " · " + T.status[o.status], title: o.item}; });
    var nxt = tasks.filter(function (t) { return !t.done && t.date >= D.today; })[0];
    if (nxt) notes.push({meta: nxt.date.slice(5) + " " + nxt.time, title: nxt.title});
    return {schema: "ade.site/0.1", name: T.brand, subtitle: T.brandSub, user: T.user, lang: lang, home: "dashboard", groups: [], notifications: notes,
            search: {enabled: true, placeholder: T.searchAll}, data: {today: D.today, tables: tables}, pages: [dash, list, form, sched, an]};
  }

  // ================================================================ DOM helpers
  var doc = root.document;
  function h(tag, attrs) {
    var el = doc.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "text") el.textContent = v;
      else if (k === "class") el.className = v;
      else if (k === "style") el.style.cssText = v;
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    });
    if (/(^| )card( |$)/.test(el.className) && !el.hasAttribute("data-component")) el.setAttribute("data-component", /(^| )kpi( |$)/.test(el.className) ? "kpi" : "card");
    for (var i = 2; i < arguments.length; i++) add(el, arguments[i]);
    return el;
  }
  function add(el, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) c.forEach(function (x) { add(el, x); });
    else el.appendChild(typeof c === "string" || typeof c === "number" ? doc.createTextNode(String(c)) : c);
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
  function s(tag, attrs) {
    var el = doc.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === "text") el.textContent = attrs[k]; else if (attrs[k] !== null && attrs[k] !== undefined) el.setAttribute(k, attrs[k]); });
    for (var i = 2; i < arguments.length; i++) if (arguments[i]) el.appendChild(arguments[i]);
    return el;
  }
  function icon(name, label) {
    var svg = s("svg", {"class": "icon", viewBox: "0 0 24 24", "aria-hidden": label ? "false" : "true", focusable: "false"}, s("path", {d: I[name] || I.page}));
    if (label) { svg.setAttribute("role", "img"); svg.appendChild(s("title", {text: label})); }
    return svg;
  }
  function color(c) {
    if (!c) return "";
    if (/^#[0-9a-fA-F]{6}$/.test(c)) return c;
    return {fg: "var(--ade-color-fg)", muted: "var(--ade-color-fg-muted)", accent: "var(--ade-color-accent)", success: "var(--ade-color-success)",
            warning: "var(--ade-color-warning)", danger: "var(--ade-color-danger)", info: "var(--ade-color-info)", surface: "var(--ade-color-surface)"}[c] || "";
  }

  // ================================================================ renderer state
  var R = {doc: null, page: null, opts: {}, data: null, rt: {}, tx: TX.zh, dev: "desktop", after: [], vcache: {}, mounted: false, lastW: 0, themes: {}, baseCss: ""};
  function rt(id, init) { if (!R.rt[id]) R.rt[id] = init; return R.rt[id]; }
  function tbl(id) { return id && R.data && R.data.tables ? R.data.tables[id] || null : null; }
  function colOf(t, key) { return t ? t.columns.filter(function (c) { return c.key === key; })[0] || null : null; }
  var NF = {}, SMALL = new Intl.NumberFormat("en-US", {maximumSignificantDigits: 3});
  function num(v, c) {
    var f = (c && c.format) || {}, min = f.min || 0, max = f.max === undefined ? Math.max(min, 2) : Math.max(min, f.max), k = min + ":" + max;
    if (!NF[k]) NF[k] = new Intl.NumberFormat("en-US", {minimumFractionDigits: min, maximumFractionDigits: max});
    // 0.0012 (a small cost) stays 0.0012: rounding it to “0” would claim nothing was spent
    if (f.max === undefined && v !== 0 && Math.abs(v) < 1) return (f.prefix || "") + SMALL.format(v) + (f.suffix || "");
    return (f.prefix || "") + NF[k].format(v) + (f.suffix || "");
  }
  // ade.usage-record/1 enumerations, shown in words in the usage table
  var USAGE_WORDS = {costType: {"provider-reported": ["服务商报告", "Provider-reported"], calculated: ["按价格计算", "Calculated"], estimated: ["估算", "Estimated"],
                                subscription: ["订阅费", "Subscription"], "local-infra": ["本地基础设施", "Local infrastructure"]},
                     source: {"provider-api": ["服务商接口", "Provider API"], meter: ["计量系统", "Meter"], manual: ["人工录入", "Manual"], simulated: ["模拟", "Simulated"]}};
  function show(v, c, t) {
    if (v === null || v === undefined || v === "") return "—";
    if (!c) return String(v);
    if (c.type === "number" && typeof v === "number") return num(v, c);
    var word = t && t === tbl("usage") && USAGE_WORDS[c.key] && USAGE_WORDS[c.key][v];
    if (word) return word[R.doc && R.doc.lang === "en" ? 1 : 0];
    if (c.type === "bool") return v ? "✓" : "—";
    if (c.type === "status") { var st = statusOf(t, v); return st ? st.label : String(v); }
    return String(v);
  }
  function statusOf(t, key) { return t && (t.statuses || []).filter(function (x) { return x.key === key; })[0] || null; }
  function badge(t, key) { var st = statusOf(t, key); return h("span", {"class": "badge " + (st ? st.tone : "neutral"), text: st ? st.label : String(key)}); }
  function toast(msg) {
    var box = doc.getElementById("toasts"); if (!box || !msg) return;
    var t = h("div", {"class": "toast", role: "status"}, icon("check"), msg);
    box.appendChild(t);
    setTimeout(function () { t.remove(); }, 4000);
  }
  function linkHref(l) {
    if (!l) return null;
    if (l.page) return "#/" + l.page;
    if (l.url && /^(https?:\/\/|mailto:)/i.test(l.url)) return l.url;
    return null;
  }
  function follow(l) {
    if (!l || R.opts.edit) return;
    if (l.page) go(l.page, true);
    else if (l.url && /^(https?:\/\/|mailto:)/i.test(l.url)) root.open(l.url, "_blank", "noopener");
  }
  function today() { return (R.data && R.data.today) || new Date().toISOString().slice(0, 10); }
  // Structure variant of the theme at a scope (page ← component), read from the compiled design tokens (as app.js does).
  function variant(parent, comp, name, allowed) {
    var key = comp + "|" + name;
    if (key in R.vcache) return R.vcache[key];
    var probe = h("i", {"data-component": comp, hidden: true});
    parent.appendChild(probe);
    var v = root.getComputedStyle(probe).getPropertyValue("--ade-" + name).trim();
    probe.remove();
    return (R.vcache[key] = allowed.indexOf(v) >= 0 ? v : allowed[0]);
  }
  function innerW(el) {
    var cs = root.getComputedStyle(el), w = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    return Math.max(220, Math.round(w > 0 ? w : 600));
  }

  // ================================================================ text helpers (edit mode marks every editable text)
  function E(ctx, path, attrs) { attrs = attrs || {}; if (ctx.edit && path) attrs["data-edit"] = path; return attrs; }
  function T_(ctx, tag, attrs, path, value, ph) {
    if (value === undefined || value === null || value === "") {
      if (!ctx.edit || !ph) return null;
      attrs = Object.assign({}, attrs || {}); attrs["class"] = ((attrs["class"] || "") + " ade-ph").trim(); attrs["data-ph"] = "1";
      return h(tag, E(ctx, path, attrs), ph);
    }
    return h(tag, E(ctx, path, attrs), String(value));
  }
  function paras(ctx, text, path, listKind, cls) {
    var lines = String(text || "").split("\n");
    if (listKind === "bullet" || listKind === "number") {
      var l = h(listKind === "bullet" ? "ul" : "ol", E(ctx, path, {"class": cls || null}));
      lines.filter(function (x) { return x.trim(); }).forEach(function (x) { l.appendChild(h("li", {text: x})); });
      return l;
    }
    var box = h("div", E(ctx, path, {"class": cls || null}));
    lines.forEach(function (x) { box.appendChild(h("p", {text: x || " "})); });
    return box;
  }
  function actionBtn(a, ctx, path, block) {
    var cls = "btn" + (a.style === "primary" ? " btn-primary" : a.style === "ghost" ? " btn-ghost" : "");
    var label = h("span", E(ctx, path), a.label || "");
    var href = linkHref(a.link);
    if (href && a.link.page) return h("a", {"class": cls, href: href, onclick: function (e) { e.preventDefault(); follow(a.link); }}, a.icon ? icon(a.icon) : null, label);
    if (href) return h("a", {"class": cls, href: href, target: "_blank", rel: "noopener noreferrer"}, a.icon ? icon(a.icon) : null, label);
    var missing = a._missing || (block.props && block.props._missing && !a._handler ? block.props._missing : "");
    if (missing && !R.opts.edit) return h("button", {"class": cls, type: "button", disabled: true, title: missing}, a.icon ? icon(a.icon) : null, label, notReady(missing));
    return h("button", {"class": cls, type: "button", onclick: function () { if (R.opts.operation) R.opts.operation({op:"action",block:block.id,handler:a._handler || block.id}); else if (!R.opts.edit) toast(a.message); }}, a.icon ? icon(a.icon) : null, label);
  }

  // ================================================================ blocks
  var BLOCKS = {};
  BLOCKS.header = function (p, ctx, b) {
    return h("div", {"class": "page-head"},
      h("div", null, T_(ctx, "h1", null, "title", p.title, ctx.tx.ph.title), T_(ctx, "p", null, "subtitle", p.subtitle, ctx.tx.ph.subtitle)),
      (p.actions || []).some(canSee) ? h("div", {"class": "actions"}, p.actions.map(function (a, i) { return canSee(a) ? actionBtn(a, ctx, "actions." + i + ".label", b) : null; })) : null);
  };
  BLOCKS.heading = function (p, ctx) {
    var tag = p.level === "h1" ? "h1" : p.level === "h3" ? "h3" : "h2";
    var el = T_(ctx, tag, {"class": "ade-heading", "data-level": tag, "data-align": p.align || "left"}, "text", p.text, ctx.tx.ph.heading);
    if (el && color(p.color)) el.style.color = color(p.color);
    return el || h("div");
  };
  BLOCKS.text = function (p, ctx) {
    var box = h("div", {"class": "ade-text", "data-size": p.size || "md", "data-weight": p.weight || "regular", "data-align": p.align || "left"});
    if (color(p.color)) box.style.color = color(p.color);
    if (!p.text) { if (ctx.edit) box.appendChild(h("p", E(ctx, "text", {"class": "ade-ph", "data-ph": "1"}), ctx.tx.ph.text)); return box; }
    var body = paras(ctx, p.text, "text", p.list);
    var href = linkHref(p.link);
    if (href) {
      var a = h("a", {href: href, "class": "ade-link"}, body);
      if (p.link.page) a.addEventListener("click", function (e) { e.preventDefault(); follow(p.link); }); else { a.target = "_blank"; a.rel = "noopener noreferrer"; }
      box.appendChild(a);
    } else box.appendChild(body);
    return box;
  };
  function spark(values, label) {
    var W = 120, H = 32, vals = values.filter(function (x) { return x !== null && x !== undefined; });
    if (vals.length < 2) return null;
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals), d = "", pen = false;
    values.forEach(function (v, i) {
      if (v === null || v === undefined) { pen = false; return; }
      var x = (i / (values.length - 1) * (W - 4) + 2).toFixed(1), y = (H - 3 - (v - lo) / ((hi - lo) || 1) * (H - 6)).toFixed(1);
      d += (pen ? "L" : "M") + x + " " + y; pen = true;
    });
    return s("svg", {"class": "spark", viewBox: "0 0 " + W + " " + H, preserveAspectRatio: "none", role: "img", "aria-label": label}, s("path", {d: d}));
  }
  function segbar(parts) {
    var total = parts.reduce(function (a, p) { return a + (p.value || 0); }, 0) || 1;
    return h("div", {"class": "segbar", role: "img", "aria-label": parts.map(function (p) { return p.label + " " + p.value; }).join(", ")},
      parts.filter(function (p) { return p.value; }).map(function (p) { return h("span", {"class": "seg " + p.tone, style: "width:" + (p.value / total * 100).toFixed(1) + "%", title: p.label + " " + p.value}); }));
  }
  function meter(frac, label) {
    var pct = Math.max(0, Math.min(100, Math.round(frac * 100)));
    return h("div", {"class": "meter", role: "img", "aria-label": label + ": " + pct + "%"}, h("div", {"class": "meter-fill", style: "width:" + pct + "%"}));
  }
  var fmtKpi = new Intl.NumberFormat("en-US", {maximumFractionDigits: 2}), fmtSmall = new Intl.NumberFormat("en-US", {maximumSignificantDigits: 3});
  // ade.usage-record cost types, as people read them
  var COST_TYPES = {"provider-reported": ["服务商报告", "Provider-reported"], calculated: ["按价格计算", "Calculated"], estimated: ["估算", "Estimated"],
                    subscription: ["订阅费", "Subscription"], "local-infra": ["本地基础设施", "Local infrastructure"]};
  BLOCKS.kpi = function (p, ctx) {
    var en = R.doc.lang === "en", computed = !!(p._missing || p.source), own = p.note;
    if (p._missing) p = Object.assign({}, p, {value: "—", note: en ? "Not connected to data" : "未连接数据", trend: "none"});
    else if (p.source) {
      // Computed from the bound table on every render: a figure never shows a number that is not in the data.
      var t = tbl(p.source), rows = filtered(t, p), mc = colOf(t, p.metric);
      var nums = rows.map(function (r) { return r[p.metric]; }).filter(function (v) { return v != null && v !== "" && Number.isFinite(Number(v)); });
      var sum = nums.reduce(function (a, v) { return a + Number(v); }, 0), agg = p.aggregate || "count", val;
      if (agg === "count") val = String(rows.length);
      else if (!nums.length) val = "—"; // nothing measured: unknown, not zero
      else {
        var v = agg === "avg" ? sum / nums.length : sum, a = Math.abs(v);
        val = mc && mc.format ? num(v, mc) : a > 0 && a < 1 ? fmtSmall.format(v) : fmtKpi.format(v); // 0.0012 stays 0.0012, never “0”
        var cur = colOf(t, "currency") && p.metric === "cost" ? rows.map(function (r) { return r.currency; }).filter(Boolean) : []; // money only, not tokens
        if (cur.length && cur.every(function (c) { return c === cur[0]; })) val = cur[0] + " " + val; // usage records carry their currency
      }
      var fv = p.filterKey === "costType" ? COST_TYPES[p.filterValue] : null, fc = colOf(t, p.filterKey);
      var fl = fv ? fv[en ? 1 : 0] : fc && fc.type === "status" ? (statusOf(t, p.filterValue) || {label: p.filterValue}).label : p.filterValue; // a status shows its name, not its key
      var basis = (t ? t.name || p.source : p.source) + (p.filterKey ? " · " + (fl || "—") : "") + " · " + (en ? rows.length + " records" : rows.length + " 条记录");
      if (agg !== "count" && nums.length < rows.length) basis += en ? " · " + (rows.length - nums.length) + " unknown" : " · " + (rows.length - nums.length) + " 条未知";
      p = Object.assign({}, p, {value: val, trend: "none", note: p.note || basis});
    }
    var style = variant(ctx.wrap, "kpi", "kpi-style", ["stat", "trend", "meter", "strip"]);
    ctx.wrap.setAttribute("data-kpi-style", style);
    var extra = null;
    if (style === "trend") extra = (p.spark && spark(p.spark, p.label)) || ((p.segments || []).length ? segbar(p.segments) : null);
    else if (style === "meter" && typeof p.meter === "number") extra = meter(p.meter / 100, p.label);
    var note;
    if (p.trend === "up" || p.trend === "down") {
      note = h("div", {"class": "delta " + (p.tone === "good" ? "up" : p.tone === "bad" ? "down" : "flat")}, icon(p.trend), T_(ctx, "span", null, "note", p.note, ctx.tx.ph.note));
    } else if (computed && !own) note = h("div", {"class": "delta muted kpi-basis", title: en ? "Computed from the data" : "根据数据计算", text: p.note}); // not editable: it is not design text
    else note = p.note ? h("div", E(ctx, "note", {"class": "delta muted"}), p.note)
                         : ctx.edit ? h("div", E(ctx, "note", {"class": "delta muted ade-ph", "data-ph": "1"}), ctx.tx.ph.note) : h("div", {"class": "delta muted", text: " "});
    return h("div", {"class": "card kpi"}, T_(ctx, "div", {"class": "kpi-label"}, "label", p.label, ctx.tx.ph.label),
      computed ? h("div", {"class": "kpi-value", "data-computed": "1", text: p.value}) : T_(ctx, "div", {"class": "kpi-value"}, "value", p.value, ctx.tx.ph.value) || h("div", {"class": "kpi-value", text: " "}), note, extra);
  };
  function cardHead(ctx, b, p, extra) {
    var hid = b.id + "-h";
    var head = h("div", {"class": "card-head"}, T_(ctx, "h2", {id: hid}, "title", p.title, ctx.tx.ph.title), T_(ctx, "span", null, "note", p.note, null), extra || null);
    return head.childNodes.length ? head : null;
  }
  // In the application, a designed list or summary without its data handler shows that, not the sample items.
  function missingCard(p, ctx, b) {
    return h("section", {"class": "card"}, cardHead(ctx, b, p), h("div", {"class": "card-body"}, h("p", {"class": "muted"},
      notReady(p._missing), " ", R.doc.lang === "en" ? "This element has no data source yet." : "此元素尚未连接数据。")));
  }
  BLOCKS.summary = function (p, ctx, b) {
    if (p._missing) return missingCard(p, ctx, b);
    var items = p.items || [];
    return h("section", {"class": "card periods-card", "aria-labelledby": p.title ? b.id + "-h" : null}, cardHead(ctx, b, p),
      h("div", {"class": "card-body"}, h("dl", {"class": "periods", style: "--n:" + Math.max(1, items.length)}, items.map(function (it, i) {
        return h("div", null, T_(ctx, "dt", null, "items." + i + ".label", it.label, ctx.tx.ph.label), T_(ctx, "dd", null, "items." + i + ".value", it.value, ctx.tx.ph.value));
      }))));
  };
  BLOCKS.list = function (p, ctx, b) {
    if (p._missing) return missingCard(p, ctx, b);
    var link = p.linkLabel ? h("a", {"class": "btn btn-ghost", href: linkHref(p.link) || "#", onclick: function (e) { e.preventDefault(); follow(p.link); }},
      h("span", E(ctx, "linkLabel"), p.linkLabel), icon("right")) : null;
    var items = p.items || [];
    return h("section", {"class": "card ade-list" + (items.some(function (x) { return x.date; }) ? " upcoming-card" : " recent-card")}, cardHead(ctx, b, p, link),
      h("div", {"class": "card-body"}, h("ul", {"class": "list"}, items.length ? items.map(function (it, i) {
        var q = "items." + i + ".";
        if (it.date) {
          var d = new Date(it.date + "T00:00:00");
          return h("li", null, h("div", {"class": "date-chip"}, h("b", {text: String(d.getDate())}), h("small", {text: ctx.tx.monthShort(d.getMonth())})),
            h("div", {"class": "grow"}, T_(ctx, "div", {"class": "title"}, q + "title", it.title, ctx.tx.ph.item), T_(ctx, "div", {"class": "muted"}, q + "meta", it.meta, null)));
        }
        return h("li", null, h("div", {"class": "grow"}, T_(ctx, "div", {"class": "title"}, q + "title", it.title, ctx.tx.ph.item), T_(ctx, "div", {"class": "muted"}, q + "meta", it.meta, null)),
          it.badge ? h("span", E(ctx, q + "badge", {"class": "badge " + (it.tone || "neutral")}), it.badge) : null, it.value ? h("b", E(ctx, q + "value"), it.value) : null);
      }) : (ctx.edit ? h("li", {"class": "muted ade-ph", text: ctx.tx.ph.item}) : null))));
  };

  // ---------------------------------------------------------------- charts
  function niceMax(v) { if (v <= 0) return 1; var p = Math.pow(10, Math.floor(Math.log10(v))); return Math.ceil(v / p) * p; }
  function niceStep(x) { if (x <= 0) return 1; var p = Math.pow(10, Math.floor(Math.log10(x))); return [1, 2, 2.5, 4, 5, 10].map(function (k) { return k * p; }).filter(function (v) { return v >= x; })[0]; }
  var fmtTick = new Intl.NumberFormat("en-US", {maximumFractionDigits: 1});
  function tick(v, big) { return v === 0 ? "0" : big ? fmtTick.format(v / 1000) + "k" : fmtTick.format(v); }
  function series(p) {
    var t = tbl(p.source);
    if (!t) return null;
    var rows = filtered(t, p), yc = colOf(t, p.y), out = {t: t, yc: yc, n: rows.length};
    if (p.agg === "sum" || p.agg === "count" || p.kind === "hbar" || p.kind === "donut") {
      var by = p.by || p.x, byc = colOf(t, by), acc = Object.create(null), order = [];
      rows.forEach(function (r) {
        var k = r[by] === undefined || r[by] === null ? "—" : String(r[by]);
        if (!(k in acc)) { acc[k] = 0; order.push(k); }
        acc[k] += p.agg === "count" || !p.y ? 1 : (+r[p.y] || 0);
      });
      out.labels = order.map(function (k) { return byc && byc.type === "status" ? (statusOf(t, k) || {label: k}).label : k; });
      out.tones = order.map(function (k) { return byc && byc.type === "status" ? (statusOf(t, k) || {}).tone : null; });
      out.values = order.map(function (k) { return acc[k]; });
      out.fmtc = p.agg === "count" || !p.y ? null : yc;
      if (p.kind === "hbar") { var idx = out.values.map(function (v, i) { return i; }).sort(function (a, b) { return out.values[b] - out.values[a]; }); ["labels", "tones", "values"].forEach(function (k) { out[k] = idx.map(function (i) { return out[k][i]; }); }); }
      return out;
    }
    out.labels = rows.map(function (r) { return r[p.x] === undefined ? "" : String(r[p.x]); });
    out.values = rows.map(function (r) { var v = r[p.y]; return v === null || v === undefined || v === "" ? null : +v; });
    out.target = p.target && colOf(t, p.target) ? rows.map(function (r) { var v = r[p.target]; return v === null || v === undefined || v === "" ? null : +v; }) : null;
    out.fmtc = yc;
    return out;
  }
  function monthTick(i, step) { return step >= 36 || i % 2 === 0; }
  function barChart(d, W, style, aria) {
    var H = 240, L = 48, B = 28, T0 = 8, all = d.values.concat(d.target || []).filter(function (x) { return x !== null; });
    var max = niceMax(Math.max.apply(null, all.concat([0]))), big = max >= 10000;
    var svg = s("svg", {viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": aria, "data-chart-style": style});
    function Y(v) { return H - B - (H - T0 - B) * v / max; }
    for (var g = 0; g <= 4; g++) {
      var yv = T0 + (H - T0 - B) * (1 - g / 4);
      svg.appendChild(s("line", {"class": g ? "grid-line" : "axis", x1: L, x2: W, y1: yv, y2: yv}));
      svg.appendChild(s("text", {x: L - 8, y: yv + 4, "text-anchor": "end", text: tick(max * g / 4, big)}));
    }
    var n = d.values.length || 1, step = (W - L) / n, bw = Math.min(28, step * 0.32), tg = d.target, show2 = function (v) { return v === null ? R.tx.noData : (d.fmtc ? num(v, d.fmtc) : fmtTick.format(v)); };
    if (style === "area") {
      var segs = [], seg = "", line = "", pen = false;
      d.values.forEach(function (v, i) {
        var cx = L + step * (i + .5);
        if (v === null) { if (seg) segs.push(seg); seg = ""; pen = false; return; }
        seg += (seg ? "L" : "M") + cx.toFixed(1) + " " + Y(v).toFixed(1);
        line += (pen ? "L" : "M") + cx.toFixed(1) + " " + Y(v).toFixed(1); pen = true;
        if (i === n - 1 || d.values[i + 1] === null) { segs.push(seg); seg = ""; }
      });
      segs.forEach(function (sg) {
        var xs = sg.match(/[ML]([\d.]+)/g).map(function (q) { return q.slice(1); });
        svg.appendChild(s("path", {"class": "area", d: sg + "L" + xs[xs.length - 1] + " " + (H - B) + "L" + xs[0] + " " + (H - B) + "Z"}));
      });
      if (tg) { var bl = ""; tg.forEach(function (b, i) { if (b === null) return; bl += (bl ? "L" : "M") + (L + step * i).toFixed(1) + " " + Y(b).toFixed(1) + "L" + (L + step * (i + 1)).toFixed(1) + " " + Y(b).toFixed(1); }); svg.appendChild(s("path", {"class": "target-line", d: bl})); }
      svg.appendChild(s("path", {"class": "line", d: line}));
    }
    d.values.forEach(function (v, i) {
      var cx = L + step * (i + .5), tv = tg ? tg[i] : null, hb = tv === null ? 0 : (H - T0 - B) * tv / max;
      var tip = s("title", {text: d.labels[i] + ": " + show2(v) + (tg ? " / " + show2(tv) : "")});
      if (style === "bars" && tg && tv !== null) svg.appendChild(s("rect", {"class": "bar muted", x: cx - bw - 1, y: H - B - hb, width: bw, height: hb}));
      if (v === null) svg.appendChild(s("text", {"class": "gap-label", x: cx, y: style === "bars" && tg ? H - B - hb - 6 : H - B - 6, "text-anchor": "middle", text: R.tx.noData}));
      else {
        var hv = (H - T0 - B) * v / max;
        if (style === "bars") svg.appendChild(s("rect", {"class": "bar", x: tg ? cx + 1 : cx - bw / 2, y: H - B - hv, width: bw, height: hv}, tip));
        else if (style === "bullet") svg.appendChild(s("rect", {"class": "bar", x: cx - bw * 0.45, y: H - B - hv, width: bw * 0.9, height: hv}, tip));
        else if (style === "lollipop") { svg.appendChild(s("line", {"class": "stem", x1: cx, x2: cx, y1: H - B, y2: H - B - hv})); svg.appendChild(s("circle", {"class": "dot big", cx: cx, cy: H - B - hv, r: 5}, tip)); }
        else svg.appendChild(s("circle", {"class": "dot", cx: cx, cy: Y(v), r: 3}, tip));
      }
      if (tg && tv !== null && (style === "bullet" || style === "lollipop")) svg.appendChild(s("line", {"class": "target", x1: cx - bw * 0.8, x2: cx + bw * 0.8, y1: Y(tv), y2: Y(tv)}));
      if (monthTick(i, step)) svg.appendChild(s("text", {x: cx, y: H - 8, "text-anchor": "middle", text: d.labels[i]}));
    });
    return h("div", {"class": "chart-scroll", "data-component": "chart"}, svg);
  }
  function lineChart(d, W, area, aria) {
    var vals = d.values.filter(function (x) { return x !== null; });
    if (!vals.length) vals = [0];
    var mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals), st = niceStep((mx - mn) / 3 || Math.abs(mx) / 3 || 1), lo = Math.floor(mn / st) * st, hi = lo + 4 * st;
    while (hi < mx) { st = niceStep(st * 1.01); lo = Math.floor(mn / st) * st; hi = lo + 4 * st; }
    var H = 220, L = 48, B = 28, T0 = 8, big = hi >= 10000;
    var svg = s("svg", {"data-component": "chart", viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": aria});
    for (var g = 0; g <= 4; g++) {
      var yv = T0 + (H - T0 - B) * (1 - g / 4);
      svg.appendChild(s("line", {"class": "grid-line", x1: L, x2: W, y1: yv, y2: yv}));
      svg.appendChild(s("text", {x: L - 8, y: yv + 4, "text-anchor": "end", text: tick(lo + (hi - lo) * g / 4, big)}));
    }
    var n = d.values.length || 1, step = (W - L) / n, path = "", pen = false, segs = [], seg = [];
    function pt(i) { return [L + step * (i + .5), T0 + (H - T0 - B) * (1 - (d.values[i] - lo) / ((hi - lo) || 1))]; }
    d.values.forEach(function (v, i) {
      if (v === null) { pen = false; if (seg.length) segs.push(seg); seg = []; svg.appendChild(s("text", {"class": "gap-label", x: L + step * (i + .5), y: H - B - 8, "text-anchor": "middle", text: R.tx.gap})); return; }
      var q = pt(i); path += (pen ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1); pen = true; seg.push(q);
    });
    if (seg.length) segs.push(seg);
    if (area) segs.forEach(function (sg) {
      svg.appendChild(s("path", {"class": "area", d: sg.map(function (q, i) { return (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1); }).join("") +
        "L" + sg[sg.length - 1][0].toFixed(1) + " " + (H - B) + "L" + sg[0][0].toFixed(1) + " " + (H - B) + "Z"}));
    });
    svg.appendChild(s("path", {"class": "line", d: path}));
    d.values.forEach(function (v, i) { if (v !== null) { var q = pt(i); svg.appendChild(s("circle", {"class": "dot", cx: q[0], cy: q[1], r: 3}, s("title", {text: d.labels[i] + ": " + (d.fmtc ? num(v, d.fmtc) : v)}))); } });
    d.labels.forEach(function (lb, i) { if (monthTick(i, step)) svg.appendChild(s("text", {x: L + step * (i + .5), y: H - 8, "text-anchor": "middle", text: lb})); });
    return svg;
  }
  function hbars(d, aria) {
    var top = Math.max.apply(null, d.values.concat([1]));
    return h("div", {"class": "ade-hbars", role: "list", "aria-label": aria}, d.labels.map(function (lb, i) {
      var v = d.values[i];
      return h("div", {"class": "hbar", role: "listitem"}, h("span", {text: lb}), h("div", {"class": "track", role: "img", "aria-label": lb + " " + (d.fmtc ? num(v, d.fmtc) : v)},
        h("div", {"class": "fill", style: "width:" + (v / top * 100).toFixed(1) + "%"})), h("span", {"class": "num", text: d.fmtc ? num(v, d.fmtc) : fmtTick.format(v)}));
    }));
  }
  var TONE_COLOR = {pending: "var(--ade-color-warning)", approved: "var(--ade-color-info)", ordered: "var(--ade-color-accent)", received: "var(--ade-color-success)", rejected: "var(--ade-color-danger)"};
  function donut(d, aria) {
    var total = d.values.reduce(function (a, v) { return a + (v || 0); }, 0) || 1, a0 = -Math.PI / 2, R0 = 70, r0 = 44;
    var svg = s("svg", {viewBox: "0 0 160 160", role: "img", "aria-label": aria, "class": "ade-donut"});
    var pal = function (i) { return d.tones && d.tones[i] && TONE_COLOR[d.tones[i]] ? TONE_COLOR[d.tones[i]] : "var(--ade-chart-" + (i % 5 + 1) + ")"; };
    d.values.forEach(function (v, i) {
      if (!v) return;
      var a1 = a0 + v / total * Math.PI * 2, large = a1 - a0 > Math.PI ? 1 : 0;
      if (v === total) a1 -= 0.0001;
      var P = function (r, a) { return (80 + r * Math.cos(a)).toFixed(2) + " " + (80 + r * Math.sin(a)).toFixed(2); };
      var path = s("path", {d: "M" + P(R0, a0) + "A" + R0 + " " + R0 + " 0 " + large + " 1 " + P(R0, a1) + "L" + P(r0, a1) + "A" + r0 + " " + r0 + " 0 " + large + " 0 " + P(r0, a0) + "Z"},
        s("title", {text: d.labels[i] + ": " + v}));
      path.style.fill = pal(i);
      svg.appendChild(path); a0 = a1;
    });
    svg.appendChild(s("text", {x: 80, y: 86, "text-anchor": "middle", "class": "ade-donut-total", text: d.fmtc ? num(total, d.fmtc) : fmtTick.format(total)}));
    return h("div", {"class": "ade-donut-wrap"}, svg, h("ul", {"class": "ade-donut-legend"}, d.labels.map(function (lb, i) {
      var sw = h("i"); sw.style.background = pal(i);
      return h("li", null, sw, h("span", {text: lb}), h("b", {text: d.fmtc ? num(d.values[i], d.fmtc) : fmtTick.format(d.values[i])}));
    })));
  }
  BLOCKS.chart = function (p, ctx, b) {
    var kind = p.kind || "bar", d = series(p), body = h("div", {"class": "card-body"});
    var legend = null;
    if (d && p.legend && (kind === "bar" || kind === "area" || kind === "line")) {
      var cs0 = kind === "bar" ? variant(ctx.wrap, "chart", "chart-style", ["bars", "bullet", "lollipop", "area"]) : "bars";
      legend = h("div", {"class": "legend legend-" + cs0}, h("span", null, h("i", {"class": "s1"}), h("span", E(ctx, "yLabel"), p.yLabel || (d.yc ? d.yc.label : p.y) || "")),
        d.target ? h("span", null, h("i", {"class": "s0"}), h("span", E(ctx, "targetLabel"), p.targetLabel || (colOf(d.t, p.target) || {}).label || "")) : null);
    }
    var card = h("section", {"class": "card chart"}, cardHead(ctx, b, p, legend), body);
    if (!d) { body.appendChild(h("p", {"class": "muted", text: ctx.tx.noTable})); return card; }
    if (!d.n || !d.values.some(function (v) { return v !== null; })) { // an empty chart says so instead of drawing nothing
      body.appendChild(h("div", {"class": "empty", role: "status"}, icon("inbox"), h("b", {text: R.doc.lang === "en" ? "No data yet" : "暂无数据"}),
        h("span", {text: R.doc.lang === "en" ? "The chart updates when records are added or imported." : "添加或导入记录后，图表会自动更新。"})));
      return card;
    }
    var aria = p.title || (d.t && d.t.name) || "chart";
    ctx.after(function () {
      if (!body.isConnected) return;
      if (kind === "hbar") body.appendChild(hbars(d, aria));
      else if (kind === "donut") body.appendChild(donut(d, aria));
      else if (kind === "line" || kind === "area") body.appendChild(lineChart(d, innerW(body), kind === "area" || variant(ctx.wrap, "chart", "chart-style", ["bars", "bullet", "lollipop", "area"]) === "area", aria));
      else body.appendChild(barChart(d, innerW(body), variant(ctx.wrap, "chart", "chart-style", ["bars", "bullet", "lollipop", "area"]), aria));
      if (p.dataTable && d.labels) {
        var tc = colOf(d.t, p.target);
        body.appendChild(h("details", {style: "margin-top:12px"}, h("summary", {"class": "muted", text: ctx.tx.viewTable}),
          h("div", {"class": "table-scroll"}, h("table", {"data-component": "table"}, h("caption", {"class": "sr-only", text: aria}),
            h("thead", null, h("tr", null, h("th", {scope: "col", text: (colOf(d.t, p.x) || {}).label || ""}), h("th", {scope: "col", "class": "num", text: p.yLabel || (d.yc || {}).label || ""}),
              d.target ? h("th", {scope: "col", "class": "num", text: p.targetLabel || (tc || {}).label || ""}) : null)),
            h("tbody", null, d.labels.map(function (lb, i) {
              return h("tr", null, h("td", {text: lb}), h("td", {"class": "num", text: d.values[i] === null ? ctx.tx.noData : num(d.values[i], d.yc)}),
                d.target ? h("td", {"class": "num", text: d.target[i] === null ? ctx.tx.noData : num(d.target[i], tc)}) : null);
            }))))));
      }
    });
    return card;
  };

  async function saveRecords(data) {
    if (!R.opts.saveRecords) return true;
    try {
      await R.opts.saveRecords(clone(data));
      return true;
    } catch (error) {
      toast(error.message);
      return false;
    }
  }

  function editRow(table, row, cols, block) {
    var en = R.doc.lang === "en";
    var dialog = h("dialog", {"class": "card card-body", "aria-label": en ? "Edit record" : "编辑记录"});
    var form = h("form", {"class": "ade-record-form"});
    var controls = cols.map(function (c) {
      var input = c.dc.type === "status" ? h("select", {"class": "input"}, (table.statuses || []).map(function (v) {
        return h("option", {value: v.key, text: v.label});
      })) : h("input", {"class": "input", maxlength: "1000", type: {bool: "checkbox", number: "number", date: "date", time: "time"}[c.dc.type] || "text"});
      if (input.type === "number") input.step = "any";
      if (input.type === "checkbox") input.checked = !!row[c.key];
      else input.value = row[c.key] == null ? "" : row[c.key];
      form.appendChild(h("label", {"class": "field"}, c.label, input));
      return input;
    });
    var index = table.rows.indexOf(row);
    async function finish(remove) {
      if (dialog.dataset.busy) return;
      dialog.dataset.busy = "1";
      if (R.opts.operation) {
        var values = Object.fromEntries(cols.map(function(c,i){ var input=controls[i]; return [c.key,input.type==="checkbox"?input.checked:input.value]; }));
        if (await R.opts.operation({op:remove?"delete":"update",block:block.id,record:row._record,values:remove?{}:values})) dialog.close();
        delete dialog.dataset.busy; return;
      }
      var data = clone(R.data), rows = data.tables[Object.keys(R.data.tables).find(function (k) { return R.data.tables[k] === table; })].rows;
      if (remove) rows.splice(index, 1);
      else cols.forEach(function (c, i) {
        var input = controls[i];
        rows[index][c.key] = input.type === "checkbox" ? input.checked : input.type === "number" && input.value ? Number(input.value) : input.value;
      });
      if (await saveRecords(data)) { R.data = data; dialog.close(); render(); }
      delete dialog.dataset.busy;
    }
    form.onsubmit = function (ev) { ev.preventDefault(); finish(false); };
    form.appendChild(h("div", {"class": "actions"}, h("button", {type: "submit", "class": "btn btn-primary", text: en ? "Save" : "保存"}),
      h("button", {type: "button", "class": "btn", text: en ? "Delete" : "删除", onclick: function () {
        if (root.confirm(en ? "Delete this record?" : "删除这条记录？")) finish(true);
      }}), h("button", {type: "button", "class": "btn", text: en ? "Cancel" : "取消", onclick: function () { dialog.close(); }})));
    dialog.addEventListener("close", function () { dialog.remove(); });
    dialog.appendChild(form); doc.body.appendChild(dialog); dialog.showModal();
  }

  // ---------------------------------------------------------------- table (search, filter, sort, pages, selection)
  // ---------------------------------------------------------------- workflow: design · in-browser simulation · server runs
  // The same rules as deployment/business.graph(): one start, no cycles, all steps connected; an ordinary step has at
  // most two exits (a two-way choice), a condition 2–4, a parallel split 2–6; a merge waits for every incoming branch.
  var WF_KINDS = {task: ["任务", "Task"], human: ["人工", "Person"], agent: ["Agent", "Agent"], approval: ["审批", "Approval"],
                  condition: ["条件", "Condition"], parallel: ["并行", "Parallel"], merge: ["合并", "Merge"], start: ["开始", "Start"], end: ["结束", "End"]};
  var WF_MAX = {parallel: 6, condition: 4}, WF_AUTO = {parallel: 1, merge: 1, end: 1};
  function wfGraph(p) {
    var nodes = new Map(), order = [], en = R.doc.lang === "en";
    function add(name, decl) {
      if (!nodes.has(name)) { nodes.set(name, {name: name, kind: "task", out: [], ins: [], decl: false}); order.push(name); }
      var n = nodes.get(name);
      if (decl) Object.assign(n, {kind: decl.kind || "task", assignee: decl.assignee || "", roles: decl.roles || [], decl: true});
      return n;
    }
    function fail(zh, eng) { return {error: en ? eng : zh}; }
    for (var i = 0; i < (p.nodes || []).length; i++) {
      var d = p.nodes[i], nm = String(d.name || "").trim();
      if (!nm || (nodes.has(nm) && nodes.get(nm).decl)) return fail("每个步骤需要唯一的名称。", "Each step needs a unique name.");
      add(nm, d);
    }
    for (var j = 0; j < (p.edges || []).length; j++) {
      var e = p.edges[j], a = String(e.from || "").trim(), b = String(e.to || "").trim();
      if (!a || !b || a === b) return fail("每条连线要连接两个不同的步骤。", "Each connection joins two different steps.");
      var A = add(a), Bn = add(b);
      if (A.out.some(function (o) { return o.to === b; })) return fail("重复的连线：" + a + " → " + b, "Duplicate connection " + a + " → " + b);
      A.out.push({to: b, label: String(e.label || "").trim()}); Bn.ins.push(a);
    }
    if (!nodes.size) return fail("添加至少一个步骤。", "Add at least one step.");
    var bad = null;
    nodes.forEach(function (n) {
      if (bad) return;
      var max = WF_MAX[n.kind] || 2;
      if (n.out.length > max) bad = fail("步骤“" + n.name + "”最多 " + max + " 个去向。", "Step " + n.name + ": at most " + max + " exits.");
      else if ((n.kind === "condition" || n.kind === "parallel") && n.out.length < 2) bad = fail("“" + n.name + "”需要至少两个去向。", n.name + " needs at least two exits.");
      else if (n.kind === "end" && n.out.length) bad = fail("结束步骤“" + n.name + "”不能再连到其他步骤。", "End step " + n.name + " has no exit.");
      else if (n.kind === "start" && n.ins.length) bad = fail("开始步骤“" + n.name + "”之前不能有步骤。", "Nothing may lead into start step " + n.name + ".");
      else if (n.kind === "merge" && n.ins.length < 2) bad = fail("合并步骤“" + n.name + "”需要至少两条进入的分支。", "Merge step " + n.name + " joins at least two branches.");
    });
    if (bad) return bad;
    var starts = order.filter(function (k) { return !nodes.get(k).ins.length; });
    if (starts.length !== 1) return fail("需要恰好一个开始步骤（没有连线进入的步骤）。", "A workflow needs exactly one start step.");
    var indeg = {}, topo = [], q = [starts[0]];
    nodes.forEach(function (n) { indeg[n.name] = n.ins.length; });
    while (q.length) { var k = q.shift(); topo.push(k); nodes.get(k).out.forEach(function (o) { if (--indeg[o.to] === 0) q.push(o.to); }); }
    if (topo.length !== nodes.size) return fail("步骤之间有循环或未连通的部分。", "The workflow has a cycle or a disconnected part.");
    return {start: starts[0], nodes: nodes, topo: topo};
  }
  // Left-to-right layers (longest path), ordered to keep connected steps level; no wrapping into rows.
  var WF = {w: 156, h: 58, gx: 68, gy: 26, pad: 16};
  function wfLayout(g) {
    var depth = {}, layers = [];
    g.topo.forEach(function (k) {
      var n = g.nodes.get(k);
      depth[k] = n.ins.length ? Math.max.apply(null, n.ins.map(function (a) { return depth[a] + 1; })) : 0;
      (layers[depth[k]] || (layers[depth[k]] = [])).push(n);
    });
    var pos = {};
    layers.forEach(function (layer, d) {
      if (d) layer.sort(function (a, b) { // barycentre of predecessors keeps branches next to where they start
        function bc(n) { return n.ins.reduce(function (s, x) { return s + pos[x].row; }, 0) / n.ins.length; }
        return bc(a) - bc(b);
      });
      layer.forEach(function (n, i) { pos[n.name] = {row: i, layer: d}; });
    });
    var rows = Math.max.apply(null, layers.map(function (l) { return l.length; }));
    var H = WF.pad * 2 + rows * WF.h + (rows - 1) * WF.gy;
    layers.forEach(function (layer, d) {
      var top = (H - (layer.length * WF.h + (layer.length - 1) * WF.gy)) / 2;
      layer.forEach(function (n, i) { n.x = WF.pad + d * (WF.w + WF.gx); n.y = top + i * (WF.h + WF.gy); n.layer = d; });
    });
    return {w: WF.pad * 2 + layers.length * WF.w + (layers.length - 1) * WF.gx, h: H, layers: layers};
  }
  function wfSvg(g, lay, block, active, done, whose) {
    var en = R.doc.lang === "en", mid = block.id + "-arrow";
    var svg = s("svg", {"class": "ade-flow-map", viewBox: "0 0 " + lay.w + " " + lay.h, width: lay.w, height: lay.h, role: "img",
      "aria-label": g.topo.map(function (k) { var n = g.nodes.get(k); return n.name + (n.out.length ? " → " + n.out.map(function (o) { return o.to + (o.label ? "（" + o.label + "）" : ""); }).join("、") : ""); }).join("；")});
    svg.appendChild(s("defs", null, s("marker", {id: mid, viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse"},
      s("path", {d: "M0 0 L10 5 L0 10 z", "class": "wf-arrow"}))));
    var labels = [];
    g.topo.forEach(function (k) {
      var n = g.nodes.get(k);
      n.out.forEach(function (o, i) {
        var t = g.nodes.get(o.to), fan = (i - (n.out.length - 1) / 2) * 12, fin = (t.ins.indexOf(n.name) - (t.ins.length - 1) / 2) * 10;
        var x1 = n.x + WF.w, y1 = n.y + WF.h / 2 + fan, x2 = t.x - 2, y2 = t.y + WF.h / 2 + fin, d;
        // an edge that skips layers detours around the steps in between instead of crossing them
        var between = []; for (var L = n.layer + 1; L < t.layer; L++) between = between.concat(lay.layers[L]);
        var hit = between.filter(function (m) { var yy = y1 + (y2 - y1) * ((m.x + WF.w / 2) - x1) / (x2 - x1); return yy > m.y - 6 && yy < m.y + WF.h + 6; });
        if (hit.length) {
          var top = Math.min.apply(null, between.map(function (m) { return m.y; })) - WF.gy / 2, bot = Math.max.apply(null, between.map(function (m) { return m.y + WF.h; })) + WF.gy / 2;
          var yd = Math.abs(top - y1) <= Math.abs(bot - y1) ? Math.max(4, top) : Math.min(lay.h - 4, bot);
          d = "M" + x1 + " " + y1 + " C" + (x1 + 46) + " " + y1 + " " + (x1 + 46) + " " + yd + " " + (x1 + WF.gx) + " " + yd + " L" + (x2 - WF.gx) + " " + yd +
              " C" + (x2 - 46) + " " + yd + " " + (x2 - 46) + " " + y2 + " " + x2 + " " + y2;
          if (o.label) labels.push({x: x1 + WF.gx + 30, y: yd - 6, text: o.label});
        } else {
          var m = (x1 + x2) / 2;
          d = "M" + x1 + " " + y1 + " C" + m + " " + y1 + " " + m + " " + y2 + " " + x2 + " " + y2;
          if (o.label) labels.push({x: m, y: (y1 + y2) / 2 - 6, text: o.label});
        }
        svg.appendChild(s("path", {d: d, "class": "wf-edge" + (done && done[n.name] && (active[o.to] || done[o.to]) ? " walked" : ""), "marker-end": "url(#" + mid + ")"}));
      });
    });
    labels.forEach(function (l) { svg.appendChild(s("text", {x: l.x, y: l.y, "class": "edge-label", text: l.text.length > 14 ? l.text.slice(0, 13) + "…" : l.text})); });
    g.topo.forEach(function (k) {
      var n = g.nodes.get(k), kind = WF_KINDS[n.kind] ? n.kind : "task", kl = WF_KINDS[kind][en ? 1 : 0];
      var cls = "wf-node kind-" + kind + (active && active[n.name] ? " current" : "") + (done && done[n.name] ? " done" : "");
      var r = kind === "start" || kind === "end" ? WF.h / 2 : kind === "condition" ? 4 : 10;
      var grp = s("g", {"data-node": n.name, "data-kind": kind, "class": cls}, s("title", {text: kl + " · " + n.name + (n.assignee ? " · " + n.assignee : "") + (n.roles && n.roles.length ? " · " + whose(n) : "")}),
        s("rect", {x: n.x, y: n.y, width: WF.w, height: WF.h, rx: r}),
        kind === "approval" ? s("rect", {x: n.x + 3, y: n.y + 3, width: WF.w - 6, height: WF.h - 6, rx: r - 2, "class": "wf-inner"}) : null,
        kind === "agent" ? s("rect", {x: n.x, y: n.y, width: 5, height: WF.h, rx: 2, "class": "wf-stripe"}) : null,
        s("text", {x: n.x + 14, y: n.y + 18, "class": "wf-kind", text: clipW(kl + (n.roles && n.roles.length ? " · " + whose({roles: n.roles.slice(0, 1)}) + (n.roles.length > 1 ? " +" + (n.roles.length - 1) : "") : ""), 24)}),
        s("text", {x: n.x + 14, y: n.y + 36, "class": "wf-name", text: clipW(n.name, 19)}),
        n.assignee ? s("text", {x: n.x + 14, y: n.y + 50, "class": "wf-who", text: clipW(n.assignee, 24)}) : null);
      svg.appendChild(grp);
    });
    return svg;
  }
  // Simulation engine (builder try mode only), the same steps as operations.workflow on the server.
  function wfFinish(st, g, name, to) {
    var n = g.nodes.get(name), targets = n.kind === "parallel" || n.out.length <= 1 ? n.out.map(function (o) { return o.to; }) : [to];
    st.active = st.active.filter(function (x) { return x !== name; });
    st.done[name] = 1;
    targets.forEach(function (t) {
      var tn = g.nodes.get(t);
      if (tn.kind === "merge") {
        var got = (st.arrived[t] = (st.arrived[t] || []).concat([name]));
        if (!tn.ins.every(function (x) { return got.indexOf(x) >= 0; })) return;
        delete st.arrived[t];
      }
      if (st.active.indexOf(t) < 0) st.active.push(t);
    });
    for (var guard = 0; guard < g.nodes.size * 2; guard++) {
      var auto = st.active.filter(function (x) { return WF_AUTO[g.nodes.get(x).kind]; })[0];
      if (!auto) break;
      wfFinish(st, g, auto, null);
    }
    if (!st.active.length) st.status = "done";
  }
  function clipW(s, max) { // cut to about `max` half-width characters (CJK counts double) so text stays inside its box
    var w = 0, out = "";
    for (var i = 0; i < s.length; i++) { w += /[\u2E80-\uFFEF]/.test(s[i]) ? 2 : 1; if (w > max) return out.replace(/\s+$/, "") + "…"; out += s[i]; }
    return out;
  }
  function mayAct(n) { return !R.role || !(n.roles || []).length || n.roles.indexOf(R.role) >= 0; }
  BLOCKS.workflow = function (p, ctx, block) {
    var en = R.doc.lang === "en", app = !!R.opts.operation && Array.isArray(p._runs);
    var mode = ctx.edit ? (en ? "Design" : "设计") : app ? (en ? "Saved on the server" : "运行记录 · 服务器保存") : (en ? "Simulation · not saved, no Agent is called" : "模拟 · 不保存，不调用 Agent");
    var card = h("section", {"class": "card card-body ade-flow"}, h("div", {"class": "card-head"}, T_(ctx, "h2", null, "title", p.title, ctx.tx.ph.title),
      h("span", {"class": "badge " + (app ? "approved" : ctx.edit ? "neutral" : "pending"), text: mode})));
    var g = wfGraph(p);
    function whose(n) { return (n.roles || []).map(function (id) { var r = roleOf(id); return (p._roleNames || {})[id] || (r ? r.name : id); }).join(" / "); }
    if (g.error) { card.appendChild(h("p", {"class": "ade-flow-error", role: "status"}, icon("warning"), g.error)); return card; }
    var lay = wfLayout(g), st = rt(block.id + ":wf", {zoom: 0, sel: null, runs: [], n: 0});
    var runs = app ? p._runs : st.runs, run = runs.filter(function (r) { return r.id === st.sel; })[0] || runs[0] || null;
    var active = {}, done = {};
    if (run && run.status === "running") run.active.forEach(function (x) { active[x] = 1; });
    if (run) (run.history || []).forEach(function (e) { if (e.node && e.action !== "start") done[e.node] = 1; });
    if (run && !app) done = Object.assign({}, run.done);
    var svg = wfSvg(g, lay, block, active, done, whose), scroll = h("div", {"class": "ade-flow-scroll", tabindex: "0", "aria-label": p.title || (en ? "Workflow" : "工作流")}, svg);
    function zoom(z) { st.zoom = Math.max(0.4, Math.min(2, z)); svg.setAttribute("width", Math.round(lay.w * st.zoom)); svg.setAttribute("height", Math.round(lay.h * st.zoom)); }
    var first = !st.zoom;
    zoom(st.zoom || 1);
    // first view: the whole flow fits the card (down to 75 %, then it scrolls); afterwards the reader's zoom is kept
    if (first) ctx.after(function () { var w = scroll.clientWidth - 4; if (w > 0) zoom(lay.w > w ? Math.max(0.75, w / lay.w) : 1); });
    var kinds = {}; g.nodes.forEach(function (n) { kinds[n.kind] = 1; });
    card.appendChild(h("div", {"class": "ade-flow-tools"},
      h("div", {"class": "ade-flow-legend"}, Object.keys(WF_KINDS).filter(function (k) { return kinds[k]; }).map(function (k) { return h("span", {"class": "wf-key kind-" + k, text: WF_KINDS[k][en ? 1 : 0]}); })),
      h("div", {"class": "actions"},
        h("button", {"class": "btn btn-icon", type: "button", "aria-label": en ? "Zoom out" : "缩小", onclick: function () { zoom(st.zoom - 0.2); }, text: "−"}),
        h("button", {"class": "btn", type: "button", onclick: function () { zoom(Math.min(1, (scroll.clientWidth - 4) / lay.w)); }, text: en ? "Fit" : "适合宽度"}),
        h("button", {"class": "btn btn-icon", type: "button", "aria-label": en ? "Zoom in" : "放大", onclick: function () { zoom(st.zoom + 0.2); }, text: "+"}))));
    card.appendChild(scroll);
    if (ctx.edit) return card;
    // ---- items moving through the workflow
    var canStart = app ? p._canStart : mayAct(g.nodes.get(g.start));
    var input = h("input", {"class": "input", maxlength: "120", placeholder: en ? "New item, e.g. Report Q4" : "新事项名称，例如：第四季度报告", "aria-label": en ? "New item" : "新事项"});
    function act(op, values) {
      if (app) return R.opts.operation({op: op, block: block.id, values: values});
      if (op === "wf-start") {
        var item = {id: ++st.n, title: values.title, status: "running", active: [g.start], arrived: {}, done: {}, history: [{node: g.start, action: "start"}]};
        if (g.nodes.get(g.start).kind === "start" && g.nodes.get(g.start).out.length <= 1) wfFinish(item, g, g.start, null);
        else { for (var k = 0; k < 4; k++) { var a = item.active.filter(function (x) { return WF_AUTO[g.nodes.get(x).kind]; })[0]; if (!a) break; wfFinish(item, g, a, null); } }
        st.runs.unshift(item); st.sel = item.id;
      } else {
        var r0 = st.runs.filter(function (r) { return r.id === values.run; })[0];
        wfFinish(r0, g, values.node, values.to);
        r0.history.unshift({node: values.node, action: values.decision || "complete", to: values.to ? [values.to] : []});
      }
      render();
      return Promise.resolve(true);
    }
    var panel = h("div", {"class": "ade-flow-runs"});
    if (canStart) panel.appendChild(h("form", {"class": "toolbar", onsubmit: function (e) { e.preventDefault(); var v = input.value.trim(); if (v) act("wf-start", {title: v}).then(function (ok) { if (ok) input.value = ""; }); }},
      input, h("button", {"class": "btn btn-primary", type: "submit", text: en ? "Start" : "发起"})));
    if (!runs.length) panel.appendChild(h("p", {"class": "muted", text: en ? "No items yet." : "还没有事项。"}));
    else {
      var pick = h("select", {"class": "input", "aria-label": en ? "Item" : "事项", onchange: function () { st.sel = Number(pick.value); render(); }}, runs.map(function (r) {
        return h("option", {value: String(r.id), selected: run && r.id === run.id, text: r.title + " · " + (r.status === "done" ? (en ? "finished" : "已结束") : (en ? "at " : "进行中：") + r.active.join("、"))});
      }));
      panel.appendChild(h("div", {"class": "toolbar"}, pick));
      if (run && run.status === "running") run.active.forEach(function (name) {
        var n = g.nodes.get(name), can = app ? (p._can || []).indexOf(name) >= 0 : mayAct(n), row = h("div", {"class": "ade-flow-step"},
          h("b", {text: name}), h("span", {"class": "muted", text: " · " + WF_KINDS[n.kind][en ? 1 : 0] + (n.assignee ? " · " + n.assignee : "")}));
        if (!can) row.appendChild(h("span", {"class": "muted", text: en ? " · waiting for " + (whose(n) || "another role") : " · 等待 " + (whose(n) || "其他角色") + " 处理"}));
        else if (n.out.length > 1 && n.kind !== "parallel") n.out.forEach(function (o) {
          var reject = /驳回|拒绝|退回|reject|decline|no\b/i.test(o.label || o.to);
          row.appendChild(h("button", {"class": "btn" + (reject ? "" : " btn-primary"), type: "button", text: (o.label || o.to) + " → " + o.to,
            onclick: function () { act("wf-step", {run: run.id, node: name, to: o.to, decision: n.kind === "approval" ? (reject ? "reject" : "approve") : undefined}); }}));
        });
        else row.appendChild(h("button", {"class": "btn btn-primary", type: "button",
          text: n.kind === "agent" ? (en ? "Record Agent result (manual)" : "记录 Agent 结果（人工）") : (en ? "Complete" : "完成此步"),
          onclick: function () { act("wf-step", {run: run.id, node: name}); }}));
        if (n.kind === "agent") row.appendChild(h("small", {"class": "muted", text: en ? " No Agent connector is authorized; a person records the result." : " 未授权 Agent 连接器，由人工记录结果。"}));
        panel.appendChild(row);
      });
      if (run && (run.history || []).length && app) panel.appendChild(h("details", null, h("summary", {"class": "muted", text: en ? "History" : "处理记录"}),
        h("ul", {"class": "list"}, run.history.map(function (e) { return h("li", {"class": "muted", text: (e.at || "").replace("T", " ").slice(0, 16) + " · " + e.by + " · " + e.node + " · " + e.action}); }))));
    }
    card.appendChild(panel);
    return card;
  };
  BLOCKS.matches = function (p, ctx) {
    var table = tbl(p.source), rows = table ? table.rows : [], en = R.doc.lang === "en";
    var card = h("section", {"class": "card card-body"}, T_(ctx, "h2", null, "title", p.title));
    card.appendChild(h("p", {"class": "muted", text: en ? "Declared capabilities · design preview" : "声明式能力匹配 · 设计预览"}));
    function tags(value) { return String(value || "").toLowerCase().split(/[,，\s]+/).filter(Boolean); }
    rows.filter(function (r) { return tags(r.needs).length; }).forEach(function (r) {
      var needs = tags(r.needs);
      var partners = rows.filter(function (other) {
        return other !== r && (!r.protocol || String(other.protocol).toLowerCase() === String(r.protocol).toLowerCase()) &&
          needs.every(function (k) { return tags(other.offers).includes(k); });
      });
      card.appendChild(h("p", {"class": "ade-match"}, h("b", {text: r.name}), " → ",
        partners.length ? partners.map(function (v) { return v.name; }).join(", ") : (en ? "No match" : "无匹配"),
        h("small", {"class": "muted", text: " · " + needs.join(", ")})));
    });
    return card;
  };
  BLOCKS.table = function (p, ctx, b) {
    var t = tbl(p.source), wrap = h("div", {"class": "records"}), card = h("section", {"class": "card", "aria-label": p.title || (t ? t.name : "")});
    wrap.appendChild(card);
    if (!t) { card.appendChild(h("div", {"class": "card-body muted", text: ctx.tx.noTable})); return wrap; }
    var cols = (p.columns || []).filter(canSee).map(function (c) { var dc = colOf(t, c.key); return dc ? {key: c.key, dc: dc, label: c.label || dc.label, emphasis: !!c.emphasis, sub: c.sub ? colOf(t, c.sub) : null} : null; }).filter(Boolean);
    if (!cols.length && !(p.columns || []).length) cols = t.columns.slice(0, 6).map(function (dc) { return {key: dc.key, dc: dc, label: dc.label}; });
    if (!cols.length) { card.appendChild(h("div", {"class": "card-body muted", text: ctx.tx.noCols})); return wrap; }
    var statusCol = t.columns.filter(function (c) { return c.type === "status"; })[0], dateCol = cols.filter(function (c) { return c.dc.type === "date"; })[0];
    var st = rt(b.id, {query: "", status: "all", sort: {key: dateCol ? dateCol.key : null, dir: "desc"}, page: 1, selected: {}, focus: null});
    var per = p.pageSize || 10, idKey = cols[0].key;
    function rows() {
      var q = st.query.trim().toLowerCase();
      var me = p.ownRows && roleUser();
      var out = (R.data.tables[p.source].rows || []).filter(function (r) {
        if (me && String(r[p.ownRows] === undefined ? "" : r[p.ownRows]) !== me) return false; // each person sees only their own rows
        if (st.status !== "all" && statusCol && r[statusCol.key] !== st.status) return false;
        return !q || cols.some(function (c) { return show(r[c.key], c.dc, t).toLowerCase().indexOf(q) >= 0; });
      });
      if (st.sort.key) { var k = st.sort.key, dir = st.sort.dir === "asc" ? 1 : -1; out.sort(function (a, b2) { return (a[k] > b2[k] ? 1 : a[k] < b2[k] ? -1 : 0) * dir; }); }
      return out;
    }
    function sortBtn(c, asTh, i) {
      var active = st.sort.key === c.key;
      return h("button", {type: "button", "data-sort": c.key, "aria-pressed": asTh ? null : String(active), "class": asTh ? null : "chip", onclick: function () {
        st.sort = {key: c.key, dir: active && st.sort.dir === "asc" ? "desc" : "asc"}; draw();
      }}, h("span", E(ctx, asTh ? "columns." + i + ".label" : null), c.label), icon(active ? (st.sort.dir === "asc" ? "up" : "down") : "sort"));
    }
    function cb(r) { var id = String(r[idKey]); return h("input", {type: "checkbox", "aria-label": fmt(ctx.tx.selectRow, {id: id}), checked: !!st.selected[id], onchange: function (e) { st.selected[id] = e.target.checked; draw(); }}); }
    function cell(r, c) {
      if (c.dc.type === "status") return h("td", null, badge(t, r[c.key]));
      if (c.dc.type === "number") return h("td", {"class": "num" + (c === cols[cols.length - 1] ? " total" : ""), text: show(r[c.key], c.dc, t)});
      if (c.emphasis) return h("td", null, h("b", {text: show(r[c.key], c.dc, t)}));
      return h("td", null, show(r[c.key], c.dc, t), c.sub ? h("div", {"class": "sub", text: show(r[c.sub.key], c.sub, t)}) : null);
    }
    // A table that does not fit its block is shown as cards instead of scrolling sideways (no horizontal scrolling on
    // any device, §3.5; found by the 08.2b audit). Decided again at every render, so a wider block gets the table back.
    var fitCards = false;
    function fits() { var sc = card.querySelector(".table-scroll"); return !sc || sc.scrollWidth <= sc.clientWidth + 1; }
    function refit() { if (!fitCards && card.isConnected && !fits()) { fitCards = true; draw(); } }
    function draw() {
      clear(card);
      var old = wrap.querySelector(".detail"); if (old) old.remove();
      var layout = fitCards ? "cards" : variant(ctx.wrap, "table", "table-layout", ["standard", "grid", "cards", "split", "grouped"]);
      wrap.setAttribute("data-table-layout", layout);
      if (fitCards) wrap.setAttribute("data-fit", "cards"); else wrap.removeAttribute("data-fit");
      if (p.title || ctx.edit) card.appendChild(h("div", {"class": "card-head"}, T_(ctx, "h2", null, "title", p.title, ctx.tx.ph.title)));
      var all = rows();
      if (layout === "grouped" && statusCol) { var order = (t.statuses || []).map(function (x) { return x.key; }); all.sort(function (a, b2) { return order.indexOf(a[statusCol.key]) - order.indexOf(b2[statusCol.key]); }); }
      var pages = Math.max(1, Math.ceil(all.length / per));
      if (st.page > pages) st.page = pages;
      var pageRows = all.slice((st.page - 1) * per, st.page * per);
      var nSel = Object.keys(st.selected).filter(function (k) { return st.selected[k]; }).length;
      if (nSel && p.selectable) {
        card.appendChild(h("div", {"class": "toolbar batchbar", role: "region", "aria-label": ctx.tx.batch}, h("b", {text: fmt(ctx.tx.selected, {n: nSel})}), h("span", {"class": "spacer"}),
          p.batchLabel ? h("button", {"class": "btn", type: "button", onclick: async function () { if (R.opts.operation && !await R.opts.operation({op:"action",block:b.id,handler:b.id+".batch",values:{records:t.rows.filter(function(r){return st.selected[String(r[idKey])];}).map(function(r){return r._record;})}})) return; st.selected = {}; if (!R.opts.operation) toast(p.batchMessage || p.batchLabel); render(); }}, icon("check"), h("span", E(ctx, "batchLabel"), p.batchLabel)) : null,
          h("button", {"class": "btn", type: "button", onclick: function () { st.selected = {}; draw(); }}, ctx.tx.cancel)));
      } else if (p.search || (p.filter && statusCol)) {
        var qid = b.id + "-q";
        card.appendChild(h("div", {"class": "toolbar"},
          p.search ? h("div", {"class": "search"}, icon("search"), h("label", {"class": "sr-only", "for": qid, text: p.searchPlaceholder || ctx.tx.search}),
            h("input", {"class": "input", id: qid, type: "search", placeholder: p.searchPlaceholder || ctx.tx.search, value: st.query, tabindex: ctx.edit ? "-1" : null,
              oninput: function (e) { st.query = e.target.value; st.page = 1; draw(); var q = doc.getElementById(qid); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } }})) : h("span"),
          p.filter && statusCol ? h("div", {"class": "chips", role: "group", "aria-label": ctx.tx.filter}, [{key: "all", label: ctx.tx.all}].concat(t.statuses || []).map(function (x) {
            return h("button", {"class": "chip", type: "button", "aria-pressed": String(st.status === x.key), "data-status": x.key, onclick: function () { st.status = x.key; st.page = 1; draw(); }}, x.label);
          })) : null));
      }
      if (p.editable && canEdit(p) && R.opts.importRecords) {
        card.appendChild(h("label",{"class":"toolbar ade-import"}, icon("upload"), R.doc.lang==="en"?"Import Excel or CSV":"导入 Excel / CSV",
          h("input",{type:"file",accept:".xlsx,.csv,text/csv",onchange:function(ev){ if(ev.target.files[0]) R.opts.importRecords(b.id,ev.target.files[0]); ev.target.value=""; }})));
      }
      if (!all.length) {
        var none = !(R.data.tables[p.source].rows || []).length; // nothing stored yet, as opposed to nothing matching a search
        var own = p.emptyText && p.emptyText !== ctx.tx.empty ? p.emptyText : ""; // older designs stored the no-match text as their default
        card.appendChild(h("div", {"class": "empty", role: "status"}, icon("inbox"),
          none ? h("b", E(ctx, "emptyText"), own || (R.doc.lang === "en" ? "No records yet" : "暂无记录"))
               : h("b", {text: ctx.tx.empty}),
          none ? null : h("span", {text: ctx.tx.tryAnother}),
          none ? null : h("button", {"class": "btn btn-ghost", type: "button", onclick: function () { st.query = ""; st.status = "all"; draw(); }}, ctx.tx.clear)));
        return;
      }
      if (layout === "cards") {
        // the first column already heads the card; title and details use the others (no name shown twice)
        var title = cols.filter(function (c, i) { return i > 0 && !c.emphasis && c.dc.type === "text"; })[0], nums = cols.filter(function (c) { return c.dc.type === "number"; });
        var meta = cols.filter(function (c, i) { return i > 0 && c !== title && !c.emphasis && (c.dc.type === "text" || c.dc.type === "date"); });
        card.appendChild(h("div", {"class": "sortbar", role: "group", "aria-label": ctx.tx.sort}, cols.filter(function (c) { return c.dc.type !== "status"; }).map(function (c) { return sortBtn(c, false); })));
        card.appendChild(h("div", {"data-component": "table", "class": "rowcards"}, h("ul", {"class": "row-group", "aria-label": p.title || t.name}, pageRows.map(function (r) {
          return h("li", {"class": "rowcard" + (st.selected[String(r[idKey])] ? " selected" : "")},
            h("div", {"class": "rowcard-top"}, p.selectable ? cb(r) : null, h("b", {text: show(r[idKey], cols[0].dc, t)}), statusCol ? badge(t, r[statusCol.key]) : null),
            title ? h("div", {"class": "rowcard-title", text: show(r[title.key], title.dc, t)}) : null,
            meta.length ? h("div", {"class": "muted", text: meta.map(function (c) { return show(r[c.key], c.dc, t); }).join(" · ")}) : null,
            nums.length ? h("div", {"class": "rowcard-foot"}, nums.length > 1 ? h("span", {"class": "muted", text: nums[0].label + " " + show(r[nums[0].key], nums[0].dc, t)}) : h("span"),
              h("b", {"class": "total", text: show(r[nums[nums.length - 1].key], nums[nums.length - 1].dc, t)})) : null);
        }))));
      } else {
        var shown = layout === "split" ? cols.filter(function (c, i) { return i === 0 || c.dc.type === "status" || c === cols.filter(function (x) { return !x.emphasis && x.dc.type === "text"; })[0] || c === cols.filter(function (x) { return x.dc.type === "number"; }).slice(-1)[0]; }) : cols;
        var groups = [];
        pageRows.forEach(function (r) {
          var g = layout === "grouped" && statusCol ? r[statusCol.key] : "all";
          if (!groups.length || groups[groups.length - 1].key !== g) groups.push({key: g, rows: []});
          groups[groups.length - 1].rows.push(r);
        });
        var allOn = pageRows.every(function (r) { return st.selected[String(r[idKey])]; });
        var table = h("table", {"class": layout === "grid" ? "tbl-grid" : null, "data-component": "table"},
          h("caption", {"class": "sr-only", text: (p.title || t.name) + " · " + fmt(ctx.tx.items, {n: all.length})}),
          h("thead", null, h("tr", null, p.selectable ? h("th", {"class": "check", scope: "col"}, h("input", {type: "checkbox", "aria-label": ctx.tx.selectAll, checked: allOn,
            onchange: function (e) { pageRows.forEach(function (r) { st.selected[String(r[idKey])] = e.target.checked; }); draw(); }})) : null,
            shown.map(function (c) {
              var active = st.sort.key === c.key, i = cols.indexOf(c);
              return h("th", {scope: "col", "class": c.dc.type === "number" ? "num" : null, "aria-sort": active ? (st.sort.dir === "asc" ? "ascending" : "descending") : "none"}, sortBtn(c, true, i));
            }))),
          groups.map(function (g) {
            return h("tbody", {"class": "row-group"}, layout === "grouped" && statusCol ? h("tr", {"class": "group-row"}, h("th", {colspan: String(shown.length + (p.selectable ? 1 : 0)), scope: "rowgroup"},
              badge(t, g.key), h("span", {"class": "muted", text: fmt(ctx.tx.items, {n: all.filter(function (r) { return r[statusCol.key] === g.key; }).length})}))) : null,
              g.rows.map(function (r) {
                var id = String(r[idKey]);
                return h("tr", {"aria-selected": p.selectable ? String(!!st.selected[id]) : null, "class": st.focus === id ? "focused" : null},
                  p.selectable ? h("td", {"class": "check"}, cb(r)) : null, shown.map(function (c) {
                    if (layout === "split" && c.dc.type === "text" && !c.emphasis) return h("td", null, h("button", {type: "button", "class": "linklike", "aria-pressed": String(st.focus === id), onclick: function () { st.focus = id; draw(); }}, show(r[c.key], c.dc, t)));
                    return cell(r, c);
                  }));
              }));
          }));
        card.appendChild(h("div", {"class": "table-scroll"}, table));
      }
      card.appendChild(h("div", {"class": "pager"},
        h("span", {"aria-live": "polite", text: fmt(ctx.tx.showing, {a: (st.page - 1) * per + 1, b: Math.min(st.page * per, all.length), n: all.length})}),
        h("div", {"class": "actions"},
          h("button", {"class": "btn btn-icon", type: "button", "aria-label": ctx.tx.prev, disabled: st.page <= 1, onclick: function () { st.page--; draw(); }}, icon("left")),
          h("span", {style: "align-self:center", text: fmt(ctx.tx.page, {p: st.page, n: pages})}),
          h("button", {"class": "btn btn-icon", type: "button", "aria-label": ctx.tx.next, disabled: st.page >= pages, onclick: function () { st.page++; draw(); }}, icon("right")))));
      if (p.editable && canEdit(p) && !ctx.edit && pageRows.length) {
        var pick = h("select", {"class": "input", "aria-label": R.doc.lang === "en" ? "Record" : "记录"}, pageRows.map(function (row, i) {
          return h("option", {value: String(i), text: String(row[idKey] || (i + 1))});
        }));
        card.appendChild(h("div", {"class": "toolbar"}, pick, h("button", {type: "button", "class": "btn", text: R.doc.lang === "en" ? "Edit record" : "编辑记录",
          onclick: function () { editRow(t, pageRows[Number(pick.value)], cols, b); }})));
      }
      refit();
      if (layout === "split") {
        var r0 = all.filter(function (r) { return String(r[idKey]) === st.focus; })[0] || pageRows[0];
        wrap.appendChild(h("aside", {"class": "card detail", "aria-label": ctx.tx.details},
          h("div", {"class": "card-head"}, h("h2", {text: show(r0[idKey], cols[0].dc, t)}), statusCol ? badge(t, r0[statusCol.key]) : null),
          h("div", {"class": "card-body"}, h("dl", null, t.columns.filter(function (c) { return c.key !== idKey && c.type !== "status"; }).map(function (c) {
            return [h("dt", {text: c.label}), h("dd", {text: show(r0[c.key], c, t)})];
          })))));
      }
    }
    draw();
    ctx.after(refit);
    return wrap;
  };

  // ---------------------------------------------------------------- form (fields on a 12-column grid; validation; review)
  BLOCKS.form = function (p, ctx, b) {
    var layout = variant(ctx.wrap, "form", "form-layout", ["split", "focused", "stepper", "inline", "sectioned"]);
    var wrap = h("div", {"class": "form-wrap ade-form-wrap", "data-form-layout": layout});
    if (p._readOnly) return h("div", {"class": "card card-body", "data-read-only": String(p._readOnly)}, p.title ? h("h2", {"class": "ade-form-title", text: p.title}) : null,
      h("p", {"class": "muted", text: p._readOnly === "role" ? (R.doc.lang === "en" ? "Your role can view but not submit this form." : "当前角色只能查看，不能提交。")
        : (R.doc.lang === "en" ? "Read-only data source" : "此数据源为只读")}));
    var st = rt(b.id, {step: "edit", values: {}, errors: {}});
    var fields = (p.fields || []).filter(canSee);
    function fid(f) { return b.id + "-" + f.id; }
    function stepper(n) {
      return h("ol", {"class": "stepper", "aria-label": fmt(ctx.tx.step, {a: n, b: 3})}, ctx.tx.steps.map(function (lbl, i) {
        return h("li", {"class": i + 1 < n ? "done" : i + 1 === n ? "current" : null, "aria-current": i + 1 === n ? "step" : null}, h("span", {"class": "step-n", text: String(i + 1)}), lbl);
      }));
    }
    function control(f, i) {
      var id = fid(f), v = st.values[f.id], desc = (f.hint ? id + "-hint " : "") + id + "-err", ti = ctx.edit ? "-1" : null;
      var options = f.options || [];
      if (f.type === "select" && f.optionsSource) {
        var source = tbl(f.optionsSource);
        options = Array.from(new Set((source ? source.rows : []).filter(function (r) {
          return !f.filterKey || String(r[f.filterKey]).toLowerCase() === String(f.filterValue || "").toLowerCase();
        }).map(function (r) { return String(r[f.valueKey || "name"] || ""); }).filter(Boolean)));
      }
      if (f.type === "select") return h("select", {"class": "select", id: id, name: f.id, "aria-describedby": desc, tabindex: ti},
        h("option", {value: "", text: f.placeholder || ctx.tx.choose}), options.map(function (o) { return h("option", {value: o, selected: v === o, text: o}); }));
      if (f.type === "textarea") return h("textarea", {"class": "textarea", id: id, name: f.id, placeholder: f.placeholder || null, "aria-describedby": desc, tabindex: ti, text: v || ""});
      if (f.type === "timerange") return h("div", {"class": "row-2 ade-range"},
        h("input", {"class": "input", id: id, name: f.id, type: "time", "aria-label": f.label + " · " + ctx.tx.from, value: (v || [])[0] || "", tabindex: ti}),
        h("input", {"class": "input", id: id + "-to", name: f.id + "-to", type: "time", "aria-label": f.label + " · " + ctx.tx.to, value: (v || [])[1] || "", tabindex: ti}));
      if (f.type === "file") return h("input", {"class": "input", id: id, name: f.id, type: "file", "aria-describedby": desc, tabindex: ti});
      var type = {date: "date", time: "time"}[f.type] || "text";
      return h("input", {"class": "input", id: id, name: f.id, type: type, inputmode: f.type === "number" ? "decimal" : null, placeholder: f.placeholder || null, value: v || "",
                         "aria-describedby": desc, tabindex: ti});
    }
    function field(f, i) {
      var q = "fields." + i + ".", id = fid(f), err = st.errors[f.id];
      var opt = !f.required && f.type !== "radio" ? h("span", {"class": "ade-opt", text: ctx.tx.optional}) : null; // a radio group always has a value
      var style = "--w:" + (f.w || 12);
      if (f.type === "radio" || (f.type === "checkbox" && (f.options || []).length)) {
        return h("fieldset", {"class": "field" + (err ? " has-error" : ""), id: "f-" + id, "data-field": String(i), style: style},
          h("legend", null, h("span", E(ctx, q + "label"), f.label || ""), opt),
          f.hint ? h("span", E(ctx, q + "hint", {"class": "hint", id: id + "-hint"}), f.hint) : null,
          h("span", {"class": "error-text", id: id + "-err"}, icon("alert"), h("span", {"class": "msg", text: err || ""})),
          (f.options || []).map(function (o, k) {
            var checked = f.type === "radio" ? (st.values[f.id] || (f.required ? "" : f.options[0])) === o : (st.values[f.id] || []).indexOf(o) >= 0;
            return h("label", {"class": "radio"}, h("input", {type: f.type, name: id, value: o, checked: checked, tabindex: ctx.edit ? "-1" : null}), h("span", E(ctx, q + "options." + k), o));
          }));
      }
      if (f.type === "checkbox") return h("div", {"class": "field" + (err ? " has-error" : ""), id: "f-" + id, "data-field": String(i), style: style},
        h("label", {"class": "radio"}, h("input", {type: "checkbox", id: id, name: f.id, checked: !!st.values[f.id], tabindex: ctx.edit ? "-1" : null}), h("span", E(ctx, q + "label"), f.label || ""), opt),
        h("span", {"class": "error-text", id: id + "-err"}, icon("alert"), h("span", {"class": "msg", text: err || ""})));
      return h("div", {"class": "field" + (err ? " has-error" : ""), id: "f-" + id, "data-field": String(i), style: style},
        h("label", {"for": id}, h("span", E(ctx, q + "label"), f.label || ""), opt),
        f.hint ? h("span", E(ctx, q + "hint", {"class": "hint", id: id + "-hint"}), f.hint) : null,
        h("span", {"class": "error-text", id: id + "-err"}, icon("alert"), h("span", {"class": "msg", text: err || ""})), control(f, i));
    }
    function read(form) {
      var out = {};
      fields.forEach(function (f) {
        var id = fid(f);
        if (f.type === "radio") { var c = form.querySelector("input[name='" + id + "']:checked"); out[f.id] = c ? c.value : ""; }
        else if (f.type === "checkbox" && (f.options || []).length) out[f.id] = Array.prototype.map.call(form.querySelectorAll("input[name='" + id + "']:checked"), function (x) { return x.value; });
        else if (f.type === "checkbox") out[f.id] = !!(doc.getElementById(id) || {}).checked;
        else if (f.type === "timerange") out[f.id] = [(doc.getElementById(id) || {}).value || "", (doc.getElementById(id + "-to") || {}).value || ""];
        else if (f.type === "file") { var fl = doc.getElementById(id); out[f.id] = fl && fl.files && fl.files[0] ? fl.files[0].name : ""; }
        else out[f.id] = ((doc.getElementById(id) || {}).value || "").trim();
      });
      return out;
    }
    function check(v) {
      var e = {};
      fields.forEach(function (f) {
        var x = v[f.id], empty = x === "" || x === false || (Array.isArray(x) && !x.filter(Boolean).length);
        if (f.required && empty) e[f.id] = fmt(ctx.tx.required, {label: f.label});
        else if (!empty && f.type === "number") {
          if (!/^-?\d+(\.\d+)?$/.test(x)) e[f.id] = fmt(ctx.tx.number, {label: f.label});
          else if ((typeof f.min === "number" && +x < f.min) || (typeof f.max === "number" && +x > f.max)) e[f.id] = fmt(ctx.tx.range, {label: f.label, min: f.min, max: f.max});
        }
      });
      return e;
    }
    async function done() {
      if (R.opts.operation) {
        if (st.saving || p._readOnly) return;
        st.saving=true;
        var values=Object.fromEntries(Object.entries(st.values).map(function(pair){return [pair[0],Array.isArray(pair[1])?pair[1].join(" – "):pair[1]];}));
        var ok=await R.opts.operation({op:p._handler?"action":"insert",block:b.id,handler:b.id,values:values});
        st.saving=false;
        if (ok) { st.step="edit"; st.values={}; st.errors={}; render(); if(p.doneLink) follow(p.doneLink); }
        return;
      }
      var t = tbl(p.target), id = "";
      if (t) { // prototype: the new record goes into the local copy of the sample table (nothing leaves this page)
        var rows = R.data.tables[p.target].rows, rec = {}, keys = t.columns.map(function (c) { return c.key; });
        fields.forEach(function (f) { if (keys.indexOf(f.id) >= 0) rec[f.id] = Array.isArray(st.values[f.id]) ? st.values[f.id].join(" – ") : st.values[f.id]; });
        fields.forEach(function (f) { if (f.type === "number" && rec[f.id] !== undefined && rec[f.id] !== "") rec[f.id] = Number(rec[f.id]); });
        var idc = t.columns[0], m = rows.map(function (r) { return String(r[idc.key] || ""); }).map(function (x) { return /^(.*?)(\d+)$/.exec(x); }).filter(Boolean);
        if (m.length && !(idc.key in rec)) { var top = m.reduce(function (a, x) { return +x[2] > +a[2] ? x : a; }); id = top[1] + String(+top[2] + 1); rec[idc.key] = id; }
        var sc = t.columns.filter(function (c) { return c.type === "status"; })[0], dc = t.columns.filter(function (c) { return c.type === "date"; })[0];
        if (sc && !(sc.key in rec) && (t.statuses || [])[0]) rec[sc.key] = t.statuses[0].key;
        if (dc && !(dc.key in rec)) rec[dc.key] = today();
        if (R.opts.saveRecords) {
          if (st.saving) return;
          st.saving = true;
          var data = clone(R.data);
          data.tables[p.target].rows.push(rec);
          var saved = await saveRecords(data);
          st.saving = false;
          if (!saved) { draw(); return; }
        }
        rows.push(rec);
      }
      toast(fmt(p.successText || ctx.tx.sent, {id: id}));
      st.step = "edit"; st.values = {}; st.errors = {};
      if (p.doneLink) follow(p.doneLink);
      else if (t && shownElsewhere(p.target, b.id)) { var y = root.scrollY; render(); root.scrollTo(0, y); } // e.g. “my requests” under the form
      else draw();
    }
    function draw() {
      clear(wrap);
      if (st.step === "review") return review();
      if (layout === "stepper" && p.review) wrap.appendChild(stepper(1));
      var form = h("form", {"class": "card card-body", novalidate: true, "data-component": "form", "aria-label": p.title || null});
      if (p.title || ctx.edit) form.appendChild(T_(ctx, "h2", {"class": "ade-form-title"}, "title", p.title, ctx.tx.ph.title));
      var slot = h("div");
      form.appendChild(slot);
      var keys = Object.keys(st.errors);
      if (keys.length) slot.appendChild(h("div", {"class": "error-summary", role: "alert", tabindex: "-1"}, h("h2", {text: ctx.tx.problem}),
        h("ul", null, keys.map(function (k) { return h("li", null, h("a", {href: "#", onclick: function (e) { e.preventDefault(); var el = doc.getElementById(b.id + "-" + k); if (el) el.focus(); }, text: st.errors[k]})); }))));
      form.appendChild(h("div", {"class": "ade-form-grid"}, fields.map(field)));
      if (ctx.edit && !fields.length) form.appendChild(h("p", {"class": "muted ade-ph", text: ctx.tx.ph.label}));
      var cancel = p.cancelLabel ? h("a", {"class": "btn btn-ghost", href: linkHref(p.cancelLink) || "#", onclick: function (e) { e.preventDefault(); follow(p.cancelLink); }}, h("span", E(ctx, "cancelLabel"), p.cancelLabel)) : null;
      var en = R.doc.lang === "en", allowed = canEdit(p);
      form.appendChild(h("div", {"class": "actions"}, h("button", {"class": "btn btn-primary", type: "submit", tabindex: ctx.edit ? "-1" : null, disabled: !ctx.edit && !allowed}, h("span", E(ctx, "submitLabel"), p.submitLabel || ctx.tx.confirm)), cancel,
        !allowed ? h("span", {"class": "muted", text: en ? "Your role can view but not submit this form." : "当前角色只能查看，不能提交。"}) : null,
        p._missing ? notReady(p._missing) : null));
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        if (R.opts.edit || !allowed) return;
        st.values = read(form); st.errors = check(st.values);
        if (Object.keys(st.errors).length) { draw(); var sm = wrap.querySelector(".error-summary"); if (sm) sm.focus(); return; }
        if (p.review) { st.step = "review"; draw(); } else done();
      });
      wrap.appendChild(form);
    }
    function review() {
      if (layout === "stepper") wrap.appendChild(stepper(2));
      var sending = false, submit = h("button", {"class": "btn btn-primary", type: "button", onclick: function () {
        if (sending) return; sending = true; submit.disabled = true; submit.textContent = ctx.tx.submitting;
        setTimeout(done, 250);
      }}, p.confirmLabel || ctx.tx.confirm);
      wrap.appendChild(h("section", {"class": "card card-body review", "aria-label": p.reviewTitle || ctx.tx.review},
        h("h2", {style: "margin-bottom:16px", text: p.reviewTitle || ctx.tx.review}),
        h("dl", null, fields.map(function (f) {
          var v = st.values[f.id];
          return [h("dt", {text: f.label}), h("dd", {text: Array.isArray(v) ? v.filter(Boolean).join(f.type === "timerange" ? " – " : "、") || "—" : v === true ? "✓" : v || "—"})];
        })),
        h("div", {"class": "actions"}, submit, h("button", {"class": "btn", type: "button", onclick: function () { st.step = "edit"; draw(); }}, p.changeLabel || ctx.tx.change))));
    }
    draw();
    return wrap;
  };

  BLOCKS.button = function (p, ctx, b) {
    var el = actionBtn(p, ctx, "label", b);
    if (p.full) el.classList.add("ade-full");
    return h("div", {"class": "ade-button", "data-align": p.align || "left"}, el);
  };

  // ---------------------------------------------------------------- calendar + tasks (share the month per data table)
  function iso(d) { return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); }
  function monthOf(source, init) {
    if (!R.rt["month:" + source]) { var m = (init || today().slice(0, 7)).split("-"); R.rt["month:" + source] = [+m[0], +m[1] - 1]; }
    return R.rt["month:" + source];
  }
  function events(source) { return ((R.data.tables[source] || {}).rows || []).filter(function (r) { return r.date; }).slice().sort(function (a, b) { return (a.date + (a.time || "")) < (b.date + (b.time || "")) ? -1 : 1; }); }
  BLOCKS.calendar = function (p, ctx, b) {
    var t = tbl(p.source), card = h("section", {"class": "card"});
    if (!t) { card.appendChild(h("div", {"class": "card-body muted", text: ctx.tx.noTable})); return card; }
    var ym = monthOf(p.source, p.month), y = ym[0], m = ym[1], tx = ctx.tx, td = today();
    var key = y + "-" + String(m + 1).padStart(2, "0"), ev = events(p.source), monthEv = ev.filter(function (e) { return e.date.slice(0, 7) === key; });
    function on(day) { return ev.filter(function (e) { return e.date === day; }); }
    function shift(n) { var d = new Date(y, m + n, 1); R.rt["month:" + p.source] = [d.getFullYear(), d.getMonth()]; render(); }
    function grid(mini) {
      var first = new Date(y, m, 1), offset = (first.getDay() + 6) % 7, days = new Date(y, m + 1, 0).getDate();
      var cal = h("div", {"class": "cal" + (mini ? " cal-mini" : ""), "data-component": "calendar", role: "grid", "aria-label": tx.month(y, m)});
      var row = h("div", {"class": "cal-row", role: "row"});
      tx.dow.forEach(function (d) { row.appendChild(h("div", {"class": "dow", role: "columnheader", text: d})); });
      cal.appendChild(row);
      var cells = Math.ceil((offset + days) / 7) * 7;
      for (var i = 0; i < cells; i++) {
        var d = new Date(y, m, i - offset + 1), day = iso(d), es = on(day);
        if (i % 7 === 0) { row = h("div", {"class": "cal-row", role: "row"}); cal.appendChild(row); }
        row.appendChild(h("div", {"class": "day" + (d.getMonth() !== m ? " out" : "") + (day === td ? " today" : "") + (es.length ? " has-ev" : ""), role: "gridcell",
            tabindex: d.getMonth() === m && !ctx.edit ? "0" : "-1", "data-date": day},
          h("span", {"class": "n", text: String(d.getDate())}), h("span", {"class": "sr-only", text: " " + tx.month(d.getFullYear(), d.getMonth()) + (es.length ? ", " + es.length + ":" : "")}),
          es.map(function (e) { return mini ? h("span", {"class": "sr-only", text: " " + e.title}) : h("div", {"class": "event" + (e.done ? " done" : ""), title: e.title, text: (e.time ? e.time + " " : "") + e.title}); }),
          mini && es.length ? h("span", {"class": "ev-dot", "aria-hidden": "true"}) : null));
      }
      return cal;
    }
    function agendaList() {
      return h("ul", {"class": "list agenda", "aria-label": tx.month(y, m)}, monthEv.length ? monthEv.map(function (e) {
        return h("li", null, h("div", {"class": "date-chip"}, h("b", {text: String(+e.date.slice(8))}), h("small", {text: tx.monthShort(m)})),
          h("div", {"class": "grow"}, h("div", {"class": "title", text: e.title}), h("div", {"class": "muted", text: [e.time, e.owner].filter(Boolean).join(" · ")})));
      }) : h("li", {"class": "muted", text: tx.noTasks}));
    }
    function agendaView() {
      var out = h("div", {"class": "agenda-view", "data-component": "calendar"}), last = null, shown = false;
      function todayRow() { out.appendChild(h("div", {"class": "ag-today today", "data-date": td}, h("span", {text: tx.today + " · " + (+td.slice(8)) + " " + tx.monthShort(+td.slice(5, 7) - 1)}))); shown = true; }
      monthEv.forEach(function (e) {
        if (!shown && e.date > td && td.slice(0, 7) === key) todayRow();
        if (e.date !== last) { var d = new Date(e.date + "T00:00:00"); out.appendChild(h("h3", {"class": "ag-date"}, h("b", {text: String(d.getDate())}), " " + tx.monthShort(d.getMonth()) + " · " + tx.dow[(d.getDay() + 6) % 7])); last = e.date; }
        out.appendChild(h("div", {"class": "ag-item" + (e.done ? " done" : "")}, h("span", {"class": "ag-time", text: e.time || ""}),
          h("div", {"class": "grow"}, h("div", {"class": "title", text: e.title}), h("div", {"class": "muted ag-who", text: e.owner || ""})), e.tag ? h("span", {"class": "ag-tag", text: e.tag}) : null));
      });
      if (!shown && td.slice(0, 7) === key) todayRow();
      if (!monthEv.length) out.appendChild(h("p", {"class": "muted", text: tx.noTasks}));
      return out;
    }
    function timeline() {
      var days = new Date(y, m + 1, 0).getDate(), tags = [];
      monthEv.forEach(function (e) { var k = e.tag || "—"; if (tags.indexOf(k) < 0) tags.push(k); });
      var g = h("div", {"class": "timeline", "data-component": "calendar", role: "table", "aria-label": tx.month(y, m), style: "--days:" + days});
      var hdr = h("div", {"class": "tl-row tl-head", role: "row"}, h("span", {"class": "tl-lane", role: "columnheader", text: p.title || (t.name || "")}));
      for (var d = 1; d <= days; d++) { var day = key + "-" + String(d).padStart(2, "0"); hdr.appendChild(h("span", {"class": "tl-day" + (day === td ? " today" : ""), "data-date": day, role: "columnheader", text: String(d)})); }
      g.appendChild(hdr);
      tags.forEach(function (tag) {
        var lane = h("div", {"class": "tl-row", role: "row"}, h("span", {"class": "tl-lane", role: "rowheader", text: tag}));
        var mine = monthEv.filter(function (e) { return (e.tag || "—") === tag; });
        mine.forEach(function (e, i) {
          var d0 = +e.date.slice(8), next = i + 1 < mine.length ? +mine[i + 1].date.slice(8) : days + 1, span = Math.max(1, Math.min(7, next - d0, days - d0 + 1));
          lane.appendChild(h("span", {"class": "tl-ev" + (e.done ? " done" : ""), role: "cell", style: "grid-row:1;grid-column:" + (d0 + 1) + " / span " + span, title: e.title},
            h("b", {text: e.time || ""}), h("span", {"class": "tl-t", text: e.title})));
        });
        g.appendChild(lane);
      });
      return h("div", {"class": "tl-scroll", tabindex: ctx.edit ? "-1" : "0", role: "region", "aria-label": tx.month(y, m)}, g);
    }
    var view = variant(ctx.wrap, "calendar", "calendar-view", ["month", "agenda", "timeline", "split"]);
    ctx.wrap.setAttribute("data-calendar-view", view);
    var body = h("div", {"class": "card-body"});
    if (view === "month") add(body, [grid(false), agendaList()]);
    else if (view === "agenda") add(body, agendaView());
    else if (view === "timeline") {
      add(body, [timeline(), agendaList()]);
      // a month timeline needs about 800 px: in a narrower block it becomes the agenda (no sideways scrolling, §3.5)
      ctx.after(function () {
        var sc = body.querySelector(".tl-scroll");
        if (sc && sc.scrollWidth > sc.clientWidth + 1) { clear(body); add(body, agendaView()); ctx.wrap.setAttribute("data-calendar-view", "agenda"); ctx.wrap.setAttribute("data-fit", "agenda"); }
      });
    }
    else add(body, h("div", {"class": "split-cal"}, grid(true), agendaView()));
    if (p.title || ctx.edit) card.appendChild(h("div", {"class": "card-head"}, T_(ctx, "h2", null, "title", p.title, ctx.tx.ph.title)));
    add(card, [h("div", {"class": "card-head cal-head"},
      h("button", {"class": "btn btn-icon", type: "button", "aria-label": tx.prevMonth, onclick: function () { shift(-1); }}, icon("left")),
      h("h2", {text: tx.month(y, m)}),
      h("div", {"class": "ade-cal-tools"}, h("button", {"class": "btn btn-ghost", type: "button", onclick: function () { delete R.rt["month:" + p.source]; render(); }}, tx.today),
        h("button", {"class": "btn btn-icon", type: "button", "aria-label": tx.nextMonth, onclick: function () { shift(1); }}, icon("right")))), body]);
    return card;
  };
  BLOCKS.tasks = function (p, ctx, b) {
    var t = tbl(p.source), card = h("section", {"class": "card"});
    if (!t) { card.appendChild(h("div", {"class": "card-body muted", text: ctx.tx.noTable})); return card; }
    var ym = monthOf(p.source), key = ym[0] + "-" + String(ym[1] + 1).padStart(2, "0");
    var mine = events(p.source).filter(function (e) { return e.date.slice(0, 7) === key; });
    add(card, [h("div", {"class": "card-head"}, T_(ctx, "h2", null, "title", p.title, ctx.tx.ph.title), h("span", {text: fmt(ctx.tx.open, {n: mine.filter(function (e) { return !e.done; }).length})})),
      h("div", {"class": "card-body"}, h("ul", {"class": "list"}, mine.length ? mine.map(function (e, i) {
        var id = b.id + "-t" + i;
        return h("li", {"class": "task" + (e.done ? " done" : "")}, h("input", {type: "checkbox", id: id, checked: !!e.done, disabled: !canEdit(p), tabindex: ctx.edit ? "-1" : null,
          onchange: async function (ev) {
            var checked = ev.target.checked;
            if (R.opts.operation) { if (!await R.opts.operation({op:"update",block:b.id,record:e._record,values:{done:checked}})) ev.target.checked=!checked; return; }
            var data = clone(R.data);
            data.tables[p.source].rows[tbl(p.source).rows.indexOf(e)].done = checked;
            if (await saveRecords(data)) e.done = checked;
            render();
          }}),
          h("label", {"class": "grow", "for": id}, h("div", {"class": "title", text: e.title}), h("div", {"class": "muted", text: e.date.slice(5) + " " + (e.time || "") + (e.tag ? " · " + e.tag : "")})));
      }) : h("li", {"class": "muted", text: ctx.tx.noTasks})))]);
    return card;
  };

  // ---------------------------------------------------------------- media and containers
  function src(v) { var m = /^asset:([0-9a-f]{16,64}\.(png|jpg|webp))$/.exec(v || ""); return m ? (R.opts.assetBase || "assets/") + m[1] : null; }
  BLOCKS.image = function (p, ctx) {
    var url = src(p.src);
    var box = h("div", {"class": "ade-img-box" + (p.rounded === false ? "" : " rounded")},
      url ? h("img", {src: url, alt: p.alt || "", style: "object-fit:" + (p.fit === "contain" ? "contain" : "cover")})
          : h("div", {"class": "ade-img-ph", role: p.alt ? "img" : null, "aria-label": p.alt || null}, icon("image"), h("span", {text: p.alt || ctx.tx.image})));
    return h("figure", {"class": "ade-image"}, box, T_(ctx, "figcaption", null, "caption", p.caption, null));
  };
  BLOCKS.icon = function (p, ctx) {
    var ic = icon(p.name || "star", p.label || null), sz = Math.max(16, Math.min(160, p.size || 40));
    ic.setAttribute("width", sz); ic.setAttribute("height", sz); ic.style.width = sz + "px"; ic.style.height = sz + "px";
    if (color(p.color)) ic.style.color = color(p.color);
    return h("div", {"class": "ade-icon", "data-align": p.align || "center"}, ic);
  };
  BLOCKS.card = function (p, ctx, b) {
    var url = src(p.image), tone = p.tone || "default";
    if (tone === "note") return h("aside", {"class": "card card-body aside-note", "aria-label": p.title || null}, T_(ctx, "b", null, "title", p.title, ctx.tx.ph.title),
      p.text || !ctx.edit ? paras(ctx, p.text, "text", p.list) : h("p", E(ctx, "text", {"class": "ade-ph", "data-ph": "1"}), ctx.tx.ph.text));
    var link = p.linkLabel ? h("a", {"class": "btn btn-ghost", href: linkHref(p.link) || "#", onclick: function (e) { if (p.link && p.link.page) { e.preventDefault(); follow(p.link); } }},
      h("span", E(ctx, "linkLabel"), p.linkLabel), icon("right")) : null;
    return h("section", {"class": "card ade-card", "data-tone": tone, "aria-labelledby": p.title ? b.id + "-h" : null},
      url ? h("div", {"class": "ade-card-media"}, h("img", {src: url, alt: p.alt || ""})) : (p.alt && ctx.edit ? h("div", {"class": "ade-card-media ade-img-ph"}, icon("image"), h("span", {text: p.alt})) : null),
      h("div", {"class": "card-body"}, T_(ctx, "h3", {id: b.id + "-h", "class": "ade-card-title"}, "title", p.title, ctx.tx.ph.title),
        p.text || !ctx.edit ? paras(ctx, p.text, "text", p.list, "ade-card-text") : h("p", E(ctx, "text", {"class": "ade-ph", "data-ph": "1"}), ctx.tx.ph.text), link));
  };
  BLOCKS.tabs = function (p, ctx, b) {
    var tabs = p.tabs || [], st = rt(b.id, {i: 0}), i0 = Math.min(st.i, Math.max(0, tabs.length - 1));
    var list = h("div", {"class": "ade-tablist", role: "tablist"}), panel = h("div", {"class": "ade-tabpanel", role: "tabpanel", id: b.id + "-panel", tabindex: "0"});
    tabs.forEach(function (t, i) {
      list.appendChild(h("button", {type: "button", role: "tab", id: b.id + "-tab" + i, "aria-selected": String(i === i0), "aria-controls": b.id + "-panel", tabindex: i === i0 ? "0" : "-1",
        onclick: function () { st.i = i; render(); },
        onkeydown: function (e) { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { st.i = (i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length; render(); var n = doc.getElementById(b.id + "-tab" + st.i); if (n) n.focus(); } }},
        h("span", E(ctx, "tabs." + i + ".label"), t.label || "")));
    });
    if (tabs[i0]) { panel.setAttribute("aria-labelledby", b.id + "-tab" + i0); panel.appendChild(paras(ctx, tabs[i0].text, "tabs." + i0 + ".text")); }
    return h("section", {"class": "card ade-tabs"}, list, h("div", {"class": "card-body"}, panel));
  };
  BLOCKS.notice = function (p, ctx) {
    var ic = {info: "info", success: "check", warning: "alert", danger: "alert"}[p.tone || "info"];
    return h("section", {"class": "ade-notice", "data-tone": p.tone || "info", role: "note"}, icon(ic),
      h("div", {"class": "ade-notice-body"}, h("div", {"class": "ade-notice-head"}, T_(ctx, "b", null, "title", p.title, ctx.tx.ph.title), T_(ctx, "span", {"class": "muted"}, "date", p.date, null)),
        p.text || !ctx.edit ? paras(ctx, p.text, "text") : h("p", E(ctx, "text", {"class": "ade-ph", "data-ph": "1"}), ctx.tx.ph.text)));
  };
  BLOCKS.divider = function (p) { return h("div", {"class": "ade-divider", "data-style": p.style || "line", role: "presentation"}); };

  // ---------------------------------------------------------------- decorations (inert)
  function deco(d, dev) {
    var p = decoPlace(d, dev), st = d.style || {}, sw = typeof st.strokeWidth === "number" ? st.strokeWidth : 2;
    var el = h("div", {"class": "ade-deco", "data-deco-id": d.id, "data-kind": d.kind, "aria-hidden": "true",
      style: "left:" + p.x + "%;top:" + p.y + "px;width:" + p.w + "%;height:" + p.h + "px;" + (p.r ? "transform:rotate(" + p.r + "deg);" : "") + (typeof st.opacity === "number" ? "opacity:" + st.opacity + ";" : "")});
    var fill = color(st.fill), stroke = color(st.stroke);
    if (d.kind === "rect" || d.kind === "ellipse") {
      var sh = h("div", {"class": "ade-shape"});
      sh.style.background = fill || "transparent";
      if (stroke && sw) sh.style.border = sw + "px " + (st.dash ? "dashed" : "solid") + " " + stroke;
      sh.style.borderRadius = d.kind === "ellipse" ? "50%" : (st.radius || 0) + "px";
      el.appendChild(sh);
    } else if (d.kind === "line" || d.kind === "arrow") {
      var svg = s("svg", {"class": "ade-svg", focusable: "false"});
      var ln = s("line", {x1: "0", y1: "50%", x2: "100%", y2: "50%"});
      ln.style.stroke = stroke || "var(--ade-color-fg)"; ln.style.strokeWidth = sw + "px"; ln.style.strokeLinecap = "round";
      if (st.dash) ln.style.strokeDasharray = (sw * 3) + " " + (sw * 2);
      svg.appendChild(ln);
      if (d.kind === "arrow") {
        var head = s("polygon", {points: "0,0 0,0 0,0"});
        head.style.fill = stroke || "var(--ade-color-fg)";
        svg.appendChild(head);
        R.after.push(function () { // the arrow head needs the box size in pixels
          var w = el.clientWidth, hh = el.clientHeight, a = Math.max(8, sw * 4);
          if (!w) return;
          ln.setAttribute("x2", String(Math.max(0, w - a * 0.8)));
          head.setAttribute("points", w + "," + hh / 2 + " " + (w - a) + "," + (hh / 2 - a / 2) + " " + (w - a) + "," + (hh / 2 + a / 2));
        });
      }
      el.appendChild(svg);
    } else if (d.kind === "path") {
      var sv = s("svg", {"class": "ade-svg", viewBox: "0 0 1000 1000", preserveAspectRatio: "none", focusable: "false"});
      var pa = s("path", {d: d.d || ""});
      pa.style.fill = fill || "none"; pa.style.stroke = stroke || "var(--ade-color-fg)"; pa.style.strokeWidth = sw + "px";
      pa.style.strokeLinecap = "round"; pa.style.strokeLinejoin = "round"; pa.setAttribute("vector-effect", "non-scaling-stroke");
      sv.appendChild(pa); el.appendChild(sv);
    }
    return el;
  }

  // ================================================================ shell + pages
  function navPages() { return (R.doc.pages || []).filter(function (p) { return !p.hidden && canSee(p); }); }
  function brand(ctx) {
    return h("div", {"class": "brand"}, h("span", {"class": "brand-mark", "aria-hidden": "true"}),
      h("div", null, h("span", E(ctx, "@site.name"), R.doc.name || ""), R.doc.subtitle || ctx.edit ? h("small", E(ctx, "@site.subtitle", R.doc.subtitle ? null : {"class": "ade-ph", "data-ph": "1"}), R.doc.subtitle || ctx.tx.ph.subtitle) : null));
  }
  function shell(ctx) {
    var app = doc.getElementById("app");
    clear(app);
    app.classList.add("ade-site");
    var groups = {}, seen = {};
    (R.doc.groups || []).forEach(function (g) { groups[g.id] = g; });
    var items = [];
    navPages().forEach(function (p) {
      if (p.group && groups[p.group]) {
        if (seen[p.group]) return;
        seen[p.group] = 1;
        var g = groups[p.group], gid = "navg-" + g.id;
        items.push(h("div", {"class": "nav-group", role: "group", "aria-labelledby": gid, "data-group-id": g.id},
          h("span", E(ctx, "@group." + g.id + ".label", {"class": "nav-group-label", id: gid}), g.label || ""),
          navPages().filter(function (x) { return x.group === g.id; }).map(navLink)));
      } else items.push(navLink(p));
    });
    function navLink(p) {
      var label = p.nav || p.title || p.id;
      return h("a", {href: "#/" + p.id, "data-page-id": p.id, title: label, "aria-current": R.page && R.page.id === p.id ? "page" : null,
        onclick: function (e) { e.preventDefault(); if (!R.opts.edit) go(p.id, true); }}, icon(p.icon || "page"), h("span", E(ctx, "@page." + p.id + ".nav", {"class": "nav-label"}), label));
    }
    var nav = h("nav", {"class": "nav", "aria-label": ctx.tx.mainNav}, items);
    var notes = R.doc.notifications || [];
    var panel = h("div", {"class": "notif-panel", id: "notif-panel", role: "region", "aria-label": ctx.tx.notifications, hidden: true},
      h("b", {text: ctx.tx.notifications}), h("ul", null, notes.map(function (n) { return h("li", null, h("span", {"class": "muted", text: n.meta || ""}), h("span", {text: n.title || ""})); })));
    var bell = notes.length ? h("button", {"class": "btn btn-ghost btn-icon", type: "button", "aria-label": ctx.tx.notifications, "aria-expanded": "false", "aria-controls": "notif-panel",
      onclick: function () { var open = panel.hidden; panel.hidden = !open; bell.setAttribute("aria-expanded", String(open)); }}, icon("bell")) : null;
    var search = R.doc.search && R.doc.search.enabled;
    var gq = search ? h("input", {"class": "input", id: "gq", type: "search", placeholder: R.doc.search.placeholder || ctx.tx.search, tabindex: ctx.edit ? "-1" : null}) : null;
    var appbar = h("header", {"class": "appbar"}, brand(ctx),
      search ? h("form", {"class": "search app-search", role: "search", onsubmit: function (e) {
        e.preventDefault();
        var target = null;
        (R.doc.pages || []).some(function (p) { return (p.sections || []).some(function (sct) { return (sct.blocks || []).some(function (bk) { if (bk.type === "table" && bk.props.search) { target = [p, bk]; return true; } return false; }); }); });
        if (target) { rt(target[1].id, {}).query = gq.value; rt(target[1].id, {}).page = 1; go(target[0].id, true); }
      }}, icon("search"), h("label", {"class": "sr-only", "for": "gq", text: R.doc.search.placeholder || ctx.tx.search}), gq) : h("span", {"class": "spacer"}),
      h("div", {"class": "appbar-tools"}, R.opts.logout ? h("button",{"class":"btn btn-ghost",type:"button",onclick:R.opts.logout,text:R.doc.lang==="en"?"Sign out":"退出登录"}) : null, bell ? h("div", {"class": "notif"}, bell, panel) : null,
        R.role ? h("span", {"class": "user-chip", "data-role": R.role, text: (roleUser() ? roleUser() + " · " : "") + ((roleOf(R.role) || {}).name || "")})
        : R.doc.user || ctx.edit ? h("span", E(ctx, "@site.user", {"class": "user-chip" + (R.doc.user ? "" : " ade-ph"), "data-ph": R.doc.user ? null : "1"}), R.doc.user || ctx.tx.ph.label) : null));
    var collapse = h("button", {"class": "btn btn-ghost btn-icon collapse-btn", type: "button", "aria-label": ctx.tx.collapse, "aria-expanded": "true", "aria-controls": "sidebar", onclick: function () {
      var c = app.classList.toggle("nav-collapsed");
      collapse.setAttribute("aria-expanded", String(!c)); collapse.setAttribute("aria-label", c ? ctx.tx.expand : ctx.tx.collapse);
    }}, icon("panel"));
    add(app, [appbar,
      h("aside", {"class": "sidebar", id: "sidebar", "data-component": "nav"}, h("div", {"class": "side-head"}, brand(ctx), collapse), nav,
        R.role || R.doc.user ? h("div", {"class": "sidebar-foot", text: fmt(ctx.tx.signedIn, {u: R.role ? (roleUser() ? roleUser() + "（" + ((roleOf(R.role) || {}).name || "") + "）" : (roleOf(R.role) || {}).name || "") : R.doc.user})}) : null),
      h("div", {"class": "scrim", onclick: function () { app.classList.remove("nav-open"); }}),
      h("div", {"class": "main-wrap"},
        h("header", {"class": "topbar"}, h("button", {"class": "btn btn-ghost btn-icon", type: "button", "aria-label": ctx.tx.menu, "aria-controls": "sidebar", onclick: function () { app.classList.add("nav-open"); }}, icon("menu")),
          h("b", {text: R.doc.name || ""})),
        h("main", {"class": "main", id: "main", tabindex: "-1"}, h("div", {"class": "content", id: "view"})))]);
  }
  function applyLayout() {
    var cs = root.getComputedStyle(doc.documentElement), app = doc.getElementById("app");
    var nav = cs.getPropertyValue("--ade-layout-nav").trim(), layout = cs.getPropertyValue("--ade-layout").trim();
    app.setAttribute("data-nav", "sidebar|topbar|rail|hybrid|collapsible|tabs".split("|").indexOf(nav) >= 0 ? nav : "sidebar");
    app.setAttribute("data-layout", "cards|editorial|panels|bento|stack|workspace|grid".split("|").indexOf(layout) >= 0 ? layout : "cards");
  }
  function section(sec, ctx, view) {
    if (!ctx.edit && !canSee(sec)) return;
    var bg = sec.bg || "none", custom = /^#/.test(bg);
    var el = h("section", {"class": "ade-sec" + (ctx.edit && !(sec.blocks || []).length && !(sec.decos || []).length ? " ade-empty" : ""), "data-sec-id": sec.id,
      "data-bg": custom ? "custom" : bg, "data-pad": sec.pad || "none", style: custom ? "background:" + bg : null});
    var grid = h("div", {"class": "ade-grid", style: sec.minH ? "min-height:" + sec.minH * ROW + "px" : null});
    el.appendChild(grid);
    view.appendChild(el);
    if (!canSee(sec)) { el.classList.add("ade-role-out"); el.setAttribute("data-role-note", fmt(ctx.tx.roleOnly, {r: roleNames(sec.roles)})); }
    var dev = R.dev, back = h("div", {"class": "ade-decos back"}), front = h("div", {"class": "ade-decos front"});
    (sec.decos || []).forEach(function (d) {
      if (hiddenOn(d, dev) && !ctx.edit) return;
      var n = deco(d, dev);
      if (hiddenOn(d, dev)) n.classList.add("ade-ghost");
      (d.layer === "front" ? front : back).appendChild(n);
    });
    if (back.childNodes.length) el.insertBefore(back, grid);
    if (front.childNodes.length) el.appendChild(front);
    var shown = sec;
    if (!ctx.edit && R.role) { shown = {}; Object.keys(sec).forEach(function (k) { shown[k] = sec[k]; }); shown.blocks = (sec.blocks || []).filter(canSee); }
    var items = placements(shown, dev);
    readingOrder(items).forEach(function (it) {
      var b = it.b, p = it.p;
      var lead = b.type === "kpi" && !R.lead && !hiddenOn(b, dev);
      if (lead) R.lead = true; // the page's first KPI (themes may highlight it)
      var wrap = h("div", {"class": "ade-blk" + (lead ? " ade-lead" : ""), "data-block-id": b.id, "data-type": b.type, style: "grid-column:" + (p.x + 1) + " / span " + p.w + ";grid-row:" + (p.y + 1) + " / span " + p.h});
      grid.appendChild(wrap);
      if (!canSee(b)) { wrap.classList.add("ade-role-out"); wrap.setAttribute("data-role-note", fmt(ctx.tx.roleOnly, {r: roleNames(b.roles)})); }
      var fn = BLOCKS[b.type];
      if (!fn) return;
      var bctx = {edit: ctx.edit, tx: ctx.tx, wrap: wrap, after: function (f) { R.after.push(f); }};
      try { add(wrap, fn(b.props || {}, bctx, b)); } catch (e) { wrap.appendChild(h("div", {"class": "card card-body muted", text: "⚠ " + b.type + ": " + e.message})); if (root.console) console.error(e); }
    });
    if (ctx.edit) {
      var hid = (sec.blocks || []).filter(function (b) { return hiddenOn(b, dev); });
      if (hid.length) el.appendChild(h("div", {"class": "ade-hidden-strip"}, h("span", {text: ctx.tx.hiddenHere}), hid.map(function (b) { return h("span", {"class": "ade-hidden-chip", "data-hidden-block": b.id, text: b.name || b.type}); })));
      if (!(sec.blocks || []).length) grid.appendChild(h("div", {"class": "ade-empty-hint", text: ctx.tx.emptySec}));
    }
  }
  function render() {
    if (!R.doc) return;
    var ctx = {edit: !!R.opts.edit, tx: R.tx};
    R.dev = R.opts.device || deviceFor(root.innerWidth);
    R.vcache = {}; R.after = []; R.lead = false;
    if (!R.page || !(R.doc.pages || []).some(function (p) { return p.id === R.page.id; })) R.page = pageById(R.doc.home) || R.doc.pages[0];
    else R.page = pageById(R.page.id);
    if (R.role && !roleOf(R.role)) R.role = null;
    if (R.role && !R.opts.edit && !canSee(R.page)) { var rr = roleOf(R.role), hp = rr && rr.home && pageById(rr.home); R.page = hp && canSee(hp) ? hp : navPages()[0] || R.page; }
    var keep = !R.opts.edit && doc.activeElement && doc.getElementById("view") && doc.getElementById("view").contains(doc.activeElement) ? focusKey(doc.activeElement) : null;
    applyTheme();
    shell(ctx); applyLayout();
    var view = doc.getElementById("view"), pg = R.page;
    view.setAttribute("data-page", pg.scope || pg.id); view.setAttribute("data-page-id", pg.id); view.setAttribute("data-width", pg.width || "standard");
    if (pg.bg && pg.bg !== "none") { var m = doc.querySelector(".main"); if (/^#/.test(pg.bg)) m.style.background = pg.bg; else m.setAttribute("data-bg", pg.bg); }
    doc.title = (pg.title || pg.nav || "") + (R.doc.name ? " · " + R.doc.name : "");
    (pg.sections || []).forEach(function (sec) { section(sec, ctx, view); });
    R.after.forEach(function (f) { try { f(); } catch (e) { if (root.console) console.error(e); } });
    R.after = [];
    if (keep) { var el = doc.querySelector(keep); if (el) el.focus({preventScroll: true}); }
    R.lastW = root.innerWidth;
    if (R.opts.onRender) R.opts.onRender({page: pg.id, device: R.dev});
  }
  function focusKey(a) {
    var attr = a.id ? ["id", a.id] : a.getAttribute("data-sort") ? ["data-sort", a.getAttribute("data-sort")] : a.getAttribute("data-status") ? ["data-status", a.getAttribute("data-status")] : a.getAttribute("aria-label") ? ["aria-label", a.getAttribute("aria-label")] : null;
    return attr ? "[" + attr[0] + "=\"" + attr[1].replace(/["\\]/g, "\\$&") + "\"]" : null;
  }
  function pageById(id) { return (R.doc.pages || []).filter(function (p) { return p.id === id; })[0] || null; }
  function shownElsewhere(src, self) {
    return ((R.page && R.page.sections) || []).some(function (s) { return (s.blocks || []).some(function (x) { return x.id !== self && x.props && x.props.source === src; }); });
  }
  function go(id, user) {
    var p = pageById(id);
    if (!p) return;
    var changed = !R.page || R.page.id !== p.id;
    R.page = p;
    if (!R.opts.edit && R.opts.hash !== false) { if (location.hash !== "#/" + id) history.replaceState(null, "", "#/" + id); }
    render();
    if (changed && user) { root.scrollTo(0, 0); var m = doc.getElementById("main"); if (m) m.focus({preventScroll: true}); }
    if (user && R.opts.onNavigate) R.opts.onNavigate(id);
  }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  // doc: the site document (an object or its JSON text); opts: {edit, device, page, assetBase, hash, onRender, onNavigate}
  function mount(docIn, opts) {
    R.opts = opts || {};
    update(docIn, true);
    if (!R.mounted) {
      R.mounted = true;
      root.addEventListener("resize", function () {
        clearTimeout(R.rz);
        R.rz = setTimeout(function () { if (!R.opts.device && Math.abs(root.innerWidth - R.lastW) > 2) render(); }, 150);
      });
      root.addEventListener("hashchange", function () { if (!R.opts.edit && R.opts.hash !== false) { var id = location.hash.replace(/^#\/?/, ""); if (id && (!R.page || id !== R.page.id)) go(id, true); } });
      doc.addEventListener("click", function (e) {
        var p = doc.getElementById("notif-panel");
        if (p && !p.hidden && !e.target.closest(".notif")) { p.hidden = true; var b = doc.querySelector(".notif .btn"); if (b) b.setAttribute("aria-expanded", "false"); }
      });
    }
    if (R.opts.role !== undefined) R.role = R.opts.role || null;
    var want = R.opts.page || (R.opts.hash !== false && !R.opts.edit ? location.hash.replace(/^#\/?/, "") : "");
    if (want && pageById(want)) R.page = pageById(want);
    render();
  }
  function update(docIn, silent, keepData) {
    var d = typeof docIn === "string" ? JSON.parse(docIn) : clone(docIn);
    R.doc = d;
    R.tx = TX[d.lang === "en" ? "en" : "zh"];
    doc.documentElement.lang = d.lang === "en" ? "en" : "zh-CN";
    if (!keepData || !R.data) R.data = clone(d.data || {tables: {}});
    if (!silent) render();
  }
  function setOpts(o) { Object.keys(o).forEach(function (k) { R.opts[k] = o[k]; }); render(); }
  var UNSAFE_CSS = /url\s*\(|@import|expression\s*\(|javascript:|<\/?\s*style|\\/i;
  function safeCss(css) { return typeof css === "string" && css.length <= 400000 && !UNSAFE_CSS.test(css); }
  // The stylesheet in force: a site theme named by the page or the site (08.2b) wins; otherwise the CSS set with
  // setThemeCss (e.g. a design direction under review); otherwise the design system's tokens.css.
  function useCss(css) {
    var el = doc.getElementById("ade-theme-css") || doc.head.appendChild(h("style", {id: "ade-theme-css"}));
    if (el.textContent !== css) el.textContent = css;
    var link = doc.querySelector('link[href$="tokens.css"]');
    if (link) link.disabled = !!css.trim();
  }
  function themeId() {
    var id = (R.page && R.page.theme) || (R.doc && R.doc.theme) || null;
    return id && R.themes[id] ? id : null;
  }
  function applyTheme() {
    var id = themeId();
    useCss(id ? R.themes[id] : R.baseCss || "");
    doc.documentElement.setAttribute("data-site-theme", id || "");
  }
  function setThemeCss(css) {
    if (!safeCss(css)) return false;
    R.baseCss = css;
    if (R.doc) render(); else useCss(css);
    return true;
  }
  // {id: css} for the themes a document may name (the builder sends the local library); unsafe CSS is ignored
  function setThemes(map, silent) {
    Object.keys(map || {}).forEach(function (k) { if (/^[a-z][a-z0-9-]{0,40}$/.test(k) && safeCss(map[k])) R.themes[k] = map[k]; });
    if (R.doc && !silent) render();
  }

  root.MAPLESTRUCT_SITE_RENDER = {
    version: "0.1", mount: mount, render: render, go: go, setOpts: setOpts, setThemeCss: setThemeCss, setThemes: setThemes,
    theme: function () { return themeId(); },
    // D-111: preview the system as one role (null = everyone); returns the role in force
    setRole: function (id) { R.role = id || null; if (R.doc) render(); return R.role; }, role: function () { return R.role || null; },
    // new document (and optionally another page) in one render; keepData keeps what the prototype's forms added
    update: function (d, keepData, pageId) { update(d, true, keepData); if (pageId && pageById(pageId)) R.page = pageById(pageId); render(); },
    device: function () { return R.dev; }, page: function () { return R.page && R.page.id; }, migrate: migrate, icons: function () { return Object.keys(icons()); }, iconPath: function (n) { return icons()[n] || null; },
    layout: {COLS: COLS, ROW: ROW, BP: BP, DEVICES: DEVICES, bands: bands, orderBand: orderBand, readingOrder: readingOrder, derive: derive, resolve: resolve,
             placements: placements, mapW: mapW, overlaps: overlaps, deviceFor: deviceFor, decoPlace: decoPlace, hiddenOn: hiddenOn},
    doc: {uid: uid, idsOf: idsOf, localise: localise, getPath: getPath, setPath: setPath, clone: clone}
  };
})(typeof window !== "undefined" ? window : this);
