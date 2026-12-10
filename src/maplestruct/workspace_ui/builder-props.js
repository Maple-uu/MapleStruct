/* MapleStruct system builder — the Properties panel. Editors are generated from the format registry the server sends
   (site.registry()), so every property the validator accepts can be edited here and nothing else can be written.
   Changes go through ADEB.app.commit (one undo step each). */
(function () {
  "use strict";
  var B = window.ADEB, el = B.el, t = B.t, icon = B.icon, clone = B.clone, Ops = B.Ops, RD = B.RD;
  var P = B.Props = {};
  var OPEN = {};   // list rows / sections the user expanded (kept across re-renders)
  var uidN = 0;
  function fid() { uidN += 1; return "pf-" + uidN; }

  // ---------------------------------------------------------------- labels for properties and values ([中文, English])
  var PL = {
    roles: ["谁能看到", "Who can see"], ownRows: ["只显示本人的记录（按此列匹配姓名）", "Own rows only (match this column to the person)"],
    title: ["标题", "Title"], subtitle: ["副标题", "Subtitle"], actions: ["按钮", "Buttons"], label: ["名称", "Label"], value: ["数值", "Value"],
    note: ["说明", "Note"], trend: ["趋势", "Trend"], tone: ["色调", "Tone"], spark: ["迷你折线（逗号分隔的数字）", "Sparkline (numbers, comma separated)"],
    meter: ["进度（0–100）", "Meter (0–100)"], segments: ["分段条", "Segments"], items: ["条目", "Items"], linkLabel: ["链接文字", "Link text"],
    optionsSource: ["选项来源表", "Option source"], valueKey: ["选项字段", "Value field"], filterKey: ["筛选字段", "Filter field"], filterValue: ["筛选值", "Filter value"],
    edges: ["连接关系", "Connections"], from: ["起点", "From"], to: ["终点", "To"], editable: ["允许编辑记录", "Allow record editing"],
    link: ["链接", "Link"], source: ["数据表", "Data table"], columns: ["表格列", "Columns"], search: ["显示搜索框", "Search box"],
    searchPlaceholder: ["搜索框提示", "Search hint"], filter: ["按状态筛选", "Status filter"], pageSize: ["每页行数", "Rows per page"],
    selectable: ["可勾选多行", "Row selection"], batchLabel: ["批量按钮文字", "Batch button"], batchMessage: ["批量操作提示", "Batch message"],
    emptyText: ["无结果时的文字", "Empty text"], kind: ["类型", "Kind"], x: ["横轴字段", "X field"], y: ["数值字段", "Value field"],
    target: ["对比字段", "Target field"], yLabel: ["数值名称", "Value name"], targetLabel: ["对比名称", "Target name"], agg: ["汇总方式", "Aggregation"],
    by: ["分组字段", "Group by"], legend: ["显示图例", "Legend"], dataTable: ["附带数据表格", "Data table below"], fields: ["表单字段", "Fields"],
    submitLabel: ["提交按钮", "Submit button"], cancelLabel: ["取消按钮", "Cancel button"], cancelLink: ["取消后前往", "Cancel goes to"],
    successText: ["提交成功提示", "Success message"], review: ["提交前核对", "Review step"], reviewTitle: ["核对页标题", "Review title"],
    confirmLabel: ["确认按钮", "Confirm button"], changeLabel: ["修改按钮", "Change button"], doneLink: ["完成后前往", "Then go to"],
    style: ["样式", "Style"], icon: ["图标", "Icon"], message: ["点击后的提示", "Message on click"], align: ["对齐", "Alignment"],
    full: ["占满宽度", "Full width"], month: ["月份", "Month"], src: ["图片", "Picture"], alt: ["替代文字（读屏用）", "Alt text"],
    fit: ["填充方式", "Fit"], caption: ["图片说明", "Caption"], rounded: ["圆角", "Rounded"], name: ["图标", "Icon"], size: ["大小", "Size"],
    color: ["颜色", "Colour"], text: ["文字", "Text"], level: ["级别", "Level"], weight: ["粗细", "Weight"], list: ["列表样式", "List style"],
    image: ["图片", "Picture"], tabs: ["标签页", "Tabs"], date: ["日期", "Date"], meta: ["附加信息", "Details"], badge: ["状态标签", "Badge"],
    key: ["字段", "Field"], emphasis: ["加粗", "Bold"], sub: ["第二行字段", "Second line"], id: ["字段 ID", "Field ID"], type: ["类型", "Type"],
    required: ["必填", "Required"], hint: ["提示", "Hint"], placeholder: ["占位文字", "Placeholder"], options: ["选项", "Options"], w: ["宽度", "Width"],
    min: ["最小值", "Min"], max: ["最大值", "Max"], fill: ["填充色", "Fill"], stroke: ["线条色", "Line colour"], strokeWidth: ["线宽", "Line width"],
    opacity: ["不透明度", "Opacity"], radius: ["圆角", "Corner radius"], dash: ["虚线", "Dashed"], bg: ["背景", "Background"], pad: ["内边距", "Padding"],
    minH: ["最小高度（行）", "Min height (rows)"], nav: ["导航名称", "Navigation name"], width: ["页面宽度", "Page width"], group: ["导航分组", "Navigation group"],
    hidden: ["在导航中隐藏", "Hidden from navigation"], subtitleSite: ["副标题", "Subtitle"], user: ["当前用户", "Signed-in user"], lang: ["系统语言", "System language"],
    searchOn: ["顶栏搜索框", "Search in the top bar"], notifications: ["通知", "Notifications"],
    nodes: ["步骤", "Steps"], editRoles: ["谁能修改数据（留空 = 能看到的人都可以）", "Who can change data (empty = everyone who sees it)"],
    assignee: ["负责人 / Agent", "Assignee / Agent"], input: ["输入", "Input"], output: ["输出", "Output"], onError: ["出错时", "On error"],
    aggregate: ["汇总方式", "Aggregation"], metric: ["数值字段", "Value field"]
  };
  // the same property means something else inside a list (a workflow step's roles say who may act on it)
  var PL_IN = {nodes: {roles: ["谁能处理此步骤（留空 = 所有人）", "Who can act on this step (empty = anyone)"], kind: ["步骤类型", "Step type"]}};
  function plIn(prop, name) { return PL_IN[prop] && PL_IN[prop][name] ? L2(PL_IN[prop][name]) : pl(name); }
  var EV = {
    _: {none: ["无", "None"], left: ["左", "Left"], center: ["中", "Centre"], right: ["右", "Right"], primary: ["主要", "Primary"], secondary: ["次要", "Secondary"],
        ghost: ["文字按钮", "Text only"], up: ["上升", "Up"], down: ["下降", "Down"], neutral: ["中性", "Neutral"], good: ["好", "Good"], bad: ["差", "Bad"],
        bar: ["柱状图", "Bars"], line: ["折线图", "Line"], area: ["面积图", "Area"], hbar: ["条形图", "Horizontal bars"], donut: ["环形图", "Donut"],
        sum: ["求和", "Sum"], count: ["计数", "Count"], md: ["中", "Medium"], sm: ["小", "Small"], lg: ["大", "Large"], xl: ["特大", "Extra large"], "2xl": ["超大", "Huge"],
        regular: ["常规", "Regular"], medium: ["中等", "Medium"], bold: ["粗", "Bold"], bullet: ["项目符号", "Bullets"], number: ["编号", "Numbered"],
        h1: ["一级标题", "Level 1"], h2: ["二级标题", "Level 2"], h3: ["三级标题", "Level 3"], cover: ["填满（可能裁切）", "Fill (may crop)"],
        contain: ["完整显示", "Show whole"], "default": ["默认", "Default"], subtle: ["浅色", "Subtle"], accent: ["强调色", "Accent"], note: ["便签", "Note"],
        info: ["信息", "Info"], success: ["成功", "Success"], warning: ["警告", "Warning"], danger: ["危险", "Danger"], space: ["空白", "Space"],
        pending: ["待处理", "Pending"], approved: ["已批准", "Approved"], ordered: ["进行中", "In progress"], received: ["已完成", "Done"],
        rejected: ["已拒绝", "Rejected"], surface: ["白底", "Surface"], brand: ["品牌色", "Brand"], s: ["小", "Small"], m: ["中", "Medium"], l: ["大", "Large"],
        narrow: ["窄", "Narrow"], standard: ["标准", "Standard"], back: ["元素后面", "Behind"], front: ["元素前面", "In front"],
        avg: ["平均", "Average"], task: ["任务", "Task"], human: ["人工处理", "Person"], agent: ["Agent 处理", "Agent"], approval: ["审批", "Approval"],
        condition: ["条件分支", "Condition"], parallel: ["并行分支", "Parallel split"], merge: ["合并（等待所有分支）", "Merge (waits for all)"],
        start: ["开始", "Start"], end: ["结束", "End"], stop: ["停止并报告", "Stop and report"], retry: ["重试", "Retry"], manual: ["转人工处理", "Hand to a person"]},
    type: {text: ["单行文字", "Text"], number: ["数字", "Number"], date: ["日期", "Date"], time: ["时间", "Time"], timerange: ["时段", "Time range"],
           select: ["下拉选择", "Drop-down"], radio: ["单选", "Radio buttons"], checkbox: ["复选框", "Checkboxes"], textarea: ["多行文字", "Paragraph"], file: ["文件", "File"]},
    style: {line: ["线", "Line"]}, width: {full: ["全宽", "Full"]}
  };
  var COLORS = {fg: ["正文色", "Text"], muted: ["次要文字", "Muted"], accent: ["强调色", "Accent"], success: ["绿色（成功）", "Success"],
                warning: ["琥珀色（警告）", "Warning"], danger: ["红色（危险）", "Danger"], info: ["蓝色（信息）", "Info"], surface: ["白色（表面）", "Surface"]};
  function L2(pair) { return pair ? pair[B.lang === "en" ? 1 : 0] : ""; }
  function pl(k) { return PL[k] ? L2(PL[k]) : k; }
  function ev(prop, v) { return L2((EV[prop] || {})[v] || EV._[v]) || String(v); }

  // ---------------------------------------------------------------- small form pieces
  function field(label, control, hint, wide) {
    // the label names the control itself, or the first unnamed one inside a composite editor (colour, background, link …)
    var target = /^(INPUT|SELECT|TEXTAREA)$/.test(control.tagName) ? control
      : control.querySelector ? control.querySelector("select:not([aria-label]), input:not([type=hidden]):not([aria-label]), textarea:not([aria-label])") : null;
    var id = (target && target.id) || control.id || fid();
    if (target) target.id = id;
    return el("div", {"class": "pf" + (wide ? " wide" : "")}, el("label", {"for": id, text: label}), control, hint ? el("small", {text: hint}) : null);
  }
  function check(label, on, fn, key) {
    var c = el("input", {type: "checkbox", "data-key": key || null});
    c.checked = !!on;
    c.addEventListener("change", function () { fn(c.checked); });
    return el("label", {"class": "pcheck"}, c, el("span", {text: label}));
  }
  function textIn(v, max, fn, key, multi) {
    var i = el(multi ? "textarea" : "input", {"class": "input", type: multi ? null : "text", maxlength: String(max || 200), "data-key": key || null, rows: multi ? "4" : null});
    i.value = v == null ? "" : String(v);
    i.addEventListener("change", function () { fn(clean(i.value, max, multi)); });
    if (!multi) i.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); i.blur(); } });
    return i;
  }
  function clean(s, max, multi) {
    s = String(s).replace(/\r\n?/g, "\n").replace(/[\x00-\x08\x0b-\x1f\x7f]/g, "");
    if (!multi) s = s.replace(/\n+/g, " ");
    return s.slice(0, max || 4000);
  }
  B.cleanText = clean;
  function sel(values, v, labelOf, fn, key) {
    var s = el("select", {"class": "input", "data-key": key || null}, values.map(function (x) {
      var o = el("option", {value: x, text: labelOf(x)}); if (x === v) o.selected = true; return o;
    }));
    s.addEventListener("change", function () { fn(s.value); });
    return s;
  }
  function numIn(v, min, max, fn, key, step) {
    var i = el("input", {"class": "input", type: "number", min: min == null ? null : String(min), max: max == null ? null : String(max), step: step || "1", "data-key": key || null});
    i.value = v == null ? "" : String(v);
    i.addEventListener("change", function () {
      if (i.value === "") { fn(undefined); return; }
      var n = Number(i.value);
      if (!isFinite(n)) return;
      if (min != null) n = Math.max(min, n);
      if (max != null) n = Math.min(max, n);
      fn(step === "any" ? n : Math.round(n));
    });
    return i;
  }
  // D-111: who can see a page, section, element, column, field or button (none ticked = everyone)
  function rolesEditor(v, fn, doc, key) {
    var roles = (doc && doc.roles) || [], cur = (v || []).slice();
    if (!roles.length) return el("div", {"class": "proles"}, el("small", {"class": "pnote", text: t("rolesNone")}),
      B.btn(t("whoSeesSetup"), {text: t("whoSeesSetup"), act: "roles-setup", on: function () { if (B.app.rolesDialog) B.app.rolesDialog(); }}));
    return el("div", {"class": "proles", role: "group", "aria-label": t("whoSees"), "data-key": key},
      roles.map(function (r) {
        var c = check(r.name, cur.indexOf(r.id) >= 0, function (on) {
          var next = roles.map(function (x) { return x.id; }).filter(function (id) { return id === r.id ? on : cur.indexOf(id) >= 0; });
          fn(next.length ? next : undefined);
        }, key + "." + r.id);
        c.firstChild.setAttribute("aria-label", t("whoSees") + "：" + r.name); // its own name (the group label is not stolen by the first box)
        return c;
      }), el("small", {"class": "pnote", text: t("whoSeesHint")}));
  }
  P.rolesEditor = rolesEditor;
  function head(text, extra) { return el("div", {"class": "phead"}, el("h3", {text: text}), extra || null); }
  function group(title, kids, key, closed) {
    var open = key in OPEN ? OPEN[key] : !closed;
    var d = el("details", {"class": "pgroup", open: open ? true : null});
    d.addEventListener("toggle", function () { OPEN[key] = d.open; });
    d.appendChild(el("summary", {text: title}));
    B.add(d, kids);
    return d;
  }

  // ---------------------------------------------------------------- value editors by registry spec
  function tablesOf(doc) { return (doc.data && doc.data.tables) || {}; }
  function columnsOf(doc, tid) { var tb = tablesOf(doc)[tid]; return tb ? tb.columns : []; }
  var URL_OK = /^(https?:\/\/[^\/\s]+|mailto:[^\s@]+@[^\s@]+)/i;
  function linkEditor(v, fn, key, doc) {
    var mode = !v || !Object.keys(v).length ? "" : v.page ? "page" : "url";
    var box = el("div", {"class": "plink"});
    var m = sel(["", "page", "url"], mode, function (x) { return x === "page" ? t("linkPage") : x === "url" ? t("linkUrl") : t("noLink"); }, function (x) {
      if (x === "") fn(undefined);
      else if (x === "page") fn({page: doc.pages[0].id});
      else { mode = "url"; draw(); }
    }, key + ".mode");
    function draw() {
      B.clear(box); box.appendChild(m);
      if (mode === "page") box.appendChild(sel(doc.pages.map(function (p) { return p.id; }), v.page, function (id) { var p = Ops.page(doc, id); return p.nav || p.title || id; },
        function (id) { fn({page: id}); }, key + ".page"));
      if (mode === "url") {
        var u = el("input", {"class": "input", type: "url", placeholder: "https://", maxlength: "2000", "data-key": key + ".url"});
        u.value = (v && v.url) || "";
        var msg = el("small", {text: t("urlRule")});
        u.addEventListener("change", function () {
          var s = u.value.trim();
          if (!s) { fn(undefined); return; }
          if (!URL_OK.test(s) || /[\s<>"'`\\]/.test(s)) { msg.textContent = t("badUrl", {e: t("urlRule")}); msg.className = "bad"; u.setAttribute("aria-invalid", "true"); return; }
          fn({url: s});
        });
        box.appendChild(u); box.appendChild(msg);
      }
    }
    draw();
    return box;
  }
  function colorEditor(v, fn, key) {
    var hex = /^#[0-9a-fA-F]{6}$/.test(v || "");
    var vals = [""].concat(Object.keys(COLORS)).concat(["#"]);
    var box = el("div", {"class": "pcolor"});
    var s = sel(vals, hex ? "#" : (v || ""), function (x) { return x === "" ? t("defaultOpt") : x === "#" ? t("custom") : L2(COLORS[x]); }, function (x) {
      if (x === "#") fn(hex ? v : "#2563eb"); else fn(x);
    }, key);
    box.appendChild(s);
    if (hex) {
      var c = el("input", {type: "color", "aria-label": t("custom"), "data-key": key + ".hex"});
      c.value = v.toLowerCase();
      c.addEventListener("change", function () { fn(c.value); });
      box.appendChild(c);
    }
    return box;
  }
  function iconEditor(v, fn, key) {
    var b = el("button", {"class": "btn picon", type: "button", "data-key": key, title: t("chooseIcon")}, v ? B.siteIcon(v) : icon("x"), el("span", {text: v || t("noIcon")}));
    b.addEventListener("click", function () { P.iconPicker(v, fn); });
    return b;
  }
  P.iconPicker = function (cur, fn) {
    var names = B.SR.icons().slice().sort();
    var q = el("input", {"class": "input", type: "search", placeholder: "search / 搜索", "aria-label": t("chooseIcon")});
    var grid = el("div", {"class": "icongrid", role: "listbox", "aria-label": t("chooseIcon")});
    var dlg;
    function draw() {
      B.clear(grid);
      var f = q.value.trim().toLowerCase();
      [""].concat(names).filter(function (n) { return !f || n.indexOf(f) >= 0; }).forEach(function (n) {
        grid.appendChild(el("button", {"class": "btn" + (n === (cur || "") ? " on" : ""), type: "button", title: n || t("noIcon"), "aria-label": n || t("noIcon"),
          onclick: function () { fn(n); dlg.close(); }}, n ? B.siteIcon(n) : icon("x")));
      });
    }
    q.addEventListener("input", draw);
    draw();
    dlg = B.dialog(t("chooseIcon"), el("div", null, q, grid), [{label: t("cancel")}], {wide: true});
  };
  function imageEditor(v, fn, key) {
    var box = el("div", {"class": "pimage"});
    var file = el("input", {type: "file", accept: "image/png,image/jpeg,image/webp", "class": "sr-only", "data-key": key + ".file", tabindex: "-1"});
    var m = /^asset:(.+)$/.exec(v || "");
    if (m) box.appendChild(el("img", {src: "/p/design-session/assets/" + m[1], alt: ""}));
    var up = el("button", {"class": "btn", type: "button", "data-key": key}, icon("image"), el("span", {text: t("upload")}));
    up.addEventListener("click", function () { file.click(); });
    file.addEventListener("change", function () {
      var f = file.files && file.files[0];
      if (!f) return;
      if (f.size > 3 * 1024 * 1024) { B.toast(t("imageRule"), true); return; }
      var r = new FileReader();
      up.disabled = true; up.lastChild.textContent = t("uploading");
      r.onload = function () {
        B.act("asset-upload", {data: String(r.result)}).then(function (res) { fn(res.src); }, function (e) { B.toast(e.message, true); up.disabled = false; up.lastChild.textContent = t("upload"); });
      };
      r.readAsDataURL(f);
    });
    box.appendChild(up); box.appendChild(file);
    if (v) box.appendChild(B.btn(t("removeImage"), {icon: "trash", on: function () { fn(""); }}));
    box.appendChild(el("small", {text: t("imageRule")}));
    return box;
  }
  // one property value; `ctx` = {doc, block, key}
  function editor(spec, v, fn, ctx, prop) {
    var key = ctx.key;
    switch (spec.kind) {
      case "text": return textIn(v, spec.max, fn, key, spec.max >= 1000);
      case "enum": return sel(spec.values, v === undefined ? spec.values[0] : v, function (x) { return ev(prop, x); }, fn, key);
      case "int": return numIn(v, spec.min, spec.max, fn, key);
      case "num": return numIn(v, spec.min > -1e14 ? spec.min : null, spec.max < 1e14 ? spec.max : null, fn, key, "any");
      case "bool": return check(pl(prop), v, fn, key);
      case "color": return colorEditor(v, fn, key);
      case "link": return linkEditor(v, fn, key, ctx.doc);
      case "icon": return iconEditor(v, fn, key);
      case "image": return imageEditor(v, fn, key);
      case "ref": {
        var ids = Object.keys(tablesOf(ctx.doc));
        return sel([""].concat(ids), v || "", function (x) { return x ? (tablesOf(ctx.doc)[x].name || x) : t("none"); }, function (x) { fn(x || undefined); }, key);
      }
      case "key": {
        var src = ctx.block && ctx.block.props && (ctx.block.props.source || ctx.block.props.target);
        var cols = src ? columnsOf(ctx.doc, src) : [];
        if (cols.length && prop !== "id") return sel([""].concat(cols.map(function (c) { return c.key; })), v || "", function (x) {
          if (!x) return t("none");
          var c = cols.filter(function (q) { return q.key === x; })[0];
          return (c && c.label ? c.label + " · " : "") + x;
        }, function (x) { fn(x || undefined); }, key);
        var ki = el("input", {"class": "input", type: "text", maxlength: "40", pattern: "[A-Za-z_][A-Za-z0-9_]*", "data-key": key});
        ki.value = v || "";
        ki.addEventListener("change", function () { if (!ki.value || /^[A-Za-z_][A-Za-z0-9_]{0,39}$/.test(ki.value)) fn(ki.value || undefined); });
        return ki;
      }
      case "date": { var d = el("input", {"class": "input", type: "date", "data-key": key}); d.value = v || ""; d.addEventListener("change", function () { fn(d.value || undefined); }); return d; }
      case "month": { var mo = el("input", {"class": "input", type: "month", "data-key": key}); mo.value = v || ""; mo.addEventListener("change", function () { fn(mo.value || undefined); }); return mo; }
      case "nums": {
        var ni = el("input", {"class": "input", type: "text", "data-key": key, inputmode: "decimal"});
        ni.value = (v || []).map(function (x) { return x == null ? "" : x; }).join(", ");
        ni.addEventListener("change", function () {
          var arr = ni.value.split(/[,，\s]+/).filter(function (x) { return x !== ""; }).map(Number).filter(function (x) { return isFinite(x); }).slice(0, spec.max);
          fn(arr.length ? arr : undefined);
        });
        return ni;
      }
      case "list": return listEditor(spec, v || [], fn, ctx, prop);
      case "roles": return rolesEditor(v, fn, ctx.doc, key);
    }
    return el("span", {text: JSON.stringify(v)});
  }
  // a list: rows that can be dragged (or moved with Alt+↑/↓ on the handle), added and removed
  var DRAG = null;
  function listEditor(spec, arr, fn, ctx, prop) {
    var key = ctx.key, box = el("div", {"class": "plist", "data-key": key});
    var item = spec.item, dict = item.kind === undefined || typeof item.kind === "object"; // a workflow step has a field named “kind”
    if (!dict && item.kind === "text") { // a list of short texts (form options): one per line
      return textIn(arr.join("\n"), item.max * spec.max, function (s) {
        fn(s.split("\n").map(function (x) { return x.trim().slice(0, item.max); }).filter(Boolean).slice(0, spec.max));
      }, key, true);
    }
    function move(i, j) { if (j < 0 || j >= arr.length) return; var a = clone(arr); var x = a.splice(i, 1)[0]; a.splice(j, 0, x); fn(a, {focusKey: key + "." + j + ".grip"}); }
    arr.forEach(function (it, i) {
      var k = key + "." + i, open = !!OPEN[k];
      var grip = el("button", {"class": "grip", type: "button", draggable: "true", "data-key": k + ".grip", title: t("dragToSort") + " (Alt+↑/↓)", "aria-label": t("dragToSort") + " " + (i + 1)}, icon("grip"));
      grip.addEventListener("keydown", function (e) { if (e.altKey && e.key === "ArrowUp") { e.preventDefault(); move(i, i - 1); } if (e.altKey && e.key === "ArrowDown") { e.preventDefault(); move(i, i + 1); } });
      grip.addEventListener("dragstart", function (e) { DRAG = {key: key, i: i}; e.dataTransfer.effectAllowed = "move"; try { e.dataTransfer.setData("text/plain", String(i)); } catch (x) { /* old engines */ } });
      var row = el("div", {"class": "prow" + (open ? " open" : ""), "data-i": String(i)});
      row.addEventListener("dragover", function (e) { if (DRAG && DRAG.key === key) { e.preventDefault(); row.classList.add("over"); } });
      row.addEventListener("dragleave", function () { row.classList.remove("over"); });
      row.addEventListener("drop", function (e) { e.preventDefault(); row.classList.remove("over"); if (DRAG && DRAG.key === key && DRAG.i !== i) move(DRAG.i, i); DRAG = null; });
      var main = el("div", {"class": "pmain"});
      var rest = el("div", {"class": "prest"});
      function setK(name, val) { var a = clone(arr); if (val === undefined || val === "") delete a[i][name]; else a[i][name] = val; fn(a); }
      if (dict) {
        var keys = Object.keys(item);
        var primary = rowPrimary(prop, keys);
        primary.forEach(function (name) {
          var c = prop === "fields" && name === "w" ? widthSel(it.w, function (val) { setK("w", val); }, k + ".w")
            : prop === "edges" && (name === "from" || name === "to") ? stepSel(ctx.block, it[name], function (val) { setK(name, val); }, k + "." + name)
            : editor(item[name], it[name], function (val) { setK(name, val); }, {doc: ctx.doc, block: ctx.block, key: k + "." + name}, name);
          if (prop === "columns" && name === "label" && c.tagName === "INPUT") { // the table's own column name shows until it is renamed
            var srcT = ctx.block && ctx.block.props && ctx.block.props.source;
            var dc = srcT ? columnsOf(ctx.doc, srcT).filter(function (q) { return q.key === it.key; })[0] : null;
            if (dc && dc.label) c.placeholder = dc.label;
          }
          if (c.tagName === "LABEL") main.appendChild(c); else { c.setAttribute("aria-label", plIn(prop, name) + " " + (i + 1)); c.classList.add("pinline"); c.title = plIn(prop, name); main.appendChild(c); }
        });
        keys.filter(function (n) { return primary.indexOf(n) < 0 && visibleIn(prop, n, it); }).forEach(function (name) {
          var c = editor(item[name], it[name], function (val) { setK(name, val); }, {doc: ctx.doc, block: ctx.block, key: k + "." + name}, name);
          rest.appendChild(item[name].kind === "bool" ? c : field(plIn(prop, name), c));
        });
      } else {
        main.appendChild(editor(item, it, function (val) { var a = clone(arr); a[i] = val; fn(a); }, {doc: ctx.doc, block: ctx.block, key: k}, prop));
      }
      var more = rest.childNodes.length ? el("button", {"class": "btn icon ghost", type: "button", "aria-expanded": String(open), title: t("moreSettings"), "aria-label": t("moreSettings") + " " + (i + 1),
        onclick: function () { OPEN[k] = !OPEN[k]; row.classList.toggle("open", OPEN[k]); more.setAttribute("aria-expanded", String(OPEN[k])); }}, icon("chevDown")) : null;
      var del = el("button", {"class": "btn icon ghost", type: "button", title: t("removeItem"), "aria-label": t("removeItem") + " " + (i + 1), "data-key": k + ".del",
        onclick: function () { var a = clone(arr); a.splice(i, 1); fn(a); }}, icon("x"));
      row.appendChild(el("div", {"class": "pline"}, grip, main, more, del));
      if (rest.childNodes.length) row.appendChild(rest);
      box.appendChild(row);
    });
    if (arr.length < spec.max) box.appendChild(el("button", {"class": "btn add", type: "button", "data-key": key + ".add", onclick: function () {
      var a = clone(arr); a.push(newItem(prop, item, ctx, a.length)); OPEN[key + "." + (a.length - 1)] = true; fn(a, {focusKey: key + "." + (a.length - 1) + "." + rowPrimary(prop, Object.keys(item))[0]});
    }}, icon("plus"), el("span", {text: t("addItem")})));
    if (prop === "fields") box.appendChild(el("small", {text: t("fieldsHint")}));
    return box;
  }
  // a connection's ends are chosen from the workflow's steps (a name typed elsewhere stays selectable)
  function stepSel(block, v, fn, key) {
    var p = (block && block.props) || {}, names = [];
    (p.nodes || []).forEach(function (n) { if (n.name && names.indexOf(n.name) < 0) names.push(n.name); });
    (p.edges || []).forEach(function (e) { [e.from, e.to].forEach(function (x) { if (x && names.indexOf(x) < 0) names.push(x); }); });
    if (!names.length) return textIn(v, 80, fn, key);
    return sel([""].concat(names), v || "", function (x) { return x || "—"; }, function (x) { fn(x || undefined); }, key);
  }
  function rowPrimary(prop, keys) {
    if (prop === "fields") return ["label", "type", "w", "required"];
    if (prop === "columns") return ["key", "label"];
    if (prop === "nodes") return ["name", "kind"];
    if (prop === "edges") return ["from", "to", "label"];
    if (prop === "segments") return ["label", "value"];
    var first = ["label", "title", "text"].filter(function (k) { return keys.indexOf(k) >= 0; })[0];
    return first ? [first] : [keys[0]];
  }
  function hasRoles() { var d = B.app && B.app.S.doc; return !!(d && (d.roles || []).length); }
  function visibleIn(prop, name, it) {
    if (name === "roles" && !hasRoles()) return false; // columns, fields, buttons: only once the system has roles
    if (prop === "fields") {
      if (["optionsSource", "valueKey", "filterKey", "filterValue"].includes(name)) return it.type === "select";
      if (name === "options") return ["select", "radio", "checkbox"].indexOf(it.type) >= 0;
      if (name === "min" || name === "max") return it.type === "number";
    }
    return true;
  }
  function newItem(prop, item, ctx, n) {
    var zh = ctx.doc.lang !== "en";
    if (prop === "fields") return {id: "field_" + Math.random().toString(16).slice(2, 6), label: zh ? "新字段" : "New field", type: "text", w: 6};
    if (prop === "columns") { var cols = columnsOf(ctx.doc, ctx.block.props.source); var c = cols[n % Math.max(1, cols.length)]; return c ? {key: c.key, label: c.label} : {key: "col" + n}; }
    if (prop === "tabs") return {label: zh ? "新标签" : "New tab", text: ""};
    if (prop === "nodes") return {name: (zh ? "步骤 " : "Step ") + (n + 1), kind: "task"};
    if (prop === "edges") { var ns = (ctx.block.props.nodes || []), last = ns[ns.length - 1]; return {from: last ? last.name : "", to: ""}; }
    if (prop === "actions") return {label: zh ? "按钮" : "Button", style: "secondary"};
    if (prop === "items") return Object.keys(item).indexOf("title") >= 0 ? {title: zh ? "新条目" : "New item"} : {label: zh ? "名称" : "Label", value: "0"};
    if (prop === "segments") return {label: zh ? "分段" : "Part", value: 1};
    if (prop === "notifications") return {title: zh ? "新通知" : "New notification", meta: ""};
    var o = {};
    Object.keys(item).forEach(function (k) { if (item[k].kind === "text") o[k] = ""; });
    return o;
  }
  // the form field width control shows fractions of the form's 12 columns
  function widthSel(v, fn, key) {
    var vals = ["3", "4", "6", "8", "12"], lab = {"3": "width4", "4": "width3", "6": "width2", "8": "width23", "12": "width1"};
    var cur = String(v || 12);
    if (vals.indexOf(cur) < 0) vals.push(cur);
    var s = sel(vals, cur, function (x) { return lab[x] ? t(lab[x]) : x + "/12"; }, function (x) { fn(Number(x)); }, key);
    s.title = t("fieldsHint");
    return s;
  }

  // ---------------------------------------------------------------- panels
  P.render = function (box) {
    var A = B.app, S = A.S, doc = S.doc;
    var focus = document.activeElement && box.contains(document.activeElement) ? document.activeElement.getAttribute("data-key") : null;
    var scroll = box.scrollTop;
    B.clear(box);
    if (!doc) return;
    var items = A.selItems();
    if (items.length === 1 && items[0].kind === "block") blockPanel(box, items[0]);
    else if (items.length === 1 && items[0].kind === "deco") decoPanel(box, items[0]);
    else if (items.length > 1) multiPanel(box, items);
    else if (S.sec && Ops.sec(doc, S.sec)) secPanel(box, Ops.sec(doc, S.sec));
    else pagePanel(box);
    box.scrollTop = scroll;
    var want = P.focusKey || focus;
    P.focusKey = null;
    if (want) { var f = box.querySelector('[data-key="' + want.replace(/"/g, "") + '"]'); if (f) f.focus(); }
  };
  function setProp(id, name, val, extra) {
    if (extra && extra.focusKey) P.focusKey = extra.focusKey; // the panel re-renders inside commit: say first where focus goes
    B.app.commit(function (doc) {
      var f = Ops.find(doc, id);
      if (!f) return;
      if (val === undefined || val === null || (val === "" && f.item.type !== "image" && name !== "text")) delete f.item.props[name];
      else f.item.props[name] = val;
      if (name === "source" && f.item.type === "table") {
        f.item.props.columns = columnsOf(doc, val).slice(0, 6).map(function (c, i) { return i ? {key: c.key} : {key: c.key, emphasis: true}; });
      }
      if (name === "source" && f.item.type === "chart") {
        var cols = columnsOf(doc, val);
        var tx = cols.filter(function (c) { return c.type !== "number"; })[0], num = cols.filter(function (c) { return c.type === "number"; });
        if (tx) f.item.props.x = tx.key; else delete f.item.props.x;
        if (num[0]) f.item.props.y = num[0].key; else delete f.item.props.y;
        delete f.item.props.target;
      }
    }, t("props") + " · " + pl(name));
  }
  function common(box, f, isDeco) {
    var A = B.app, it = f.item, dev = A.S.dev;
    var nm = textIn(it.name || "", 100, function (v) { A.commit(function (doc) { var g = Ops.find(doc, it.id); if (v) g.item.name = v; else delete g.item.name; }, t("name")); }, "name");
    box.appendChild(field(t("name"), nm, t("nameHint")));
    var vis = el("div", {"class": "pvis", role: "group", "aria-label": t("visibility")}, el("span", {"class": "plab", text: t("visibility")}),
      ["desktop", "tablet", "mobile"].map(function (d) {
        return check(t(d), (it.hidden || []).indexOf(d) < 0, function (on) { A.setHidden([it.id], d, !on); }, "vis." + d);
      }));
    box.appendChild(vis);
    box.appendChild(check(t("lock"), it.locked, function (on) { A.setLocked([it.id], on); }, "locked"));
    if (!isDeco && hasRoles()) box.appendChild(field(t("whoSees"), rolesEditor(it.roles, function (v) {
      A.commit(function (doc) { var g = Ops.find(doc, it.id).item; if (v) g.roles = v; else delete g.roles; }, t("whoSees"));
    }, A.S.doc, "roles")));
    if (!isDeco) {
      var p = A.placeOf(it.id) || {x: 0, y: 0, w: 1, h: 1};
      var pos = el("div", {"class": "pgrid4"},
        field(t("xLabel"), numIn(p.x + 1, 1, 24, function (v) { A.setPlace(it.id, {x: (v || 1) - 1}); }, "pos.x")),
        field(t("yLabel"), numIn(p.y, 0, 4000, function (v) { A.setPlace(it.id, {y: v || 0}); }, "pos.y")),
        field(t("wLabel"), numIn(p.w, 1, 24, function (v) { A.setPlace(it.id, {w: v || 1}); }, "pos.w")),
        field(t("hLabel"), numIn(p.h, 1, 600, function (v) { A.setPlace(it.id, {h: v || 1}); }, "pos.h")));
      var own = Ops.hasOwn(f.sec, dev);
      box.appendChild(group(t("position") + " · " + t(dev), [pos, dev === "desktop" ? null : el("small", {"class": "pnote", text: own ? t("ownLayout", {d: t(dev)}) : t("autoLayout", {d: t(dev)})})], "g.pos"));
    }
  }
  function blockPanel(box, sel1) {
    var A = B.app, S = A.S, doc = S.doc, f = Ops.find(doc, sel1.id), b = f.item, spec = S.reg.blocks[b.type];
    box.appendChild(head(B.L(spec.label), el("span", {"class": "ptype", text: b.type})));
    if (b.locked) box.appendChild(el("p", {"class": "pnote", text: t("lockedNoMove")}));
    var specs = spec.props, main = [], more = [];
    Object.keys(specs).forEach(function (name) {
      if (name === "editRoles" && !hasRoles()) return; // data permissions only once the system has account types
      var sp = specs[name], v = b.props[name];
      var c = editor(sp, v, function (val, extra) { setProp(b.id, name, val, extra); }, {doc: doc, block: b, key: "prop." + name}, name);
      var node = sp.kind === "bool" ? c : sp.kind === "list" ? group(pl(name) + " (" + (v || []).length + ")", c, "g." + b.type + "." + name) : field(pl(name), c);
      (isMain(b.type, name) ? main : more).push(node);
    });
    main.forEach(function (n) { box.appendChild(n); });
    if (more.length) box.appendChild(group(t("moreSettings"), more, "g.more." + b.type, true));
    if (["table", "chart", "calendar", "tasks"].indexOf(b.type) >= 0) box.appendChild(el("p", {"class": "pnote", text: t("sampleNote")}));
    if (b.type === "table" && b.props.ownRows) box.appendChild(el("p", {"class": "pnote", text: t("ownRowsNote")}));
    box.appendChild(el("hr"));
    common(box, f, false);
    actionsRow(box);
  }
  var MAIN = {
    header: ["title", "subtitle", "actions"], heading: ["text", "level", "align"], text: ["text", "size", "weight", "align", "list"],
    kpi: ["label", "source", "aggregate", "metric", "value", "note", "trend", "tone"], summary: ["title", "items"], list: ["title", "items", "linkLabel", "link"],
    workflow: ["title", "nodes", "edges"], matches: ["title", "source"], table: ["title", "source", "columns", "search", "filter"], chart: ["title", "kind", "source", "x", "y"], form: ["title", "fields", "submitLabel", "target"],
    button: ["label", "style", "link", "icon", "align"], calendar: ["title", "source", "month"], tasks: ["title", "source"],
    image: ["src", "alt", "fit", "caption"], icon: ["name", "size", "color", "label"], card: ["title", "text", "tone", "image", "link", "linkLabel"],
    tabs: ["tabs"], notice: ["title", "text", "tone", "date"], divider: ["style"]
  };
  function isMain(type, name) { return (MAIN[type] || []).indexOf(name) >= 0; }
  function actionsRow(box) {
    var A = B.app;
    box.appendChild(el("div", {"class": "pactions"},
      B.btn(t("duplicate"), {icon: "copy", text: t("duplicate"), on: A.duplicate, act: "dup"}),
      B.btn(t("del"), {icon: "trash", text: t("del"), cls: "danger-text", on: A.removeSel, act: "del"})));
  }
  function decoPanel(box, sel1) {
    var A = B.app, S = A.S, doc = S.doc, f = Ops.find(doc, sel1.id), d = f.item, dev = S.dev;
    box.appendChild(head(t("deco") + " · " + t(d.kind)));
    var p = d.place[dev] || d.place.desktop;
    function setP(k, v) { A.commit(function (dd) { var g = Ops.find(dd, d.id).item; var q = clone(g.place[dev] || g.place.desktop); q[k] = v; if (k === "r" && !v) delete q.r; g.place[dev] = q; }, t("position")); }
    box.appendChild(group(t("position") + " · " + t(dev), el("div", {"class": "pgrid4"},
      field("X (%)", numIn(Math.round(p.x * 10) / 10, -100, 200, function (v) { setP("x", v || 0); }, "dpos.x", "any")),
      field("Y (px)", numIn(Math.round(p.y), -2000, 40000, function (v) { setP("y", v || 0); }, "dpos.y")),
      field("W (%)", numIn(Math.round(p.w * 10) / 10, 0.1, 400, function (v) { setP("w", v || 1); }, "dpos.w", "any")),
      field("H (px)", numIn(Math.round(p.h), 1, 8000, function (v) { setP("h", v || 1); }, "dpos.h")),
      field(t("rot"), numIn(p.r || 0, -360, 360, function (v) { setP("r", v || 0); }, "dpos.r"))), "g.dpos"));
    var st = d.style || {};
    function setS(k, v) { A.commit(function (dd) { var g = Ops.find(dd, d.id).item; g.style = g.style || {}; if (v === undefined || v === "") delete g.style[k]; else g.style[k] = v; }, t("style")); }
    var styles = [];
    if (d.kind === "rect" || d.kind === "ellipse" || d.kind === "path") styles.push(field(pl("fill"), colorEditor(st.fill, function (v) { setS("fill", v); }, "st.fill")));
    styles.push(field(pl("stroke"), colorEditor(st.stroke, function (v) { setS("stroke", v); }, "st.stroke")));
    styles.push(field(pl("strokeWidth"), numIn(st.strokeWidth, 0, 40, function (v) { setS("strokeWidth", v); }, "st.sw")));
    var op = el("input", {type: "range", min: "0", max: "1", step: "0.05", "data-key": "st.op"});
    op.value = typeof st.opacity === "number" ? st.opacity : 1;
    op.addEventListener("change", function () { setS("opacity", Number(op.value)); });
    styles.push(field(pl("opacity"), op));
    if (d.kind === "rect") styles.push(field(pl("radius"), numIn(st.radius, 0, 400, function (v) { setS("radius", v); }, "st.r")));
    styles.push(check(pl("dash"), st.dash, function (on) { setS("dash", on || undefined); }, "st.dash"));
    box.appendChild(group(t("style"), styles, "g.dstyle"));
    box.appendChild(field(t("layer"), sel(["back", "front"], d.layer || "back", function (x) { return x === "front" ? t("layerFront") : t("layerBack"); }, function (x) {
      A.commit(function (dd) { Ops.find(dd, d.id).item.layer = x; }, t("layer"));
    }, "layer")));
    box.appendChild(el("div", {"class": "pactions"},
      B.btn(t("toFront"), {icon: "up", on: function () { A.zOrder("front"); }}), B.btn(t("forward"), {icon: "chevRight", on: function () { A.zOrder("forward"); }}),
      B.btn(t("backward"), {icon: "chevDown", on: function () { A.zOrder("backward"); }}), B.btn(t("toBack"), {icon: "down", on: function () { A.zOrder("back"); }})));
    box.appendChild(el("hr"));
    common(box, f, true);
    actionsRow(box);
  }
  function multiPanel(box, items) {
    var A = B.app;
    box.appendChild(head(t("selected", {n: items.length})));
    var al = [["alignLeft", "left"], ["alignCenter", "center"], ["alignRight", "right"], ["alignTop", "top"], ["alignMiddle", "middle"], ["alignBottom", "bottom"]];
    box.appendChild(group(t("align"), el("div", {"class": "ptools"},
      al.map(function (a) { return B.btn(t(a[0]), {icon: a[0], on: function () { A.align(a[1]); }, act: "align-" + a[1]}); }),
      B.btn(t("distH"), {icon: "distH", on: function () { A.distribute("h"); }, act: "dist-h"}),
      B.btn(t("distV"), {icon: "distV", on: function () { A.distribute("v"); }, act: "dist-v"})), "g.align"));
    var grouped = A.selGroup();
    box.appendChild(el("div", {"class": "pactions"},
      grouped ? B.btn(t("ungroup"), {icon: "group", text: t("ungroup"), kbd: "Ctrl+Shift+G", on: A.ungroup, act: "ungroup"})
              : B.btn(t("group"), {icon: "group", text: t("group"), kbd: "Ctrl+G", on: A.group, act: "group"}),
      B.btn(t("lock"), {icon: "lock", text: t("lock"), on: function () { A.setLocked(items.map(function (x) { return x.id; }), true); }}),
      B.btn(t("unlock"), {icon: "unlock", text: t("unlock"), on: function () { A.setLocked(items.map(function (x) { return x.id; }), false); }})));
    actionsRow(box);
  }
  function bgEditor(v, fn, key) {
    var hex = /^#/.test(v || "");
    var box = el("div", {"class": "pcolor"});
    box.appendChild(sel(["none", "subtle", "surface", "accent", "brand", "#"], hex ? "#" : (v || "none"), function (x) { return x === "#" ? t("custom") : ev("bg", x); },
      function (x) { fn(x === "#" ? (hex ? v : "#f1f5f9") : x); }, key));
    if (hex) { var c = el("input", {type: "color", "aria-label": t("custom"), "data-key": key + ".hex"}); c.value = v; c.addEventListener("change", function () { fn(c.value); }); box.appendChild(c); }
    return box;
  }
  function secPanel(box, f) {
    var A = B.app, S = A.S, s = f.sec, dev = S.dev;
    box.appendChild(head(t("secProps") + " · " + (s.name || "")));
    function setSec(k, v) { A.commit(function (doc) { var g = Ops.sec(doc, s.id).sec; if (v === undefined || v === "" || (k === "bg" && v === "none") || (k === "pad" && v === "none")) delete g[k]; else g[k] = v; }, t("secProps")); }
    box.appendChild(field(t("name"), textIn(s.name || "", 100, function (v) { setSec("name", v); }, "sec.name")));
    box.appendChild(field(pl("bg"), bgEditor(s.bg || "none", function (v) { setSec("bg", v); }, "sec.bg")));
    box.appendChild(field(pl("pad"), sel(["none", "s", "m", "l"], s.pad || "none", function (x) { return ev("pad", x); }, function (v) { setSec("pad", v); }, "sec.pad")));
    box.appendChild(field(pl("minH"), numIn(s.minH, 0, 600, function (v) { setSec("minH", v); }, "sec.minH")));
    if (hasRoles()) box.appendChild(field(t("whoSees"), rolesEditor(s.roles, function (v) { setSec("roles", v); }, S.doc, "sec.roles")));
    if (dev !== "desktop") {
      var own = Ops.hasOwn(s, dev);
      box.appendChild(el("p", {"class": "pnote", text: own ? t("ownLayout", {d: t(dev)}) : t("autoLayout", {d: t(dev)})}));
      if (own) box.appendChild(B.btn(t("resetDevice", {d: t(dev)}), {text: t("resetDevice", {d: t(dev)}), on: function () { A.resetDevice(s.id); }, act: "reset-device"}));
    }
    box.appendChild(el("div", {"class": "pactions"},
      B.btn(t("moveUp"), {icon: "up", on: function () { A.moveSection(s.id, -1); }, disabled: f.index === 0, act: "sec-up"}),
      B.btn(t("moveDown"), {icon: "down", on: function () { A.moveSection(s.id, 1); }, disabled: f.index === f.page.sections.length - 1, act: "sec-down"}),
      B.btn(t("dupSection"), {icon: "copy", on: function () { A.dupSection(s.id); }, act: "sec-dup"}),
      B.btn(t("delSection"), {icon: "trash", cls: "danger-text", on: function () { A.delSection(s.id); }, act: "sec-del"})));
    box.appendChild(el("p", {"class": "pnote", text: t("insertHint")}));
  }
  function pagePanel(box) {
    var A = B.app, S = A.S, doc = S.doc, pg = Ops.page(doc, S.page);
    box.appendChild(el("p", {"class": "pnote", text: t("nothingSel")}));
    if (pg) {
      box.appendChild(head(t("pageProps") + " · " + (pg.nav || pg.title)));
      function setPg(k, v) { A.commit(function (d) { var g = Ops.page(d, pg.id); if (v === undefined || v === "" || v === false) delete g[k]; else g[k] = v; if (k === "title" && !g.nav && !v) g.nav = pg.nav || pg.title; }, t("pageProps")); }
      box.appendChild(field(pl("title"), textIn(pg.title || "", 120, function (v) { setPg("title", v); }, "page.title")));
      box.appendChild(field(pl("nav"), textIn(pg.nav || "", 60, function (v) { setPg("nav", v || pg.title || "Page"); }, "page.nav")));
      box.appendChild(field(pl("icon"), iconEditor(pg.icon || "page", function (v) { setPg("icon", v || "page"); }, "page.icon")));
      box.appendChild(field(pl("width"), sel(["narrow", "standard", "full"], pg.width || "standard", function (x) { return ev("width", x); }, function (v) { setPg("width", v); }, "page.width")));
      box.appendChild(field(pl("bg"), bgEditor(pg.bg || "none", function (v) { setPg("bg", v === "none" ? undefined : v); }, "page.bg")));
      if (B.themes().length) box.appendChild(field(t("pageTheme"), sel([""].concat(B.themes().map(function (x) { return x.id; })), pg.theme || "",
        function (x) { return x ? B.themeName(x) : t("followSite") + " · " + (doc.theme ? B.themeName(doc.theme) : t("noStyleShort")); }, function (v) { A.setTheme(v || null, "page"); }, "page.theme")));
      if ((doc.groups || []).length) box.appendChild(field(pl("group"), sel([""].concat(doc.groups.map(function (g) { return g.id; })), pg.group || "",
        function (x) { return x ? (doc.groups.filter(function (g) { return g.id === x; })[0] || {}).label || x : t("noGroup"); }, function (v) { setPg("group", v || undefined); }, "page.group")));
      box.appendChild(field(t("whoSees"), rolesEditor(pg.roles, function (v) { setPg("roles", v); }, doc, "page.roles")));
      box.appendChild(check(pl("hidden"), pg.hidden, function (on) { setPg("hidden", on || undefined); }, "page.hidden"));
      box.appendChild(check(t("setHome"), doc.home === pg.id, function (on) { if (on) A.commit(function (d) { d.home = pg.id; }, t("setHome")); else P.render(box); }, "page.home"));
    }
    var site = [];
    function setSite(k, v) { A.commit(function (d) { d[k] = v; }, t("siteProps")); }
    site.push(field(t("blankName"), textIn(doc.name || "", 80, function (v) { setSite("name", v); }, "site.name")));
    site.push(field(pl("subtitleSite"), textIn(doc.subtitle || "", 160, function (v) { setSite("subtitle", v); }, "site.subtitle")));
    site.push(field(pl("user"), textIn(doc.user || "", 80, function (v) { setSite("user", v); }, "site.user")));
    if (B.themes().length) site.push(field(t("siteTheme"), sel([""].concat(B.themes().map(function (x) { return x.id; })), doc.theme || "",
      function (x) { return B.themeName(x || null); }, function (v) { A.setTheme(v || null, "site"); }, "site.theme")));
    site.push(field(pl("lang"), sel(["zh", "en"], doc.lang || "zh", function (x) { return x === "en" ? "English" : "中文"; }, function (v) { setSite("lang", v); }, "site.lang"), t("siteLangHint")));
    var srch = doc.search || {enabled: false, placeholder: ""};
    site.push(check(pl("searchOn"), srch.enabled, function (on) { A.commit(function (d) { d.search = {enabled: on, placeholder: (d.search || {}).placeholder || ""}; }, t("siteProps")); }, "site.search"));
    if (srch.enabled) site.push(field(pl("searchPlaceholder"), textIn(srch.placeholder || "", 120, function (v) { A.commit(function (d) { d.search = {enabled: true, placeholder: v}; }, t("siteProps")); }, "site.searchPh")));
    site.push(group(pl("notifications") + " (" + (doc.notifications || []).length + ")", listEditor({kind: "list", max: 20, item: {title: {kind: "text", max: 200}, meta: {kind: "text", max: 200}}},
      doc.notifications || [], function (a) { A.commit(function (d) { d.notifications = a; }, pl("notifications")); }, {doc: doc, key: "site.notes"}, "notifications"), "g.notes", true));
    box.appendChild(group(t("siteProps"), site, "g.site", true)); // set once, rarely changed: folded until opened
  }
})();
