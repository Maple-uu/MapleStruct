/* MapleStruct — the system builder (Phase 08.2): build a management
   system (or a website) like a slide deck.
   The canvas is the real renderer in an iframe (same origin); selection, handles and guides are drawn inside it.
   Blocks snap to the section's 24-column grid (8 px rows) and never overlap: what is placed on top pushes the rest down.
   Decorations are free. Text is edited in place (double-click). Every change is one undo step, autosaved as a draft;
   nothing becomes a version until the user proposes it, and only the user approves it. */
(function () {
  "use strict";
  var B = window.ADEB, el = B.el, $ = B.$, $$ = B.$$, clone = B.clone, clamp = B.clamp, icon = B.icon, t = B.t, Ops = B.Ops, RL = B.RL, RD = B.RD;
  var DEVW = {desktop: 1280, tablet: 820, mobile: 390}, ROW = RL.ROW, COLS = RL.COLS;
  var Q = new URLSearchParams(location.search);
  var S = {doc: null, reg: null, page: null, dev: "desktop", sel: [], sec: null, zoom: "fit", z: 1, preview: false,
           scenario: Q.get("scenario") || "lab", siteLang: Q.get("lang") === "en" ? "en" : "zh", left: "pages",
           savedAt: null, saving: false, saveErr: null, dirty: false, hasDraft: false, origin: null, clip: null, editing: null,
           bars: {}, recovered: null, baseChanged: null, full: false, role: null,
           right: (function () { try { return localStorage.getItem("ade.builder.right") === "ai" ? "ai" : "props"; } catch (e) { return "props"; } })()};
  var H = new B.History(2000);
  var F = null, FD = null, FR = null, D = null, RO = null;
  var A = B.app = {S: S, H: H};
  window.MAPLESTRUCT_BUILDER = {S: S, H: H, A: A, doc: function () { return S.doc; }};

  // ================================================================ chrome
  function buildTop() {
    var top = B.clear($("#top"));
    top.appendChild(el("div", {"class": "brand", title: t("product")}, el("img", {"class": "mark", src: "/ui/maplestruct.svg", alt: "", width: "22", height: "22"}),
      el("span", {text: t("app")}), el("small", {id: "site-name", text: S.doc ? S.doc.name : ""})));
    top.appendChild(B.btn(B.lang === "en" ? "New system" : "新建系统", {icon: "plus", text: B.lang === "en" ? "New system" : "新建系统", id: "new-system", cls: "newsys",
      tip: B.lang === "en" ? "Describe a system to the AI, or build one from modules" : "用 AI 描述或从模块搭建一个新系统", on: systemDialog}));
    top.appendChild(B.btn(t("undo"), {icon: "undo", id: "undo", kbd: "Ctrl+Z", on: function () { A.undo(); }}));
    top.appendChild(B.btn(t("redo"), {icon: "redo", id: "redo", kbd: "Ctrl+Shift+Z", on: function () { A.redo(); }}));
    top.appendChild(el("span", {"class": "vsep"}));
    top.appendChild(el("div", {"class": "seg", role: "group", "aria-label": t("device")}, ["desktop", "tablet", "mobile"].map(function (d) {
      return B.btn(t(d), {icon: d, text: t(d), id: "dev-" + d, pressed: S.dev === d, on: function () { setDevice(d); }});
    })));
    top.appendChild(roleSelect());
    top.appendChild(el("span", {"class": "vsep"}));
    top.appendChild(B.btn(S.preview ? t("stopTry") : t("tryIt"), {icon: S.preview ? "stop" : "play", text: S.preview ? t("stopTry") : t("tryIt"), id: "try", pressed: S.preview,
      on: function () { setPreview(!S.preview); }}));
    top.appendChild(B.btn(t("openPreview"), {icon: "external", id: "preview", on: openPreview}));
    top.appendChild(el("span", {"class": "vsep"}));
    top.appendChild(B.btn(t("designStyle"), {icon: "palette", text: t("designStyle"), id: "styles", on: themeDialog, disabled: !B.themes().length}));
    top.appendChild(el("span", {"class": "spacer"}));
    top.appendChild(el("span", {id: "status", role: "status"}));
    top.appendChild(B.btn(t("propose"), {icon: "save", text: t("propose"), cls: "primary", id: "propose", on: A.propose}));
    top.appendChild(B.btn(t("more"), {icon: "more", id: "more", on: function (e) { moreMenu(e.currentTarget); }}));
    zoomBar();
    updateTop();
  }
  // canvas zoom: a small control in the canvas's bottom-right corner (as in slide software)
  function zoomBar() {
    var bar = $("#zoombar") || $("#stagewrap").appendChild(el("div", {"class": "zoombar", id: "zoombar", role: "group", "aria-label": t("zoomTip")}));
    B.clear(bar);
    var z = el("select", {"class": "input", id: "zoom", "aria-label": t("zoomTip"), title: t("zoomTip")}, [["fit", t("fit")], ["0.5", "50%"], ["0.75", "75%"], ["1", "100%"]].map(function (o) {
      var op = el("option", {value: o[0], text: o[1]}); if (String(S.zoom) === o[0]) op.selected = true; return op;
    }));
    z.addEventListener("change", function () { S.zoom = z.value === "fit" ? "fit" : Number(z.value); layoutStage(); });
    bar.appendChild(icon("zoom"));
    bar.appendChild(z);
  }
  // ---------------------------------------------------------------- roles (D-111): view as an account type, manage roles
  function roleSelect() {
    var roles = (S.doc && S.doc.roles) || [];
    var s = el("select", {"class": "input", id: "role", "aria-label": t("roleView"), title: t("roleViewTip")},
      [el("option", {value: "", text: t("roleAllShort")})].concat(roles.map(function (r) { return el("option", {value: r.id, text: r.name}); }),
        [el("option", {value: "__manage", text: roles.length ? t("roleManage") : t("roleSetup")})]));
    s.value = S.role || "";
    s.addEventListener("change", function () {
      if (s.value === "__manage") { s.value = S.role || ""; rolesDialog(); return; }
      setRole(s.value || null);
    });
    return el("div", {"class": "rolepick" + (S.role ? " on" : ""), id: "rolepick", title: t("roleViewTip")}, icon("user"), s);
  }
  function setRole(id) {
    S.role = id || null;
    if (FR) FR.setRole(S.role);
    var s = $("#role"); if (s) s.value = S.role || "";
    var rp = $("#rolepick"); if (rp) rp.classList.toggle("on", !!S.role);
    renderPanels(); renderBars();
  }
  A.setRole = setRole;
  function rolesDialog() {
    var body = el("div", {id: "roles"});
    function render() {
      B.clear(body);
      var roles = S.doc.roles || [];
      body.appendChild(el("p", {"class": "hint", text: t("rolesHint")}));
      if (!roles.length) body.appendChild(el("p", {"class": "hint", text: t("rolesNone")}));
      roles.forEach(function (r) {
        var nm = el("input", {"class": "input", value: r.name, maxlength: "40", "aria-label": t("roleName"), "data-role-name": r.id});
        nm.addEventListener("change", function () { var v = nm.value.trim(); if (v) upd(r.id, function (x) { x.name = v; }); else nm.value = r.name; });
        var us = el("input", {"class": "input", value: r.user || "", maxlength: "80", "aria-label": t("roleUser"), "data-role-user": r.id});
        us.addEventListener("change", function () { var v = us.value.trim(); upd(r.id, function (x) { if (v) x.user = v; else delete x.user; }); });
        var hm = el("select", {"class": "input", "aria-label": t("roleHome"), "data-role-home": r.id}, [el("option", {value: "", text: t("roleHomeDefault")})].concat(S.doc.pages.map(function (p) {
          return el("option", {value: p.id, text: p.nav || p.title || p.id});
        })));
        hm.value = r.home || "";
        hm.addEventListener("change", function () { upd(r.id, function (x) { if (hm.value) x.home = hm.value; else delete x.home; }); });
        body.appendChild(el("div", {"class": "role-row", "data-role": r.id},
          el("label", {"class": "field"}, el("span", {text: t("roleName")}), nm), el("label", {"class": "field"}, el("span", {text: t("roleUser")}), us),
          el("label", {"class": "field"}, el("span", {text: t("roleHome")}), hm),
          B.btn(t("roleDel") + " · " + r.name, {icon: "trash", cls: "ghost", act: "role-del", on: function () { delRole(r.id); }})));
      });
      body.appendChild(el("div", {"class": "ai-acts"},
        roles.length ? null : B.btn(t("roleCommon"), {text: t("roleCommon"), cls: "primary", act: "roles-common", on: function () {
          A.commit(function (d) { d.roles = Ops.loc(S.reg.defaultRoles || [], d); }, t("roleChanged")); render();
        }}),
        B.btn(t("roleAdd"), {icon: "plus", text: t("roleAdd"), act: "role-add", on: function () {
          A.commit(function (d) { var have = (d.roles || []).map(function (x) { return x.id; }), id = "r-" + Math.random().toString(16).slice(2, 6);
            while (have.indexOf(id) >= 0) id = "r-" + Math.random().toString(16).slice(2, 6);
            d.roles = (d.roles || []).concat([{id: id, name: t("roleNew") + " " + (have.length + 1)}]); }, t("roleChanged")); render();
        }}),
        // standard account types (administrator, manager, employee, researcher, Agent operator, read-only visitor)
        (function () {
          var have = roles.map(function (r) { return r.id; }), missing = (S.reg.rolePresets || []).filter(function (r) { return have.indexOf(r.id) < 0; });
          if (!missing.length || roles.length >= 12) return null;
          var pick = el("select", {"class": "input", "aria-label": S.doc.lang === "en" ? "Add a standard role" : "添加标准角色", "data-act": "role-preset"},
            [el("option", {value: "", text: S.doc.lang === "en" ? "Add a standard role…" : "添加标准角色…"})].concat(missing.map(function (r) { return el("option", {value: r.id, text: Ops.loc(r.name, S.doc)}); })));
          pick.addEventListener("change", function () {
            var r = missing.filter(function (x) { return x.id === pick.value; })[0];
            if (r) { A.commit(function (d) { d.roles = (d.roles || []).concat([{id: r.id, name: Ops.loc(r.name, d)}]); }, t("roleChanged")); render(); }
          });
          return pick;
        })()));
      body.appendChild(el("p", {"class": "pnote", text: t("rolesSecurity")}));
    }
    function upd(id, fn) { A.commit(function (d) { (d.roles || []).forEach(function (x) { if (x.id === id) fn(x); }); }, t("roleChanged")); }
    function delRole(id) {
      A.commit(function (d) {
        d.roles = (d.roles || []).filter(function (x) { return x.id !== id; });
        if (!d.roles.length) delete d.roles;
        var strip = function (o) { if (o && Array.isArray(o.roles)) { o.roles = o.roles.filter(function (x) { return x !== id; }); if (!o.roles.length) delete o.roles; } };
        d.pages.forEach(function (p) { strip(p); (p.sections || []).forEach(function (s) { strip(s); (s.blocks || []).forEach(function (b) {
          strip(b); ["columns", "fields", "actions"].forEach(function (k) { ((b.props || {})[k] || []).forEach(strip); }); }); }); });
      }, t("roleChanged"));
      if (S.role === id) setRole(null);
      render();
    }
    render();
    return B.dialog(t("rolesTitle"), body, [{label: t("close")}], {wide: true, onclose: function () { buildTop(); renderPanels(); renderBars(); }});
  }
  A.rolesDialog = rolesDialog;
  function updateTop() {
    var u = $("#undo"), r = $("#redo");
    if (!u) return;
    u.disabled = !H.undo.length; r.disabled = !H.redo.length;
    u.title = t("undo") + " (Ctrl+Z) · " + t("stepCount", {n: H.undo.length});
    r.title = t("redo") + " (Ctrl+Shift+Z) · " + t("stepCount", {n: H.redo.length});
    ["desktop", "tablet", "mobile"].forEach(function (d) { var b = $("#dev-" + d); if (b) b.setAttribute("aria-pressed", String(S.dev === d)); });
    var p = $("#propose"), pend = pendingId();
    if (p) { p.disabled = !S.doc || !!pend || S.preview; p.title = pend ? t("pendingBlocks", {id: pend}) : t("proposeBody"); }
    var n = $("#site-name"); if (n && S.doc) n.textContent = S.doc.name || "";
    // the role picker follows the system's account types (a new system, undo, the roles dialog or the AI may change them)
    var rp = $("#rolepick"), sig = JSON.stringify(((S.doc && S.doc.roles) || []).map(function (r) { return [r.id, r.name]; }));
    if (rp && rp.getAttribute("data-sig") !== sig) {
      if (S.role && !((S.doc && S.doc.roles) || []).some(function (r) { return r.id === S.role; })) { S.role = null; if (FR) FR.setRole(null); }
      var fresh = roleSelect(); fresh.setAttribute("data-sig", sig); rp.replaceWith(fresh);
    }
    updateStatus();
  }
  function updateStatus() {
    var s = $("#status");
    if (!s) return;
    s.className = "";
    if (S.saveErr === "offline") { s.textContent = t("offline"); s.className = "bad"; }
    else if (S.saveErr) { s.textContent = t("saveFail", {e: S.saveErr}); s.className = "bad"; }
    else if (S.saving || S.dirty) s.textContent = t("saving");
    else if (S.savedAt) s.textContent = t("saved", {t: S.savedAt.slice(11, 16)});
    else s.textContent = t("notSaved");
  }
  function buildLeft() {
    var left = B.clear($("#left"));
    var tabs = el("div", {"class": "tabs", role: "tablist", "aria-label": t("pages") + " / " + t("insert") + " / " + t("layers")},
      [["pages", "pages"], ["insert", "plus"], ["layers", "layers"]].map(function (x) {
        var b = el("button", {type: "button", role: "tab", id: "tab-" + x[0], "aria-selected": String(S.left === x[0]), "aria-controls": "lbody", tabindex: S.left === x[0] ? "0" : "-1",
          onclick: function () { S.left = x[0]; buildLeft(); $("#tab-" + x[0]).focus(); }}, icon(x[1]), el("span", {text: t(x[0])}));
        b.addEventListener("keydown", function (e) {
          var order = ["pages", "insert", "layers"], i = order.indexOf(S.left);
          if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); S.left = order[(i + (e.key === "ArrowRight" ? 1 : 2)) % 3]; buildLeft(); $("#tab-" + S.left).focus(); }
        });
        return b;
      }));
    left.appendChild(tabs);
    left.appendChild(el("div", {"class": "lbody", id: "lbody", role: "tabpanel", "aria-labelledby": "tab-" + S.left}));
    renderLeft();
  }
  function renderLeft() {
    var box = $("#lbody");
    if (!box || !S.doc) return;
    var keep = document.activeElement && box.contains(document.activeElement) ? document.activeElement.getAttribute("data-focus") : null;
    B.clear(box);
    if (S.left === "pages") pagesPanel(box); else if (S.left === "insert") insertPanel(box); else layersPanel(box);
    if (keep) { var f = box.querySelector('[data-focus="' + keep + '"]'); if (f) f.focus(); }
  }
  function renderPanels() { renderLeft(); B.Props.render($("#props")); updateTop(); if (B.AI) B.AI.refresh(); }
  A.renderPanels = renderPanels;
  function rebuild() { buildTop(); buildLeft(); B.Props.render($("#props")); renderRight(); renderBars(); }
  // right panel: Properties | AI assistant (D-105)
  function renderRight() {
    var tabs = B.clear($("#rtabs"));
    tabs.className = "tabs"; tabs.setAttribute("role", "tablist"); tabs.setAttribute("aria-label", t("props") + " / " + t("ai"));
    [["props", "layers"], ["ai", "spark"]].forEach(function (x) {
      var busy = x[0] === "ai" && B.AI && B.AI.job;
      var b = el("button", {type: "button", role: "tab", id: "rtab-" + x[0], "aria-selected": String(S.right === x[0]), "aria-controls": x[0] === "ai" ? "ai" : "props",
                            "class": busy ? "busy" : null, title: busy ? t("aiBusyTip") : null,
                            tabindex: S.right === x[0] ? "0" : "-1", onclick: function () { setRight(x[0]); $("#rtab-" + x[0]).focus(); }}, icon(x[1]), el("span", {text: t(x[0])}));
      b.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); var n = S.right === "ai" ? "props" : "ai"; setRight(n); $("#rtab-" + n).focus(); }
      });
      tabs.appendChild(b);
    });
    $("#props").hidden = S.right !== "props";
    $("#ai").hidden = S.right !== "ai";
    $("#ai").setAttribute("role", "tabpanel"); $("#ai").setAttribute("aria-labelledby", "rtab-ai");
    $("#props").setAttribute("role", "tabpanel"); $("#props").setAttribute("aria-labelledby", "rtab-props");
    $("#main").classList.toggle("ai-wide", S.right === "ai");
    if (S.right === "ai" && B.AI) B.AI.render($("#ai"));
  }
  function setRight(v) {
    S.right = v === "ai" ? "ai" : "props";
    try { localStorage.setItem("ade.builder.right", S.right); } catch (e) { /* private mode */ }
    renderRight();
    layoutStage();
  }
  A.setRight = setRight;

  // ================================================================ boot
  function boot() {
    B.setLang(B.lang);
    buildTop();
    B.loadState().then(function (st) {
      S.reg = st.site.registry;
      var s = st.site;
      S.draftRevision = (s.draft && s.draft.revision) || null;
      if (s.draft && s.draft.site) {
        S.doc = s.draft.site; S.origin = "draft"; S.hasDraft = true; S.recovered = s.draft.savedAt; S.savedAt = s.draft.savedAt;
        if (s.draft.baseHead && s.draft.baseHead !== st.head) S.baseChanged = st.head;
      } else if (s.pending) { S.doc = clone(s.pending); S.origin = "pending"; }
      else if (s.head) { S.doc = clone(s.head); S.origin = "approved"; }
      loadFrame(function () {
        if (!S.doc) { S.doc = FR.migrate(F.ADE_DATA, F.ADE_T); S.origin = "demo"; }
        start();
      });
    }, function (e) {
      $("#stage").appendChild(el("p", {"class": "fatal", text: t("fatal", {e: e.message})}));
    });
    setInterval(poll, 5000);
    window.addEventListener("resize", function () { clearTimeout(A.rz); A.rz = setTimeout(layoutStage, 120); });
    document.addEventListener("keydown", function (e) { onKey(e, false); });
    window.addEventListener("beforeunload", function (e) {
      if (S.dirty || S.saving) { save(true); e.preventDefault(); e.returnValue = ""; }
    });
  }
  function start() {
    if (!S.page || !Ops.page(S.doc, S.page)) S.page = S.doc.home && Ops.page(S.doc, S.doc.home) ? S.doc.home : S.doc.pages[0].id;
    FR.mount(S.doc, {edit: true, device: S.dev, page: S.page, hash: false, assetBase: "/p/design-session/assets/", onRender: afterRender, role: S.role,
                     onNavigate: function (id) { if (S.preview) { S.page = id; renderLeft(); if (B.AI) B.AI.refresh(); } }});
    buildTop(); buildLeft(); B.Props.render($("#props")); renderRight(); renderBars();
    layoutStage();
    S.ready = true;
  }
  function loadFrame(cb) {
    var fr = $("#frame");
    fr.style.width = DEVW[S.dev] + "px";
    fr.onload = function () {
      F = fr.contentWindow; FD = F.document; FR = F.MAPLESTRUCT_SITE_RENDER;
      if (!FR) { $("#stage").appendChild(el("p", {"class": "fatal", text: t("fatal", {e: "canvas"})})); return; }
      FR.setThemes(B.themeMap(), true);
      hookFrame();
      cb();
    };
    fr.src = "/ui/canvas.html?embed=builder&scenario=" + encodeURIComponent(S.scenario) + "&lang=" + S.siteLang;
  }
  function poll() {
    if (!B.state) return;
    B.api("GET", "/api/etag").then(function (r) {
      var draftChanged = S.lastDraftStamp !== r.draftRevision;
      S.lastDraftStamp = r.draftRevision;
      if (r.etag !== B.state.etag || draftChanged) B.loadState().then(function (st) {
        var draft = st.site.draft;
        if (!S.dirty && !S.saving && !S.editing && !D && draft && draft.revision && draft.revision !== S.draftRevision) {
          S.draftRevision = draft.revision; S.hasDraft = true;
          replaceDoc(clone(draft.site), B.lang === "en" ? "Draft refreshed" : "草稿已刷新", true);
        } else if (!S.hasDraft && !S.dirty && !S.saving && !S.editing && !D && !draft) {
          var latest = st.site.pending || st.site.head;
          if (latest && JSON.stringify(latest) !== JSON.stringify(S.doc)) replaceDoc(clone(latest), B.lang === "en" ? "Version refreshed" : "版本已刷新", true);
        }
        renderBars(); updateTop();
      });
    }, function () { /* offline: the status line already says so when saving fails */ });
  }
  function pendingId() { return B.state && B.state.pending ? B.state.pending.changeId : null; }

  // ================================================================ banners
  function renderBars() {
    var box = B.clear($("#bars"));
    if (!S.doc) return;
    var st = B.state || {};
    if (S.preview) box.appendChild(bar("try", t("tryHint"), [B.btn(S.full ? t("aiFullExit") : t("stopTry"), {text: S.full ? t("aiFullExit") : t("stopTry"), id: "stop-try", on: function () { setPreview(false); }})]));
    if (st.pending) {
      var n = (st.pending.diff || []).length;
      box.appendChild(bar("pending", t("pendingBar", {id: st.pending.changeId, n: n}), [
        B.btn(t("viewDiff"), {text: t("viewDiff"), on: showDiff}),
        B.btn(t("approve"), {text: t("approve"), cls: "primary", on: approve, act: "approve"}),
        B.btn(t("reject"), {text: t("reject"), on: reject, act: "reject"})]));
    }
    if (S.recovered && !S.bars.recovered) box.appendChild(bar("info", t("recovered", {t: S.recovered.replace("T", " ").slice(0, 16)}), [
      B.btn(t("discardDraft"), {text: t("discardDraft"), on: discardDraft}), dismiss("recovered")]));
    if (S.baseChanged && !S.bars.base) box.appendChild(bar("", t("baseChanged", {v: S.baseChanged}), [dismiss("base")]));
    var pgr = S.role && Ops.page(S.doc, S.page), rr = S.role && (S.doc.roles || []).filter(function (x) { return x.id === S.role; })[0];
    if (pgr && rr && (pgr.roles || []).length && pgr.roles.indexOf(S.role) < 0 && !S.preview) box.appendChild(bar("role", t("pageHiddenForRole", {r: rr.name}), []));
    if (S.origin === "demo" && !S.bars.demo) {
      var sc = ((st.site || {}).scenarios || []).filter(function (x) { return x.id === S.scenario; })[0];
      box.appendChild(bar("info", t("fromDemo", {s: sc ? (B.lang === "en" ? sc.en : sc.zh) : S.scenario, l: S.siteLang === "en" ? "English" : "中文"}), [
        B.btn(B.lang === "en" ? "New system" : "新建系统", {text: B.lang === "en" ? "New system" : "新建系统", cls: "primary", act: "bar-new-system", on: systemDialog}),
        B.btn(t("changeDemo"), {text: t("changeDemo"), on: demoDialog}), B.btn(t("startBlank"), {text: t("startBlank"), on: blankDialog}), dismiss("demo")]));
    }
  }
  function bar(kind, msg, btns) { return el("div", {"class": "bar " + kind, role: "status"}, icon(kind === "pending" ? "save" : "info"), el("span", {"class": "msg", text: msg}), btns); }
  function dismiss(k) { return B.btn(t("dismiss"), {text: t("dismiss"), cls: "ghost", on: function () { S.bars[k] = true; renderBars(); }}); }

  // ================================================================ changes, history, saving
  function meta() { return {page: S.page, sel: S.sel.slice(), sec: S.sec}; }
  A.commit = function (fn, label) {
    if (!S.doc || S.preview) return false;
    var next = clone(S.doc);
    if (fn(next) === false) return false;
    if (JSON.stringify(next) === JSON.stringify(S.doc)) { renderPanels(); return false; }
    H.push(H.snap(S.doc, meta()));
    S.doc = next;
    announce(label);
    changed();
    return true;
  };
  // replace the whole document (demo scenario, blank start, discarding a draft); still one undo step
  function replaceDoc(doc, label, noSave) {
    H.push(H.snap(S.doc, meta()));
    S.doc = doc; S.sel = []; S.sec = null;
    if (!Ops.page(S.doc, S.page)) S.page = S.doc.home || S.doc.pages[0].id;
    announce(label);
    changed(noSave);
  }
  // a change made elsewhere (the AI assistant): one undo step, also in try mode / full-page view
  A.applyDoc = function (doc, label) {
    finishEdit(true);
    H.push(H.snap(S.doc, meta()));
    S.doc = doc;
    announce(label);
    changed();
  };
  A.undoStep = function () {
    if (!H.undo.length) return;
    H.redo.push(H.snap(S.doc, meta()));
    restore(H.undo.pop());
    announce(t("undo"));
  };
  function changed(noSave) {
    pruneSel();
    if (!noSave) scheduleSave();
    FR.update(S.doc, false, S.page);
    renderPanels();
  }
  A.flash = function (id) { flash(id); };
  A.reveal = function (id) { reveal(id); };
  function pruneSel() {
    if (!Ops.page(S.doc, S.page)) S.page = S.doc.home && Ops.page(S.doc, S.doc.home) ? S.doc.home : S.doc.pages[0].id;
    S.sel = S.sel.filter(function (id) { var f = Ops.find(S.doc, id); return f && f.page.id === S.page; });
    if (S.sec) { var s = Ops.sec(S.doc, S.sec); if (!s || s.page.id !== S.page) S.sec = null; }
  }
  A.undo = function () {
    finishEdit(false);
    if (!H.undo.length || S.preview) return;
    H.redo.push(H.snap(S.doc, meta()));
    restore(H.undo.pop());
    announce(t("undo"));
  };
  A.redo = function () {
    finishEdit(false);
    if (!H.redo.length || S.preview) return;
    var s = H.redo.pop();
    H.undo.push(H.snap(S.doc, meta()));
    restore(s);
    announce(t("redo"));
  };
  function restore(s) {
    S.doc = H.restore(s);
    if (s.meta) { if (Ops.page(S.doc, s.meta.page)) S.page = s.meta.page; S.sel = s.meta.sel || []; S.sec = s.meta.sec || null; }
    changed();
  }
  function announce(msg) { var l = $("#live"); if (l && msg) { l.textContent = ""; setTimeout(function () { l.textContent = msg; }, 30); } }
  var saveTimer = null;
  function scheduleSave() { S.dirty = true; clearTimeout(saveTimer); saveTimer = setTimeout(save, 700); updateStatus(); }
  function save(keepalive) {
    clearTimeout(saveTimer);
    if (S.saving) { saveTimer = setTimeout(save, 400); return Promise.resolve(); }
    if (!S.dirty) return Promise.resolve();
    S.saving = true; S.dirty = false; updateStatus();
    return B.act("site-draft", {site: S.doc, baseRevision: S.draftRevision, baseHead: B.state && B.state.head, basePending: pendingId(), origin: "builder"}, keepalive).then(function (r) {
      S.saving = false; S.saveErr = null; S.draftRevision = r.revision; S.savedAt = r.savedAt; S.hasDraft = true; updateStatus();
    }, function (e) {
      S.saving = false; S.dirty = true; S.saveErr = e.offline ? "offline" : e.message; updateStatus();
      if (e.offline) saveTimer = setTimeout(save, 5000);
    });
  }
  A.flush = function () { return save(); };

  // ================================================================ versions (propose / approve / reject)
  A.propose = function () {
    finishEdit(true);
    if (pendingId()) { B.toast(t("pendingBlocks", {id: pendingId()}), true); return; }
    var note = el("textarea", {"class": "input", rows: "3", maxlength: "500"});
    B.dialog(t("proposeTitle"), [el("p", {text: t("proposeBody")}), el("label", {"class": "field"}, el("span", {text: t("note")}), note)], [
      {label: t("cancel")},
      {label: t("submit"), cls: "primary", act: "propose", on: function () {
        save().then(function () { if (S.saveErr || S.saving || S.dirty) throw Error(S.saveErr || t("saving")); return B.act("propose-site", {baseRevision: S.draftRevision, site: S.doc, note: note.value.trim()}); }).then(function (r) {
          S.draftRevision = null; S.hasDraft = false; S.recovered = null; S.origin = "pending";
          B.toast(t("proposed", {id: r.result}));
          return B.loadState();
        }).then(function () { renderBars(); updateTop(); }, versionError);
      }}]);
  };
  function versionError(e) {
    if (e && e.status === 409) { B.toast(t("conflict"), true); B.loadState().then(function () { renderBars(); updateTop(); }); return; }
    if (e && /identical/.test(e.message)) { B.toast(t("nothingNew")); return; }
    B.toast(e ? e.message : "error", true);
  }
  function approve() {
    var note = el("textarea", {"class": "input", rows: "2", maxlength: "500"});
    B.dialog(t("approveTitle"), [el("p", {text: t("approveBody")}), el("label", {"class": "field"}, el("span", {text: t("note")}), note)], [
      {label: t("cancel")},
      {label: t("approveBtn"), cls: "primary", act: "confirm-approve", on: function () {
        B.act("accept", {confirm: true, note: note.value.trim()}).then(function (r) {
          B.toast(t("approved", {v: r.result})); S.origin = "approved";
          return B.loadState();
        }).then(function () { S.baseChanged = null; renderBars(); updateTop(); }, versionError);
      }}]);
  }
  function reject() {
    var why = el("textarea", {"class": "input", rows: "2", maxlength: "500"});
    B.dialog(t("rejectTitle"), [el("label", {"class": "field"}, el("span", {text: t("reason")}), why)], [
      {label: t("cancel")},
      {label: t("rejectBtn"), cls: "danger", act: "confirm-reject", on: function () {
        B.act("reject", {reason: why.value.trim()}).then(function () { B.toast(t("rejected")); return B.loadState(); }).then(function () { renderBars(); updateTop(); }, versionError);
      }}]);
  }
  function showDiff() {
    var d = (B.state.pending && B.state.pending.diff) || [];
    var list = el("ul", null, d.map(function (x) {
      return el("li", {text: (x.scope || "") + " · " + (x.param || "") + (x.from !== undefined || x.to !== undefined ? ": " + short(x.from) + " → " + short(x.to) : "")});
    }));
    B.dialog(t("viewDiff"), list, [{label: t("close")}], {wide: true});
  }
  function short(v) { var s = typeof v === "string" ? v : JSON.stringify(v); return s === undefined ? "—" : s.length > 60 ? s.slice(0, 57) + "…" : s; }
  function discardDraft() {
    var st = B.state.site, target = st.pending || st.head;
    var what = st.pending ? t("whatPending") : st.head ? t("whatApproved") : t("whatDemo");
    B.confirm(t("discardTitle"), t("discardBody", {what: what}), t("discardDraft"), function () {
      B.act("site-draft-discard", {baseRevision: S.draftRevision}).then(function () {
        S.draftRevision = null; S.hasDraft = false; S.recovered = null; S.dirty = false;
        replaceDoc(target ? clone(target) : FR.migrate(F.ADE_DATA, F.ADE_T), t("discardDraft"), true);
        S.origin = st.pending ? "pending" : st.head ? "approved" : "demo";
        renderBars(); updateStatus();
      }, function (e) { B.toast(e.message, true); });
    }, true);
  }
  function demoDialog() {
    var scen = ((B.state.site || {}).scenarios || []);
    var s1 = el("select", {"class": "input"}, scen.map(function (x) { var o = el("option", {value: x.id, text: B.lang === "en" ? x.en : x.zh}); if (x.id === S.scenario) o.selected = true; return o; }));
    var s2 = el("select", {"class": "input"}, [["zh", "中文"], ["en", "English"]].map(function (x) { var o = el("option", {value: x[0], text: x[1]}); if (x[0] === S.siteLang) o.selected = true; return o; }));
    B.dialog(t("demoTitle"), [el("label", {"class": "field"}, el("span", {text: t("scenario")}), s1), el("label", {"class": "field"}, el("span", {text: t("siteLang")}), s2),
      el("p", {"class": "hint", text: t("replaceWarn")})], [{label: t("cancel")}, {label: t("use"), cls: "primary", act: "use-demo", on: function () {
        S.scenario = s1.value; S.siteLang = s2.value;
        var keep = S.doc;
        loadFrame(function () {
          S.doc = keep;
          var demo = FR.migrate(F.ADE_DATA, F.ADE_T);
          FR.mount(S.doc, {edit: true, device: S.dev, page: S.page, hash: false, assetBase: "/p/design-session/assets/", onRender: afterRender, role: S.role,
                           onNavigate: function (id) { if (S.preview) { S.page = id; renderLeft(); } }});
          S.page = demo.home;
          replaceDoc(demo, t("changeDemo"));
          S.origin = "demo"; S.bars.demo = false; renderBars();
        });
      }}]);
  }
  function dataDialog() {
    var en = B.lang === "en", original = S.doc, tables = original.data.tables;
    var picker = el("select", {"class": "input"}, Object.keys(tables).map(function (id) {
      return el("option", {value: id, text: tables[id].name + " · " + id});
    }).concat([el("option", {value: "", text: en ? "New table" : "新增表"})]));
    var id = el("input", {"class": "input"}), json = el("textarea", {"class": "input", rows: 14, spellcheck: false}),
        error = el("p", {role: "alert", "class": "hint bad"});
    function show() {
      id.value = picker.value; id.disabled = !!picker.value;
      json.value = JSON.stringify(tables[picker.value] || {name: "", columns: [{key: "name", label: en ? "Name" : "名称", type: "text"}], rows: []}, null, 2);
      error.textContent = "";
    }
    picker.onchange = show; show();
    var saveLabel = en ? "Save table" : "保存数据表";
    var save = B.btn(saveLabel, {cls: "primary", text: saveLabel, on: function () {
      var key = id.value.trim(), next = clone(original);
      if (key === "constructor" || !/^[a-z][a-z0-9-]{1,39}$/.test(key) || (!picker.value && Object.hasOwn(tables, key))) {
        error.textContent = en ? "Use a unique lowercase table ID (2–40 characters)." : "请输入唯一的小写表 ID（2–40 字符）。"; return;
      }
      try { next.data.tables[key] = JSON.parse(json.value); } catch (e) { error.textContent = e.message; return; }
      B.act("site-validate", {site: next}).then(function () {
        if (S.doc !== original) { error.textContent = en ? "Draft changed. Reopen the editor." : "草稿已更新，请重新打开编辑器。"; return; }
        A.commit(function (d) { d.data.tables[key] = next.data.tables[key]; }, saveLabel);
        dlg.close();
      }, function (e) { error.textContent = e.message; });
    }});
    var dlg = B.dialog(en ? "Data tables" : "数据表", [
      el("label", {"class": "field"}, en ? "Table" : "选择数据表", picker),
      el("label", {"class": "field"}, "ID", id), el("label", {"class": "field"}, en ? "Schema and records (JSON)" : "字段与记录 (JSON)", json), error, save],
      [{label: en ? "Import Excel / CSV…" : "从 Excel / CSV 导入…", act: "data-import", on: function () { setTimeout(function () { importDialog(picker.value); }, 0); }},
       {label: t("close")}], {wide: true});
  }
  // CSV / Excel → a data table: choose the file and sheet, map its columns to fields (types checked on the server, problems
  // listed by row), then append, update by a key field or replace. Charts, KPIs and tables bound to the table recompute.
  function importDialog(preset) {
    var en = B.lang === "en", tables = S.doc.data.tables, file = null, b64 = null, parsed = null, checked = null;
    var target = el("select", {"class": "input", "data-import": "table"}, [el("option", {value: "", text: en ? "New table from this file" : "用此文件新建数据表"})].concat(
      Object.keys(tables).map(function (id) { return el("option", {value: id, text: tables[id].name + " · " + id}); })));
    target.value = preset && tables[preset] ? preset : "";
    var input = el("input", {type: "file", accept: ".xlsx,.csv,text/csv", "class": "input", "data-import": "file"});
    var sheet = el("select", {"class": "input", "data-import": "sheet"}), sheetBox = el("label", {"class": "field", hidden: true}, en ? "Sheet" : "工作表", sheet);
    var mode = el("select", {"class": "input", "data-import": "mode"}, [["append", en ? "Append to existing records" : "追加到现有记录"], ["update", en ? "Update by key field, add new" : "按关键字段更新，新增其余"],
      ["replace", en ? "Replace all records" : "替换全部记录"]].map(function (o) { return el("option", {value: o[0], text: o[1]}); }));
    var key = el("select", {"class": "input", "data-import": "key"}), keyBox = el("label", {"class": "field", hidden: true}, en ? "Key field" : "关键字段", key);
    var seed = el("input", {type: "checkbox", checked: true, "data-import": "seed"});
    var maps = el("div", {"class": "import-map"}), info = el("p", {"class": "hint", role: "status"}), probs = el("div", {"class": "import-problems"});
    var applyBtn = B.btn(en ? "Import" : "导入", {cls: "primary", text: en ? "Check and import" : "检查并导入", act: "import-apply", disabled: true, on: apply});
    function cols() { return target.value ? tables[target.value].columns : null; }
    function slug(hd, i, used) {
      var k = String(hd).normalize("NFKD").replace(/[^A-Za-z0-9_]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 30);
      if (!/^[A-Za-z_]/.test(k)) k = "c" + (i + 1) + (k ? "_" + k : "");
      while (used.indexOf(k) >= 0) k += "_";
      used.push(k); return k.slice(0, 40);
    }
    function render() {
      B.clear(maps); B.clear(probs); checked = null; applyBtn.querySelector("span").textContent = en ? "Check and import" : "检查并导入";
      applyBtn.disabled = !parsed;
      keyBox.hidden = mode.value !== "update" || !target.value;
      if (!parsed) return;
      var c = cols(), types = {text: en ? "Text" : "文本", number: en ? "Number" : "数字", date: en ? "Date" : "日期", time: en ? "Time" : "时间", bool: en ? "Yes/No" : "是/否", status: en ? "Status" : "状态"};
      B.clear(key); (c || []).forEach(function (x) { key.appendChild(el("option", {value: x.key, text: x.label || x.key})); });
      info.textContent = (en ? parsed.total + " rows · " + parsed.header.length + " columns" : parsed.total + " 行 · " + parsed.header.length + " 列") +
        (parsed.warnings && parsed.warnings.length ? " · " + parsed.warnings.join(" ") : "");
      maps.appendChild(el("table", {"class": "import-table"}, el("thead", null, el("tr", null, [en ? "File column" : "文件列", en ? "Detected" : "识别类型", en ? "Sample" : "示例", en ? "Field" : "对应字段"].map(function (x) { return el("th", {text: x}); }))),
        el("tbody", null, parsed.header.map(function (hd, i) {
          var sel = el("select", {"class": "input", "data-map": hd, "aria-label": (en ? "Field for " : "对应字段：") + hd}, [el("option", {value: "", text: en ? "— skip —" : "— 不导入 —"})]);
          if (c) c.forEach(function (x) { sel.appendChild(el("option", {value: x.key, text: (x.label || x.key) + " · " + (types[x.type || "text"] || x.type)})); });
          else Object.keys(types).filter(function (k) { return k !== "status"; }).forEach(function (k) { sel.appendChild(el("option", {value: "new:" + k, text: (en ? "New field · " : "新字段 · ") + types[k]})); });
          var guess = c ? c.filter(function (x) { return x.label === hd || x.key === hd || (x.label || "").toLowerCase() === hd.toLowerCase(); })[0] : null;
          sel.value = c ? (guess ? guess.key : "") : "new:" + parsed.types[i];
          sel.addEventListener("change", function () { checked = null; B.clear(probs); applyBtn.querySelector("span").textContent = en ? "Check and import" : "检查并导入"; });
          var sample = parsed.rows.slice(0, 2).map(function (r) { return r[i] === null || r[i] === undefined ? "" : String(r[i]); }).join(" · ");
          return el("tr", null, el("td", {text: hd}), el("td", {text: types[parsed.types[i]] || parsed.types[i]}), el("td", {"class": "hint", text: sample.length > 40 ? sample.slice(0, 39) + "…" : sample}), el("td", null, sel));
        }))));
    }
    function parse() {
      parsed = null; render(); info.textContent = en ? "Reading…" : "正在读取…";
      B.act("data-parse", {data: b64, name: file.name, sheet: sheet.value || null}).then(function (r) {
        parsed = r;
        if (r.sheets && r.sheets.length > 1 && !sheet.options.length) r.sheets.forEach(function (n) { sheet.appendChild(el("option", {value: n, text: n})); });
        sheet.value = r.sheet || ""; sheetBox.hidden = !(r.sheets && r.sheets.length > 1);
        render();
      }, function (e) { info.textContent = e.message; info.className = "hint bad"; });
    }
    input.addEventListener("change", function () {
      file = input.files[0]; if (!file) return;
      if (file.size > 4 * 1024 * 1024) { info.textContent = en ? "Files over 4 MB are not imported here. Split the file or use the application's import." : "超过 4 MB 的文件请拆分，或在导出的应用中导入。"; info.className = "hint bad"; return; }
      info.className = "hint"; B.clear(sheet);
      var rd = new FileReader();
      rd.onload = function () { b64 = String(rd.result); parse(); };
      rd.readAsDataURL(file);
    });
    sheet.addEventListener("change", parse);
    target.addEventListener("change", render);
    mode.addEventListener("change", render);
    function plan() { // the columns of the target table (new ones made from the file) and {file column: field key}
      var c = cols(), mapping = {}, used = (c || []).map(function (x) { return x.key; }), newCols = [];
      B.$$("[data-map]", maps).forEach(function (s, i) {
        if (!s.value) return;
        if (s.value.slice(0, 4) === "new:") { var k = slug(s.dataset.map, i, used); newCols.push({key: k, label: s.dataset.map.slice(0, 80), type: s.value.slice(4)}); mapping[s.dataset.map] = k; }
        else mapping[s.dataset.map] = s.value;
      });
      var all = c ? c : newCols, st = target.value ? tables[target.value].statuses || [] : [];
      return {mapping: mapping, columns: all.map(function (x) { return x.type === "status" ? Object.assign({statuses: st}, x) : x; }), newCols: newCols};
    }
    function apply() {
      if (!parsed) return;
      var pl = plan();
      if (!Object.keys(pl.mapping).length) { info.textContent = en ? "Map at least one column." : "请至少为一列选择对应字段。"; info.className = "hint bad"; return; }
      if (checked) return commit(pl, checked);
      B.act("data-parse", {data: b64, name: file.name, sheet: sheet.value || null, mapping: pl.mapping, columns: pl.columns}).then(function (r) {
        var bad = {}; r.problems.forEach(function (p) { bad[p.row] = 1; });
        var good = r.records.filter(function (x, i) { return !bad[i + 2]; });
        checked = good;
        B.clear(probs);
        if (r.problemCount) probs.appendChild(el("div", {"class": "hint bad", role: "alert"},
          el("b", {text: en ? r.problemCount + " values could not be read; their rows are skipped:" : r.problemCount + " 个值无法识别，所在行将被跳过："}),
          el("ul", null, r.problems.slice(0, 12).map(function (p) { return el("li", {text: (en ? "Row " : "第 ") + p.row + (en ? ", " : " 行，") + p.column + "：“" + p.value + "” " + p.error}); }))));
        applyBtn.querySelector("span").textContent = en ? "Import " + good.length + " rows" : "导入 " + good.length + " 行";
        if (!good.length) applyBtn.disabled = true;
      }, function (e) { info.textContent = e.message; info.className = "hint bad"; });
    }
    function commit(pl, records) {
      var tid = target.value, m = mode.value, k = key.value, name = file.name.replace(/\.[^.]+$/, "").slice(0, 60) || "import";
      if (!tid) { tid = slug(name.toLowerCase(), 0, []).toLowerCase().replace(/_/g, "-").replace(/^[^a-z]+/, "") || "import"; tid = ("t-" + tid).slice(0, 36); var base = tid, n = 2; while (tables[tid]) tid = base + "-" + n++; }
      A.commit(function (d) {
        var t = d.data.tables[tid] || (d.data.tables[tid] = {name: name, columns: pl.newCols, rows: []}), rows = t.rows || [];
        if (m === "replace" || !target.value) rows = records.slice();
        else if (m === "update" && k) {
          var at = {}; rows.forEach(function (r, i) { if (r[k] !== undefined && r[k] !== "") at[String(r[k])] = i; });
          records.forEach(function (r) { var i = at[String(r[k])]; if (r[k] !== "" && i !== undefined) rows[i] = Object.assign({}, rows[i], r); else rows.push(r); });
        } else rows = rows.concat(records);
        t.rows = rows.slice(0, 2000);
        t.origin = {kind: "import", file: file.name.slice(0, 160), sheet: (parsed.sheet || "").slice(0, 80), importedAt: new Date().toISOString().slice(0, 16),
                    rows: t.rows.length, mode: target.value ? m : "replace", seed: seed.checked, sync: "reupload", access: "read-write"};
        if (m === "update" && k && target.value) t.origin.key = k;
      }, en ? "Import " + file.name : "导入 " + file.name);
      B.toast(en ? records.length + " rows imported into " + tid : "已导入 " + records.length + " 行到 " + tid + "，相关图表与统计已更新");
      dlg.close();
    }
    var dlg = B.dialog(en ? "Import Excel / CSV" : "导入 Excel / CSV", [
      el("p", {"class": "hint", text: en ? "Reads .xlsx and .csv on this computer (up to 4 MB, 2000 rows). Nothing is uploaded elsewhere." : "在本机读取 .xlsx 与 .csv（最多 4 MB、2000 行），不会上传到其他地方。"}),
      el("label", {"class": "field"}, en ? "File" : "文件", input), sheetBox,
      el("label", {"class": "field"}, en ? "Into" : "导入到", target),
      el("label", {"class": "field"}, en ? "Existing records" : "现有记录", mode), keyBox,
      el("label", {"class": "check"}, seed, el("span", {text: en ? "Ship these rows as the exported app's initial data" : "导出应用时作为初始数据"})),
      info, maps, probs, applyBtn], [{label: t("close")}], {wide: true});
  }
  // What the exported application will really do: each component's status from the Functional Component Contract
  // (deployment/contract.py), so a drawn element is never presented as a working function.
  function reportDialog() {
    var en = B.lang === "en", body = el("div", {"class": "app-report"}, el("p", {"class": "hint", text: en ? "Checking…" : "正在检查…"}));
    var tone = {"implemented": "ok", "needs-connection": "warn", "needs-host": "warn", "unsupported": "bad"};
    B.act("app-report", {site: S.doc}).then(function (r) {
      B.clear(body);
      body.appendChild(el("p", {"class": "hint", text: en ? "Status of every component in the exported application. Only “implemented” runs without further work; nothing here calls a model or external service."
        : "导出应用中每个组件的实际状态。只有“已实现”的组件无需额外开发即可运行；此检查不调用任何模型或外部服务。"}));
      body.appendChild(el("div", {"class": "report-counts"}, Object.keys(r.statuses).map(function (k) {
        return el("span", {"class": "report-pill " + (tone[k] || ""), "data-status": k}, el("b", {text: String(r.counts[k] || 0)}), " " + B.L(r.statuses[k]));
      })));
      var byPage = {};
      r.components.forEach(function (c) { (byPage[c.page] = byPage[c.page] || []).push(c); });
      Object.keys(byPage).forEach(function (pid) {
        var pg = Ops.page(S.doc, pid);
        body.appendChild(el("h3", {text: pg ? pg.nav || pg.title : pid}));
        body.appendChild(el("ul", {"class": "report-list"}, byPage[pid].map(function (c) {
          return el("li", {"data-component-id": c.id, "data-status": c.status},
            el("span", {"class": "report-pill " + (tone[c.status] || ""), text: B.L(r.statuses[c.status])}), " ",
            el("button", {"class": "linkish", type: "button", title: c.id, text: (c.name || c.type) + " · " + (c.title || c.id),
              onclick: function () { if (pg) { gotoPage(pid); setSel([c.id]); } }}),
            c.reasons.length ? el("div", {"class": "hint", text: c.reasons.map(function (x) { return en ? x.reason : x.zh || x.reason; }).join(" ")}) : null);
        })));
      });
      if (r.lint && r.lint.length) body.appendChild(el("details", null, el("summary", {text: (en ? "Design warnings" : "设计提示") + " (" + r.lint.length + ")"}),
        el("ul", null, r.lint.map(function (x) { return el("li", {"class": "hint", text: x}); }))));
    }, function (e) { B.clear(body); body.appendChild(el("p", {"class": "hint bad", role: "alert", text: e.message})); });
    B.dialog(en ? "Functional status" : "功能实现状态", body, [
      {label: en ? "Download app specification (JSON)" : "下载应用规格 (JSON)", act: "app-spec", on: function () {
        B.act("app-spec", {site: S.doc}).then(function (spec) {
          var a = el("a", {href: URL.createObjectURL(new Blob([JSON.stringify(spec, null, 1)], {type: "application/json"})), download: "app-spec.json"});
          document.body.appendChild(a); a.click(); a.remove();
        }, function (e) { B.toast(e.message, true); });
        return false;
      }},
      {label: t("close")}], {wide: true});
  }
  // ---------------------------------------------------------------- a new system: describe it to the AI, or pick modules
  // Both build from the same modules on the server (compose.py), so what is created works in the exported application.
  var PRESETS = [
    ["team", "小型团队", "Small team", ["people", "projects", "work-items", "attendance-live"], ["admin", "manager", "employee"]],
    ["office", "行政与人事", "Office and HR", ["people", "attendance-live", "leave", "purchase", "tickets"], ["admin", "manager", "employee"]],
    ["lab", "实验室管理", "Lab management", ["people", "projects", "booking", "purchase", "inventory"], ["admin", "manager", "researcher"]],
    ["agent", "Agent 管理系统", "Agent management", ["resources", "bindings", "work-items", "usage"], ["admin", "agent-operator", "viewer"]],
    ["hybrid", "实验室与 Agent", "Lab + agents", ["people", "assignments", "resources", "usage", "attendance-live"], ["admin", "manager", "researcher", "agent-operator"]],
    ["website", "网站", "Website", ["home", "about", "members", "news", "contact"], ["admin"]],
    ["custom", "自己选择模块", "Choose modules myself", [], ["admin"]]];
  var GROUPS = [["admin", "业务与管理", "Business"], ["hr", "人事与考勤", "People and attendance"], ["agent", "AI Agent", "AI agents"], ["web", "网站", "Website"]];
  function systemDialog() {
    var en = B.lang === "en", lang = S.doc.lang || "zh", chosen = [], roles = [], catalog = null;
    var kind = el("select", {"class": "input", id: "system-type"}, PRESETS.map(function (p) { return el("option", {value: p[0], text: en ? p[2] : p[1]}); }));
    var name = el("input", {"class": "input", id: "system-name", maxlength: "60", placeholder: en ? "e.g. Lab management" : "例如：实验室管理系统"});
    var ask = el("textarea", {"class": "input", id: "system-prompt", rows: "3", maxlength: "3000",
      placeholder: en ? "e.g. An equipment repair system: staff report faults, a manager approves, technicians record the repair and cost; administrator, manager and technician accounts."
                      : "例如：设备报修系统。员工提交报修，经理审批，维修人员登记处理结果和费用；有管理员、经理、维修员三种账号。"});
    var mods = el("div", {"class": "ns-mods", id: "system-modules"}, el("p", {"class": "hint", text: "…"}));
    var roleBox = el("div", {"class": "ns-roles", id: "system-roles"});
    var msg = el("p", {"class": "hint", role: "status"});
    function preset() { return PRESETS.filter(function (p) { return p[0] === kind.value; })[0]; }
    function applyPreset() { var p = preset(); chosen = p[3].slice(); roles = p[4].slice(); drawMods(); drawRoles(); }
    function toggle(list, id, on) { var i = list.indexOf(id); if (on && i < 0) list.push(id); if (!on && i >= 0) list.splice(i, 1); }
    function drawRoles() {
      B.clear(roleBox);
      (S.reg.rolePresets || []).forEach(function (r) {
        var box = el("input", {type: "checkbox", value: r.id, "data-role": r.id});
        box.checked = roles.indexOf(r.id) >= 0;
        box.addEventListener("change", function () { toggle(roles, r.id, box.checked); });
        roleBox.appendChild(el("label", {"class": "ns-chip"}, box, el("span", {text: B.L(r.name)})));
      });
    }
    function drawMods() {
      if (!catalog) return;
      B.clear(mods);
      GROUPS.forEach(function (g) {
        var items = catalog.filter(function (m) { return m.group === g[0]; });
        if (!items.length) return;
        mods.appendChild(el("fieldset", {"class": "ns-group"}, el("legend", {text: en ? g[2] : g[1]}), items.map(function (m) {
          var box = el("input", {type: "checkbox", value: m.id, "data-module": m.id});
          box.checked = chosen.indexOf(m.id) >= 0;
          box.addEventListener("change", function () { toggle(chosen, m.id, box.checked); });
          return el("label", {"class": "ns-mod" + (m.works ? "" : " partial"), title: m.works ? "" : (en ? "Partly a design: " : "部分仅为设计：") + m.designOnly.join(", ")},
            box, el("span", {text: m.name}), m.works ? null : el("small", {text: en ? "design" : "设计稿"}));
        })));
      });
    }
    B.act("modules", {lang: lang}).then(function (r) { catalog = r.modules; drawMods(); }, function (e) { B.clear(mods); mods.appendChild(el("p", {"class": "hint bad", text: e.message})); });
    kind.addEventListener("change", applyPreset);
    applyPreset();
    var dlg = B.dialog(en ? "New system" : "新建系统", [
      el("section", {"class": "ns-ai"},
        el("h3", null, icon("spark"), el("span", {text: en ? "Describe it, and the AI builds it" : "描述你的需求，由 AI 生成"})),
        ask,
        el("div", {"class": "ns-row"},
          el("small", {"class": "muted", text: en ? "Uses the connection chosen in the AI assistant (your own sign-in or key). The AI picks and configures modules; you can undo."
                                                 : "使用 AI 助手中选择的连接（你自己的登录或密钥）。AI 负责挑选和配置模块，结果可以撤销。"}),
          B.btn(en ? "Build with AI" : "让 AI 生成", {icon: "spark", text: en ? "Build with AI" : "让 AI 生成", cls: "primary", act: "ai-system", on: function () {
            var text = ask.value.trim();
            if (!text) { msg.textContent = en ? "Describe the system first." : "请先描述你想要的系统。"; msg.className = "hint bad"; ask.focus(); return; }
            dlg.close();
            B.AI.ask((en ? "Build a complete new system: " : "生成一个完整的新系统：") + text);
          }}))),
      el("div", {"class": "ns-or"}, el("span", {text: en ? "or choose modules" : "或者自己选择模块"})),
      el("div", {"class": "ns-two"}, el("label", {"class": "field"}, el("span", {text: en ? "Start from" : "起点"}), kind),
        el("label", {"class": "field"}, el("span", {text: en ? "System name" : "系统名称"}), name)),
      el("div", {"class": "field"}, el("span", {text: en ? "Account types" : "账号类型"}), roleBox),
      el("div", {"class": "field"}, el("span", {text: en ? "Modules (each is a working page; “design” ones still need some code)" : "模块（每个都是可用页面；标“设计稿”的部分功能仍需开发）"}), mods),
      msg, el("p", {"class": "hint", text: t("replaceWarn")})],
      [{label: t("cancel")}, {label: en ? "Create" : "创建", cls: "primary", act: "create-system", on: function () {
        if (!chosen.length) { msg.textContent = en ? "Choose at least one module." : "请至少选择一个模块。"; msg.className = "hint bad"; return false; }
        var p = preset(), plan = {name: name.value.trim() || (en ? p[2] : p[1]), roles: roles.slice(), modules: chosen.map(function (m) { return {module: m}; })};
        B.act("compose", {plan: plan, lang: lang, theme: S.doc.theme || null}).then(function (r) {
          dlg.close();
          S.page = r.site.home;
          replaceDoc(r.site, r.site.name);
          S.origin = "system"; S.bars.demo = false; renderBars(); // no longer the converted demo
        }, function (e) { msg.textContent = e.message; msg.className = "hint bad"; });
        return false;
      }}], {wide: true});
  }
  A.systemDialog = systemDialog;
  function blankDialog() {
    B.prompt(t("blankTitle"), t("blankName"), S.doc.lang === "en" ? "My system" : "我的管理系统", function (name) {
      var doc = {schema: "ade.site/0.1", name: name, subtitle: "", user: "", lang: S.doc.lang || "zh", home: "", groups: [], notifications: [],
                 search: {enabled: false, placeholder: ""}, data: {tables: {}}, pages: []};
      var p = Ops.newPage(doc, S.reg, "blank", doc.lang === "en" ? "Home" : "首页");
      p.icon = "home"; doc.home = p.id;
      S.page = p.id;
      replaceDoc(doc, t("startBlank"));
      S.origin = "blank"; renderBars();
    });
  }
  function openPreview() {
    finishEdit(true);
    var w = window.open("about:blank", "_blank");
    save().then(function () { if (w) w.location = "/ui/canvas.html#/" + S.page; });
  }
  function moreMenu(anchor) {
    B.menu(anchor, [
      {label: t("changeDemo"), icon: "pages", on: demoDialog},
      {label: B.lang === "en" ? "New system…" : "新建系统…", icon: "pages", act: "new-system", on: systemDialog},
      {label: B.lang === "en" ? "Export approved app (.zip)" : "导出已批准的应用 (.zip)", act: "export-app", icon: "external",
       disabled: !(B.state.site && B.state.site.head), on: function () { window.location.assign("/api/export-app"); }},
      {label: t("startBlank"), icon: "plus", on: blankDialog},
      {label: B.lang === "en" ? "Edit data table…" : "编辑数据表…", act: "data-tables", icon: "table", on: dataDialog, disabled: S.preview},
      {label: B.lang === "en" ? "Import Excel / CSV…" : "导入 Excel / CSV…", act: "data-import", icon: "table", on: function () { importDialog(""); }, disabled: S.preview},
      {label: B.lang === "en" ? "Functional status…" : "功能实现状态…", act: "app-report", icon: "check", on: reportDialog},
      {label: t("discardDraft"), icon: "trash", on: discardDraft, disabled: !S.hasDraft},
      "-",
      {head: t("uiTheme")}].concat([["light", "sun", "uiLight"], ["dark", "moon", "uiDark"], ["system", "monitor", "uiSystem"]].map(function (o) {
        return {label: t(o[2]), icon: o[1], act: "ui-" + o[0], checked: B.uiTheme === o[0], on: function () { B.setUiTheme(o[0]); var b = $("#more"); if (b) b.focus(); }};
      }), [
      {label: t("langItem"), icon: "globe", act: "lang", on: function () { B.setLang(B.lang === "en" ? "zh" : "en"); rebuild(); var b = $("#more"); if (b) b.focus(); }},
      "-",
      {label: t("shortcuts"), icon: "keyboard", on: shortcutsDialog},
      {label: t("classic"), icon: "external", on: function () { window.open("/classic", "_blank"); }}
    ]));
  }
  // ================================================================ design styles (08.2b): whole site or this page, undoable
  A.setTheme = function (id, scope) {
    if (id && !B.themeById(id)) return;
    var cleared = 0;
    A.commit(function (d) {
      if (scope === "page") { var g = Ops.page(d, S.page); if (id) g.theme = id; else delete g.theme; return; }
      if (id) d.theme = id; else delete d.theme;
      d.pages.forEach(function (p) { if (p.theme) { delete p.theme; cleared++; } }); // like “apply to all slides”
    }, t("designStyle"));
    B.toast(scope === "page" ? t("themeAppliedPage", {n: B.themeName(id)}) : t("themeApplied", {n: B.themeName(id)}) + (cleared ? t("themeClearedPages", {k: cleared}) : ""));
  };
  function themeDialog() {
    if (S.preview) setPreview(false);
    var pg = Ops.page(S.doc, S.page), siteNow = S.doc.theme || null, pageNow = (pg && pg.theme) || null, frames = [];
    var DIMS = [["nav", "dimNav"], ["type", "dimType"], ["color", "dimColor"], ["surface", "dimSurface"], ["density", "dimDensity"],
                ["components", "dimComponents"], ["composition", "dimComposition"], ["graphics", "dimGraphics"]];
    var grid = el("div", {"class": "themegrid", role: "list"}, B.themes().map(function (th) {
      var name = B.L(th.name);
      var fr = el("iframe", {src: "/ui/canvas.html?embed=thumb", title: t("previewOf", {n: name}), tabindex: "-1", "aria-hidden": "true", loading: "lazy"});
      fr.addEventListener("load", function () {
        var R2 = fr.contentWindow && fr.contentWindow.MAPLESTRUCT_SITE_RENDER;
        if (!R2) return;
        var d = clone(S.doc); d.theme = th.id; d.pages.forEach(function (p) { delete p.theme; });
        R2.setThemes(B.themeMap(), true);
        R2.mount(d, {edit: false, device: "desktop", page: S.page, hash: false, assetBase: "/p/design-session/assets/"});
      });
      frames.push(fr);
      return el("div", {"class": "themecard" + (siteNow === th.id || pageNow === th.id ? " on" : ""), role: "listitem", "data-theme": th.id},
        el("div", {"class": "thumb"}, fr),
        el("div", {"class": "tc-body"},
          el("div", {"class": "tc-name"}, el("span", {"class": "sw", style: "background:" + th.accent}), el("b", {text: name}),
            th.dark ? el("span", {"class": "badge", text: t("dark")}) : null,
            siteNow === th.id ? el("span", {"class": "tag-now", text: t("siteStyleNow")}) : null,
            pageNow === th.id ? el("span", {"class": "tag-now", text: t("pageStyleNow")}) : null),
          el("p", {"class": "tc-sum", text: B.L(th.summary)}),
          el("details", null, el("summary", {text: t("moreAbout")}), el("dl", null, DIMS.map(function (dm) {
            return [el("dt", {text: t(dm[1])}), el("dd", {text: B.L(th.dims[dm[0]])})];
          }))),
          el("div", {"class": "tc-acts"},
            B.btn(t("applySite") + " · " + name, {text: t("applySite"), cls: siteNow === th.id && !pageNow ? "" : "primary", act: "theme-site", on: function () { A.setTheme(th.id, "site"); close(); }}),
            B.btn(t("applyPage") + " · " + name, {text: t("applyPage"), act: "theme-page", on: function () { A.setTheme(th.id, "page"); close(); }}))));
    }));
    function fit() { frames.forEach(function (f) { var w = f.parentNode.clientWidth; f.style.transform = "scale(" + (w / 1280) + ")"; }); }
    var acts = [{label: t("close")}];
    if (pageNow) acts.unshift({label: t("followSite"), act: "theme-follow", on: function () { A.setTheme(null, "page"); }});
    var dlg = B.dialog(t("themeTitle"), [el("p", {"class": "hint", text: t("themeHint")}),
      pageNow ? el("p", {"class": "hint", text: t("pageOwnStyle", {n: B.themeName(pageNow)})}) : null, grid], acts,
      {xl: true, onclose: function () { window.removeEventListener("resize", fit); }});
    function close() { if (dlg) dlg.close(); }
    window.addEventListener("resize", fit);
    requestAnimationFrame(fit);
    return dlg;
  }
  function shortcutsDialog() {
    var rows = [["Ctrl+Z / Ctrl+Shift+Z", t("undo") + " / " + t("redo")], [B.lang === "en" ? "Double-click" : "双击", t("editText")],
      ["Enter / F2", t("editText")], ["Shift / Ctrl + " + (B.lang === "en" ? "click" : "单击"), t("selected", {n: "+1"})],
      [B.lang === "en" ? "Drag on empty space" : "在空白处拖动", B.lang === "en" ? "Select an area" : "框选"],
      ["Ctrl+C / Ctrl+X / Ctrl+V", t("copy") + " / " + t("cut") + " / " + t("paste")], ["Ctrl+D", t("duplicate")],
      ["Alt + " + (B.lang === "en" ? "drag" : "拖动"), B.lang === "en" ? "Drag a copy" : "拖出副本"],
      ["Ctrl+G / Ctrl+Shift+G", t("group") + " / " + t("ungroup")], ["Ctrl+A", B.lang === "en" ? "Select all in the section" : "全选本板块"],
      ["← ↑ → ↓", B.lang === "en" ? "Move by one column / row (Shift: 4)" : "按 1 列 / 1 行移动（Shift：4）"],
      ["Shift + " + (B.lang === "en" ? "drag" : "拖动"), B.lang === "en" ? "Keep to one direction" : "只沿一个方向移动"],
      ["Delete", t("del")], ["Tab / Shift+Tab", B.lang === "en" ? "Next / previous element" : "下一个 / 上一个元素"], ["Esc", t("cancel")]];
    B.dialog(t("shortcuts"), el("table", {"class": "kbdtable"}, rows.map(function (r) { return el("tr", null, el("td", null, el("kbd", {text: r[0]})), el("td", {text: r[1]})); })), [{label: t("close")}], {wide: true});
  }

  // ================================================================ canvas: sizing, device, zoom, try mode
  function layoutStage() {
    if (!FD) return;
    var stage = $("#stage"), fr = $("#frame"), w = DEVW[S.dev];
    S.z = S.zoom === "fit" ? Math.min(1, Math.max(0.3, (stage.clientWidth - 48) / w)) : S.zoom;
    fr.style.width = w + "px";
    fr.style.transform = "scale(" + S.z + ")";
    sizeFrame();
  }
  function sizeFrame() {
    if (!FD) return;
    var fr = $("#frame"), v = FD.getElementById("view"), stage = $("#stage");
    var main = FD.querySelector(".main"), pb = main ? parseFloat(F.getComputedStyle(main).paddingBottom) || 0 : 0;
    var hgt = v ? Math.ceil(v.getBoundingClientRect().bottom + F.scrollY + pb + 24) : 800;
    hgt = Math.max(hgt, Math.ceil((stage.clientHeight - 90) / S.z), 480);
    if (Math.abs(fr.offsetHeight - hgt) > 1) fr.style.height = hgt + "px";
    var paper = $("#paper");
    paper.style.width = Math.round(DEVW[S.dev] * S.z) + "px";
    paper.style.height = Math.round(hgt * S.z) + "px";
    var o = FD.getElementById("ade-ovl");
    if (o) o.style.setProperty("--ovz", String(1 / S.z));
  }
  function setDevice(d) {
    finishEdit(true);
    S.dev = d;
    var fr = $("#frame");
    fr.style.width = DEVW[d] + "px";
    void fr.offsetWidth; void FD.documentElement.offsetWidth; // the canvas takes the new width before it renders (charts measure themselves)
    FR.setOpts({device: d});
    layoutStage();
    renderPanels();
  }
  // full-page view (D-105): try mode with the left panel folded away; the AI panel stays open when it is shown
  A.fullView = function (on) {
    if (on && !S.preview) setPreview(true);
    S.full = !!on && S.preview;
    document.body.classList.toggle("fullview", S.full);
    renderBars(); layoutStage();
    if (!on && S.preview) setPreview(false);
  };
  A.setPreview = function (on) { setPreview(on); };
  function setPreview(on) {
    finishEdit(true);
    var wasFull = !on && S.full;
    if (wasFull) { S.full = false; document.body.classList.remove("fullview"); }
    S.preview = on; S.sel = []; S.sec = null;
    FD.documentElement.classList.toggle("ade-canvas-edit", !on);
    if (on) FR.setOpts({edit: false}); else { FR.setOpts({edit: true}); FR.update(S.doc, false, S.page); }
    buildTop(); renderPanels(); renderBars();
    if (wasFull) { layoutStage(); if (B.AI && S.right === "ai") B.AI.render($("#ai")); }
    try { $("#frame").focus(); } catch (e) { /* not focusable yet */ }
  }
  function afterRender() {
    if (!S.preview) B.$$("#app a, #app button, #app input, #app select, #app textarea, #app [tabindex]", FD).forEach(function (n) { n.tabIndex = -1; });
    sizeFrame();
    drawOverlay();
    if (RO) RO.disconnect();
    var v = FD.getElementById("view");
    if (v && F.ResizeObserver) {
      RO = new F.ResizeObserver(function () { F.requestAnimationFrame(function () { sizeFrame(); if (!D) drawOverlay(); }); });
      RO.observe(v);
    }
  }

  // ================================================================ canvas geometry
  function secEl(id) { return FD.querySelector('.ade-sec[data-sec-id="' + id + '"]'); }
  function itemEl(id) { return FD.querySelector('[data-block-id="' + id + '"]:not(.ade-hidden-chip), [data-deco-id="' + id + '"]'); }
  function rectOf(e) { var r = e.getBoundingClientRect(); return {x: r.left + F.scrollX, y: r.top + F.scrollY, w: r.width, h: r.height}; }
  function union(rs) {
    var x = Math.min.apply(null, rs.map(function (r) { return r.x; })), y = Math.min.apply(null, rs.map(function (r) { return r.y; }));
    return {x: x, y: y, w: Math.max.apply(null, rs.map(function (r) { return r.x + r.w; })) - x, h: Math.max.apply(null, rs.map(function (r) { return r.y + r.h; })) - y};
  }
  function geom(sid) {
    var se = secEl(sid);
    if (!se) return null;
    var g = se.querySelector(".ade-grid"), r = rectOf(g), cs = F.getComputedStyle(g);
    var cols = cs.gridTemplateColumns.split(" ").map(parseFloat).filter(isFinite);
    var gap = parseFloat(cs.columnGap) || 0;
    var colW = cols.length ? cols[0] : (r.w - gap * (COLS - 1)) / COLS;
    var rows = cs.gridTemplateRows === "none" ? [] : cs.gridTemplateRows.split(" ").map(parseFloat).filter(isFinite);
    var tops = [0];
    rows.forEach(function (h, i) { tops.push(tops[i] + h); });
    var G = {el: se, left: r.x, top: r.y, w: r.w, h: r.h, colW: colW, gap: gap, pitch: colW + gap, sec: rectOf(se)};
    G.rowTop = function (i) { return i < tops.length ? tops[i] : tops[tops.length - 1] + (i - tops.length + 1) * ROW; };
    G.rowAt = function (py) { // nearest row line
      if (py <= 0) return 0;
      for (var i = 1; i < tops.length; i++) if (tops[i] >= py) return py - tops[i - 1] < tops[i] - py ? i - 1 : i;
      return tops.length - 1 + Math.round((py - tops[tops.length - 1]) / ROW);
    };
    G.colAt = function (px) { return Math.round(px / G.pitch); };
    G.cell = function (p) { return {x: G.left + p.x * G.pitch, y: G.top + G.rowTop(p.y), w: p.w * colW + (p.w - 1) * gap, h: Math.max(ROW, G.rowTop(p.y + p.h) - G.rowTop(p.y))}; };
    return G;
  }
  function secAt(p) {
    var best = null, bd = Infinity;
    B.$$("#view .ade-sec", FD).forEach(function (se) {
      var r = rectOf(se), d = p.y < r.y ? r.y - p.y : p.y > r.y + r.h ? p.y - r.y - r.h : 0;
      if (d < bd) { bd = d; best = se.getAttribute("data-sec-id"); }
    });
    return bd < 160 ? best : null;
  }

  // ================================================================ overlay (drawn inside the canvas document)
  function ovl() {
    var o = FD.getElementById("ade-ovl");
    if (!o) { o = FD.createElement("div"); o.id = "ade-ovl"; FD.body.appendChild(o); }
    o.style.setProperty("--ovz", String(1 / S.z));
    return o;
  }
  function fel(tag, cls, text) { var e = FD.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
  function put(cls, r, parent) {
    var d = fel("div", cls);
    d.style.left = r.x + "px"; d.style.top = r.y + "px"; d.style.width = Math.max(0, r.w) + "px"; d.style.height = Math.max(0, r.h) + "px";
    (parent || ovl()).appendChild(d);
    return d;
  }
  function clearOvl(keepCls) { var o = ovl(); B.$$("#ade-ovl > *", FD).forEach(function (n) { if (!keepCls || !n.classList.contains(keepCls)) n.remove(); }); return o; }
  function curSec() { return S.sec || (S.sel.length ? (Ops.find(S.doc, S.sel[0]) || {sec: {}}).sec.id : null); }
  function drawOverlay() {
    if (!FD) return;
    var o = clearOvl();
    o.hidden = !!S.preview;
    if (S.preview || !S.doc) return;
    var sid = curSec();
    if (sid) {
      var se = secEl(sid);
      if (se) { var r = rectOf(se); put("o-sec" + (S.sel.length ? " soft" : ""), r); if (!S.sel.length) secTag(r, sid); }
    }
    var items = A.selItems(), rs = [];
    items.forEach(function (it) {
      var e = itemEl(it.id);
      if (!e) return;
      var r = rectOf(e);
      rs.push(r);
      put("o-box" + (it.f.item.locked ? " locked" : "") + (it.kind === "deco" ? " deco" : ""), r);
    });
    if (!rs.length || S.editing) return;
    var u = rs.length > 1 ? union(rs) : rs[0];
    if (rs.length > 1) put("o-union", u);
    var it0 = items[0], tag = fel("div", "o-tag" + (it0.f.item.locked ? " locked" : it0.kind === "deco" ? " deco" : ""));
    tag.textContent = rs.length > 1 ? t("selected", {n: rs.length}) : label(it0) + (it0.f.item.locked ? " · " + t("lockedTag") : "");
    tag.style.left = u.x + "px"; tag.style.top = u.y + "px";
    o.appendChild(tag);
    if (items.length === 1 && !it0.f.item.locked) handles(u);
  }
  function label(it) {
    var f = it.f;
    if (it.kind === "deco") return (f.item.name || t(f.item.kind));
    var p = Ops.eff(f.sec, S.dev)[f.item.id];
    return (f.item.name || B.L(S.reg.blocks[f.item.type].label)) + (p ? " · " + p.w + "×" + p.h : "");
  }
  function handles(r) {
    [["nw", 0, 0], ["n", 0.5, 0], ["ne", 1, 0], ["e", 1, 0.5], ["se", 1, 1], ["s", 0.5, 1], ["sw", 0, 1], ["w", 0, 0.5]].forEach(function (h) {
      var d = fel("div", "o-h");
      d.setAttribute("data-h", h[0]);
      d.style.left = (r.x + r.w * h[1]) + "px"; d.style.top = (r.y + r.h * h[2]) + "px";
      ovl().appendChild(d);
    });
  }
  function secTag(r, sid) {
    var f = Ops.sec(S.doc, sid);
    if (!f) return;
    var tag = fel("div", "o-tag sec");
    tag.appendChild(fel("span", null, t("section") + " · " + (f.sec.name || "")));
    [["sec-up", "↑", t("moveUp"), f.index === 0], ["sec-down", "↓", t("moveDown"), f.index === f.page.sections.length - 1], ["sec-add", "+", t("addSection")],
     ["sec-dup", "⧉", t("dupSection")], ["sec-del", "✕", t("delSection")]].forEach(function (b) {
      if (b[3]) return;
      var x = fel("button", null, b[1]);
      x.type = "button"; x.title = b[2]; x.setAttribute("aria-label", b[2]); x.setAttribute("data-ovl-act", b[0]); x.setAttribute("data-sec", sid); x.tabIndex = -1;
      tag.appendChild(x);
    });
    tag.style.left = r.x + "px"; tag.style.top = (r.y - 4 / S.z) + "px";
    ovl().appendChild(tag);
  }
  function hover(tg, p) {
    var o = ovl(), old = FD.querySelector("#ade-ovl > .o-hover");
    if (old) old.remove();
    if (S.editing) return;
    var h = hit(tg, p);
    if (h.kind !== "item" || S.sel.indexOf(h.id) >= 0) return;
    var e = itemEl(h.id);
    if (e) put("o-hover", rectOf(e), o);
  }
  function flash(id) {
    setTimeout(function () { var e = itemEl(id) || secEl(id); if (e) { var d = put("o-flash", rectOf(e)); setTimeout(function () { d.remove(); }, 1300); } }, 60);
  }
  function reveal(id) {
    var e = id && (itemEl(id) || secEl(id));
    if (!e) return;
    var r = rectOf(e), st = $("#stage"), fr = $("#frame").getBoundingClientRect(), sr = st.getBoundingClientRect();
    var top = fr.top + r.y * S.z, bottom = top + r.h * S.z;
    if (top < sr.top + 40 || bottom > sr.bottom - 20) st.scrollTop += top - sr.top - 80;
  }

  // ================================================================ selection
  A.selItems = function () {
    return S.sel.map(function (id) { var f = Ops.find(S.doc, id); return f ? {id: id, kind: f.kind, f: f} : null; }).filter(Boolean);
  };
  A.selGroup = function () {
    var its = A.selItems();
    return its.length > 1 && its[0].f.item.group && its.every(function (x) { return x.f.item.group === its[0].f.item.group; });
  };
  function mates(id) {
    var f = Ops.find(S.doc, id);
    if (!f || !f.item.group) return [id];
    return (f.sec.blocks || []).concat(f.sec.decos || []).filter(function (x) { return x.group === f.item.group; }).map(function (x) { return x.id; });
  }
  function setSel(ids, secId) {
    S.sel = ids.slice();
    if (ids.length) { var f = Ops.find(S.doc, ids[0]); S.sec = f ? f.sec.id : null; } else if (secId !== undefined) S.sec = secId;
    selChanged();
  }
  A.setSel = setSel;
  function selChanged() { drawOverlay(); B.Props.render($("#props")); if (S.left === "layers") renderLeft(); if (B.AI) B.AI.refresh(); }
  A.placeOf = function (id) { var f = Ops.find(S.doc, id); return f ? Ops.eff(f.sec, S.dev)[id] || null : null; };
  A.setPlace = function (id, part) {
    var f0 = Ops.find(S.doc, id);
    if (!f0 || f0.item.locked) { if (f0) B.toast(t("lockedNoMove")); return; }
    A.commit(function (doc) {
      var f = Ops.find(doc, id), map = Ops.eff(f.sec, S.dev);
      if (!map[id]) return false;
      Object.keys(part).forEach(function (k) { map[id][k] = part[k]; });
      if (part.w !== undefined && map[id].x + map[id].w > COLS) map[id].x = COLS - map[id].w;
      Ops.write(f.sec, S.dev, map, [id]);
    }, t("position"));
  };
  A.setLocked = function (ids, on) {
    A.commit(function (doc) { ids.forEach(function (id) { var f = Ops.find(doc, id); if (f) { if (on) f.item.locked = true; else delete f.item.locked; } }); }, on ? t("lock") : t("unlock"));
  };
  A.setHidden = function (ids, dev, hide) {
    A.commit(function (doc) {
      ids.forEach(function (id) {
        var f = Ops.find(doc, id);
        if (!f) return;
        var hd = (f.item.hidden || []).filter(function (d) { return d !== dev; });
        if (hide) hd.push(dev);
        if (hd.length) f.item.hidden = hd; else delete f.item.hidden;
      });
    }, hide ? t("hideHere") : t("showHere"));
  };
  function pageItems() { // everything on the current page in reading order (current device)
    var pg = Ops.page(S.doc, S.page), out = [];
    (pg.sections || []).forEach(function (s) {
      RL.readingOrder(RL.placements(s, S.dev)).forEach(function (it) { out.push(it.id); });
      (s.blocks || []).forEach(function (b) { if (out.indexOf(b.id) < 0) out.push(b.id); });
      (s.decos || []).forEach(function (d) { out.push(d.id); });
    });
    return out;
  }
  A.cycle = function (dir) {
    var all = pageItems();
    if (!all.length) return;
    var i = S.sel.length ? all.indexOf(S.sel[0]) : -1;
    var id = all[(i + dir + all.length) % all.length];
    setSel([id]); reveal(id);
    var f = Ops.find(S.doc, id);
    announce(f ? (f.item.name || f.item.type || f.item.kind) : "");
  };
  A.selectAll = function () {
    var sid = curSec() || ((Ops.page(S.doc, S.page).sections || [])[0] || {}).id;
    var f = sid && Ops.sec(S.doc, sid);
    if (!f) return;
    setSel((f.sec.blocks || []).concat(f.sec.decos || []).map(function (x) { return x.id; }), sid);
  };

  // ================================================================ canvas events
  function hookFrame() {
    FD.addEventListener("pointerdown", onDown, true);
    FD.addEventListener("pointermove", onMove, true);
    FD.addEventListener("pointerup", onUp, true);
    FD.addEventListener("pointercancel", function () { if (D) { endDragVisuals(); D = null; drawOverlay(); } }, true);
    FD.addEventListener("click", onClick, true);
    FD.addEventListener("dblclick", onDbl, true);
    FD.addEventListener("contextmenu", onCtx, true);
    FD.addEventListener("keydown", function (e) { onKey(e, true); }, true);
    FD.addEventListener("submit", function (e) { if (!S.preview) { e.preventDefault(); e.stopPropagation(); } }, true);
    FD.addEventListener("dragstart", function (e) { if (!S.preview) e.preventDefault(); }, true);
    FD.addEventListener("focusin", function (e) {
      if (S.preview || S.editing || !e.target.closest || !e.target.closest("#app")) return;
      if (/^(INPUT|SELECT|TEXTAREA|BUTTON|A)$/.test(e.target.tagName)) e.target.blur();
    }, true);
    FD.addEventListener("pointerleave", function () { var h = FD.querySelector("#ade-ovl > .o-hover"); if (h) h.remove(); });
  }
  function pt(e) { return {x: e.clientX + F.scrollX, y: e.clientY + F.scrollY}; }
  function decoAt(se, sel, p) {
    var ds = B.$$(sel, se);
    for (var i = ds.length - 1; i >= 0; i--) {
      var r = rectOf(ds[i]), tol = 5 / S.z;
      if (p.x >= r.x - tol && p.x <= r.x + r.w + tol && p.y >= r.y - tol && p.y <= r.y + r.h + tol) return ds[i].getAttribute("data-deco-id");
    }
    return null;
  }
  function hit(tg, p) {
    if (!tg || !tg.closest) return {kind: "none"};
    var nav = tg.closest(".nav a[data-page-id], .sidebar a[data-page-id]");
    if (nav) return {kind: "nav", page: nav.getAttribute("data-page-id")};
    var chip = tg.closest("[data-hidden-block]");
    if (chip) { var cf = Ops.find(S.doc, chip.getAttribute("data-hidden-block")); return cf ? {kind: "item", id: cf.item.id, sec: cf.sec.id} : {kind: "none"}; }
    if (tg.closest(".appbar, .sidebar, .topbar")) return {kind: "shell"};
    var se = tg.closest(".ade-sec");
    if (!se) return {kind: "none"};
    var sid = se.getAttribute("data-sec-id");
    var d = decoAt(se, ".ade-decos.front .ade-deco", p);
    if (d) return {kind: "item", id: d, sec: sid};
    var blk = tg.closest(".ade-blk");
    if (blk) return {kind: "item", id: blk.getAttribute("data-block-id"), sec: sid};
    d = decoAt(se, ".ade-decos.back .ade-deco", p);
    if (d) return {kind: "item", id: d, sec: sid};
    return {kind: "sec", sec: sid};
  }
  function onDown(e) {
    if (S.preview || !S.doc) return;
    var tg = e.target;
    if (S.editing) { if (S.editing.el.contains(tg)) return; finishEdit(true); }
    B.closeMenus();
    if (tg.closest && tg.closest("[data-ovl-act]")) { e.preventDefault(); return; }
    if (e.button !== 0 && e.button !== 2) return;
    e.preventDefault();
    try { F.focus(); } catch (x) { /* ignore */ }
    var p = pt(e);
    var hd = tg.closest && tg.closest("[data-h]");
    if (hd && e.button === 0) { startResize(e, hd.getAttribute("data-h"), p); return; }
    var h = hit(tg, p), multi = e.shiftKey || e.ctrlKey || e.metaKey;
    if (h.kind === "item") {
      var ids = mates(h.id);
      if (e.button === 2) { if (S.sel.indexOf(h.id) < 0) setSel(ids); return; }
      if (multi) {
        var on = S.sel.indexOf(h.id) >= 0;
        var f0 = Ops.find(S.doc, h.id), cur = S.sel.filter(function (id) { var f = Ops.find(S.doc, id); return f && f.sec.id === f0.sec.id; });
        setSel(on ? cur.filter(function (id) { return ids.indexOf(id) < 0; }) : cur.concat(ids.filter(function (id) { return cur.indexOf(id) < 0; })));
        return;
      }
      var wasSel = S.sel.indexOf(h.id) >= 0;
      if (!wasSel) setSel(ids);
      D = {mode: "move", start: p, hitId: h.id, alt: e.altKey, moved: false, wasSel: wasSel};
      capture(e);
      return;
    }
    if (h.kind === "sec") {
      if (e.button === 2) { if (!S.sel.length || curSec() !== h.sec) setSel([], h.sec); return; }
      if (!multi) S.sel = [];
      S.sec = h.sec;
      selChanged();
      D = {mode: "marquee", start: p, sec: h.sec, base: multi ? S.sel.slice() : [], moved: false};
      capture(e);
      return;
    }
    if (e.button === 0 && (S.sel.length || S.sec)) { S.sel = []; S.sec = null; selChanged(); }
  }
  function capture(e) { try { e.target.setPointerCapture(e.pointerId); } catch (x) { /* element gone */ } }
  function onMove(e) {
    if (S.preview) return;
    var p = pt(e);
    if (!D) { if (!S.editing && e.buttons === 0) hover(e.target, p); return; }
    if (!D.moved) {
      if (Math.abs(p.x - D.start.x) + Math.abs(p.y - D.start.y) < 4) return;
      D.moved = true;
      if (!startDrag()) { D = null; return; }
    }
    if (D.mode === "move") dragMove(p, e); else if (D.mode === "resize") resizeMove(p, e); else if (D.mode === "marquee") marqueeMove(p, e);
  }
  function onUp(e) {
    if (S.preview || !D) return;
    var d = D;
    D = null;
    if (!d.moved) {
      // like slides: the first click picks the group, a second click on a member picks just that member
      if (d.mode === "move" && d.wasSel && S.sel.length > 1 && !(e.shiftKey || e.ctrlKey || e.metaKey)) setSel([d.hitId]);
      return;
    }
    endDragVisuals(d);
    if (d.mode === "move") dropMove(d, e); else if (d.mode === "resize") dropResize(d); else { selChanged(); }
  }
  function onClick(e) {
    if (S.preview) return;
    var ov = e.target.closest && e.target.closest("[data-ovl-act]");
    e.preventDefault(); e.stopPropagation();
    if (ov) { ovlAct(ov.getAttribute("data-ovl-act"), ov.getAttribute("data-sec"), ov); return; }
    if (S.editing) return;
    var a = e.target.closest && e.target.closest(".nav a[data-page-id], .sidebar a[data-page-id]");
    if (a && e.detail <= 1) gotoPage(a.getAttribute("data-page-id"));
  }
  function onDbl(e) {
    if (S.preview) return;
    e.preventDefault(); e.stopPropagation();
    var te = e.target.closest && e.target.closest("[data-edit]");
    if (te) {
      var blk = te.closest(".ade-blk");
      if (blk) { startEdit(te, te.getAttribute("data-edit"), blk.getAttribute("data-block-id")); return; }
      if (te.getAttribute("data-edit").charAt(0) === "@") { startEdit(te, te.getAttribute("data-edit"), null); return; }
    }
    var b = e.target.closest && e.target.closest(".ade-blk");
    if (b) {
      var f = Ops.find(S.doc, b.getAttribute("data-block-id"));
      if (f && f.item.type === "image") { var up = $('#props [data-key="prop.src"]'); if (up) up.click(); }
      else A.editFirstText();
    }
  }
  function onCtx(e) {
    if (S.preview) return;
    e.preventDefault(); e.stopPropagation();
    var r = $("#frame").getBoundingClientRect();
    var x = r.left + e.clientX * S.z, y = r.top + e.clientY * S.z;
    var nav = e.target.closest && e.target.closest(".nav a[data-page-id], .sidebar a[data-page-id]");
    if (nav) { pageMenuAt(x, y, nav.getAttribute("data-page-id")); return; }
    var items = A.selItems();
    if (items.length) itemMenu(x, y, items, e.target.closest && e.target.closest("[data-edit]"));
    else if (S.sec) secMenu(x, y, S.sec);
  }
  function ovlAct(act, sid) {
    if (act === "sec-up") A.moveSection(sid, -1);
    else if (act === "sec-down") A.moveSection(sid, 1);
    else if (act === "sec-dup") A.dupSection(sid);
    else if (act === "sec-del") A.delSection(sid);
    else if (act === "sec-add") { var r = $("#frame").getBoundingClientRect(), se = secEl(sid), sr = rectOf(se); sectionMenuAt(r.left + sr.x * S.z, r.top + sr.y * S.z, sid); }
  }

  // ---------------------------------------------------------------- move
  function startDrag() {
    if (D.mode === "marquee") return true;
    if (D.mode === "resize") return true;
    var f0 = Ops.find(S.doc, D.hitId);
    if (!f0) return false;
    D.sec = f0.sec.id;
    var ids = S.sel.filter(function (id) { var f = Ops.find(S.doc, id); return f && f.sec.id === D.sec; });
    if (ids.some(function (id) { return Ops.find(S.doc, id).item.locked; }) && !D.alt) { B.toast(t("lockedNoMove")); return false; }
    D.blocks = ids.filter(function (id) { return Ops.find(S.doc, id).kind === "block"; });
    D.decos = ids.filter(function (id) { return Ops.find(S.doc, id).kind === "deco"; });
    D.blocks = D.blocks.filter(function (id) { return itemEl(id); });
    D.g = geom(D.sec);
    D.map = Ops.eff(f0.sec, S.dev);
    D.r0 = {}; D.p0 = {}; D.d0 = {};
    D.blocks.forEach(function (id) { D.r0[id] = rectOf(itemEl(id)); D.p0[id] = D.map[id]; itemEl(id).classList.add("o-dragging"); });
    D.decos.forEach(function (id) { var d = Ops.find(S.doc, id).item; D.d0[id] = clone(RL.decoPlace(d, S.dev)); D.r0[id] = rectOf(itemEl(id)); });
    D.sr = rectOf(secEl(D.sec));
    clearOvl();
    return D.blocks.length + D.decos.length > 0;
  }
  function cols(G) {
    var c = put("o-cols", {x: G.left, y: G.sec.y, w: G.w, h: G.sec.h});
    c.style.columnGap = G.gap + "px";
    for (var i = 0; i < COLS; i++) c.appendChild(fel("i"));
  }
  function guide(x, y, w, h) { put("o-guide", {x: x, y: y, w: w || 1 / S.z, h: h || 1 / S.z}); }
  function guidesFor(u, others) {
    var tol = 1.5;
    others.forEach(function (o) {
      [[u.x, o.x], [u.x, o.x + o.w], [u.x + u.w, o.x + o.w], [u.x + u.w, o.x], [u.x + u.w / 2, o.x + o.w / 2]].forEach(function (pr) {
        if (Math.abs(pr[0] - pr[1]) < tol) { var y0 = Math.min(u.y, o.y), y1 = Math.max(u.y + u.h, o.y + o.h); guide(pr[1], y0, 0, y1 - y0); }
      });
      [[u.y, o.y], [u.y + u.h, o.y + o.h], [u.y, o.y + o.h], [u.y + u.h, o.y]].forEach(function (pr) {
        if (Math.abs(pr[0] - pr[1]) < tol) { var x0 = Math.min(u.x, o.x), x1 = Math.max(u.x + u.w, o.x + o.w); guide(x0, pr[1], x1 - x0, 0); }
      });
    });
  }
  function dragMove(p, e) {
    var dx = p.x - D.start.x, dy = p.y - D.start.y;
    if (e.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0; }
    clearOvl();
    D.copy = e.altKey || D.alt;
    if (D.blocks.length) {
      var tsid = D.decos.length ? D.sec : (secAt(p) || D.sec), G = tsid === D.sec ? D.g : geom(tsid);
      var a = D.blocks[0], r0 = D.r0[a], a0 = D.p0[a];
      var ax = G.colAt(r0.x + dx - G.left), ay = G.rowAt(r0.y + dy - G.top);
      var ps = {};
      D.blocks.forEach(function (id) { var q = D.p0[id]; ps[id] = {x: ax + q.x - a0.x, y: ay + q.y - a0.y, w: q.w, h: q.h}; });
      var lo = Infinity, hi = -Infinity, ly = Infinity;
      D.blocks.forEach(function (id) { lo = Math.min(lo, ps[id].x); hi = Math.max(hi, ps[id].x + ps[id].w); ly = Math.min(ly, ps[id].y); });
      var sx = lo < 0 ? -lo : hi > COLS ? COLS - hi : 0, sy = ly < 0 ? -ly : 0;
      D.blocks.forEach(function (id) { ps[id].x += sx; ps[id].y += sy; });
      D.target = {sec: tsid, ps: ps};
      cols(G);
      var gr = D.blocks.map(function (id) { var c = G.cell(ps[id]); put("o-ghost", c); return c; });
      var others = (Ops.sec(S.doc, tsid).sec.blocks || []).filter(function (b) { return D.blocks.indexOf(b.id) < 0 && itemEl(b.id); }).map(function (b) { return rectOf(itemEl(b.id)); });
      guidesFor(union(gr), others);
      D.blocks.forEach(function (id) { itemEl(id).style.transform = "translate(" + dx + "px," + dy + "px)"; });
      var u = union(gr), sz = fel("div", "o-size", ps[a].x + 1 + " , " + ps[a].y + (D.copy ? "  +" : ""));
      sz.style.left = u.x + "px"; sz.style.top = (u.y + u.h + 4) + "px";
      ovl().appendChild(sz);
    }
    if (D.decos.length) {
      var sr = D.sr, snapX = null, snapY = null;
      var b0 = union(D.decos.map(function (id) { return D.r0[id]; }));
      var nx = b0.x + dx, ny = b0.y + dy, tol = 6 / S.z;
      var xs = [sr.x, sr.x + sr.w / 2, sr.x + sr.w], ys = [sr.y, sr.y + sr.h / 2, sr.y + sr.h];
      (Ops.sec(S.doc, D.sec).sec.blocks || []).forEach(function (b) { var e2 = itemEl(b.id); if (e2) { var r = rectOf(e2); xs.push(r.x, r.x + r.w, r.x + r.w / 2); ys.push(r.y, r.y + r.h, r.y + r.h / 2); } });
      [[nx, 0], [nx + b0.w / 2, b0.w / 2], [nx + b0.w, b0.w]].forEach(function (c) { xs.forEach(function (x) { if (snapX === null && Math.abs(c[0] - x) < tol) { snapX = x - c[1]; guide(x, Math.min(sr.y, ny), 0, Math.max(sr.h, ny + b0.h - sr.y)); } }); });
      [[ny, 0], [ny + b0.h / 2, b0.h / 2], [ny + b0.h, b0.h]].forEach(function (c) { ys.forEach(function (y) { if (snapY === null && Math.abs(c[0] - y) < tol) { snapY = y - c[1]; guide(sr.x, y, sr.w, 0); } }); });
      var ddx = (snapX === null ? nx : snapX) - b0.x, ddy = (snapY === null ? ny : snapY) - b0.y;
      D.dps = {};
      D.decos.forEach(function (id) {
        var q = clone(D.d0[id]);
        q.x = Math.round((q.x + ddx / sr.w * 100) * 100) / 100; q.y = Math.round(q.y + ddy);
        D.dps[id] = q;
        var n = itemEl(id); n.style.left = q.x + "%"; n.style.top = q.y + "px";
      });
    }
  }
  function endDragVisuals(d) {
    d = d || D || {};
    (d.blocks || []).forEach(function (id) { var n = itemEl(id); if (n) { n.classList.remove("o-dragging"); n.style.transform = ""; } });
    clearOvl();
  }
  function dropMove(d, e) {
    var copy = e.altKey || d.alt, dev = S.dev, newSel = [];
    A.commit(function (doc) {
      var taken = Ops.taken(doc), gmap = {};
      var src = Ops.sec(doc, d.sec).sec;
      if (d.blocks.length && d.target) {
        var dst = Ops.sec(doc, d.target.sec).sec, ids = d.blocks.slice(), now = ids.slice();
        if (copy) {
          now = ids.map(function (id) {
            var c = Ops.reId(Ops.find(doc, id).item, taken, gmap);
            delete c.locked;
            DEVS_OTHER(dev).forEach(function (x) { delete c.place[x]; });
            dst.blocks.push(c);
            return c.id;
          });
        } else if (dst !== src) {
          ids.forEach(function (id) {
            var i = src.blocks.map(function (b) { return b.id; }).indexOf(id), b = src.blocks.splice(i, 1)[0];
            DEVS_OTHER(dev).forEach(function (x) { delete b.place[x]; });
            dst.blocks.push(b);
          });
        }
        if (dev !== "desktop" && (copy || dst !== src)) { // keep the desktop arrangement sensible: new arrivals go to its end
          var dm = Ops.eff(dst, "desktop", now);
          var base = Ops.bottom(dm) + (Object.keys(dm).length ? 2 : 0);
          now.forEach(function (id, k) { var q = d.target.ps[ids[k]]; dm[id] = {x: q.x, y: base + (q.y - d.target.ps[ids[0]].y), w: d.p0[ids[k]].w, h: q.h}; });
          Ops.write(dst, "desktop", dm, now);
        }
        var map = Ops.eff(dst, dev, now);
        now.forEach(function (id, k) { map[id] = d.target.ps[ids[k]]; });
        Ops.write(dst, dev, map, now);
        newSel = newSel.concat(now);
      }
      if (d.decos.length && d.dps) {
        d.decos.forEach(function (id) {
          var f = Ops.find(doc, id), q = d.dps[id], it = f.item;
          if (copy) { it = Ops.reId(it, taken, gmap); delete it.locked; src.decos.push(it); }
          it.place[dev] = q;
          newSel.push(it.id);
        });
      }
    }, copy ? t("duplicate") : t("position"));
    if (newSel.length) setSel(newSel);
  }
  function DEVS_OTHER(dev) { return ["tablet", "mobile"].filter(function (x) { return x !== dev; }); }

  // ---------------------------------------------------------------- resize
  function startResize(e, h, p) {
    var id = S.sel[0], f = Ops.find(S.doc, id);
    if (!f || f.item.locked || !itemEl(id)) return;
    D = {mode: "resize", h: h, start: p, id: id, kind: f.kind, sec: f.sec.id, moved: false};
    D.g = geom(f.sec.id); D.r0 = rectOf(itemEl(id)); D.sr = rectOf(secEl(f.sec.id));
    if (f.kind === "block") D.p0 = Ops.eff(f.sec, S.dev)[id]; else D.d0 = clone(RL.decoPlace(f.item, S.dev));
    capture(e);
  }
  function resizeMove(p, e) {
    var dx = p.x - D.start.x, dy = p.y - D.start.y, h = D.h, G = D.g, r0 = D.r0;
    clearOvl();
    if (D.kind === "block") {
      var q = clone(D.p0);
      if (h.indexOf("e") >= 0) q.w = clamp(G.colAt(r0.x + r0.w + dx - G.left + G.gap) - q.x, 1, COLS - q.x);
      if (h.indexOf("w") >= 0) { var left = clamp(G.colAt(r0.x + dx - G.left), 0, D.p0.x + D.p0.w - 1); q.w = D.p0.x + D.p0.w - left; q.x = left; }
      if (h.indexOf("s") >= 0) q.h = Math.max(1, G.rowAt(r0.y + r0.h + dy - G.top) - q.y);
      if (h.indexOf("n") >= 0) { var top = clamp(G.rowAt(r0.y + dy - G.top), 0, D.p0.y + D.p0.h - 1); q.h = D.p0.y + D.p0.h - top; q.y = top; }
      D.q = q;
      cols(G);
      var c = G.cell(q);
      put("o-ghost", c);
      var sz = fel("div", "o-size", q.w + " × " + q.h);
      sz.style.left = c.x + "px"; sz.style.top = (c.y + c.h + 4) + "px";
      ovl().appendChild(sz);
    } else {
      var sr = D.sr, x = r0.x, y = r0.y, w = r0.w, hh = r0.h;
      if (h.indexOf("e") >= 0) w = Math.max(4, r0.w + dx);
      if (h.indexOf("w") >= 0) { w = Math.max(4, r0.w - dx); x = r0.x + r0.w - w; }
      if (h.indexOf("s") >= 0) hh = Math.max(2, r0.h + dy);
      if (h.indexOf("n") >= 0) { hh = Math.max(2, r0.h - dy); y = r0.y + r0.h - hh; }
      if (e.shiftKey && h.length === 2) { var k = Math.max(w / r0.w, hh / r0.h); w = r0.w * k; hh = r0.h * k; if (h.indexOf("w") >= 0) x = r0.x + r0.w - w; if (h.indexOf("n") >= 0) y = r0.y + r0.h - hh; }
      var nq = clone(D.d0);
      nq.x = Math.round((x - sr.x) / sr.w * 10000) / 100; nq.w = Math.max(0.1, Math.round(w / sr.w * 10000) / 100);
      nq.y = Math.round(y - sr.y); nq.h = Math.max(1, Math.round(hh));
      D.q = nq;
      var n = itemEl(D.id);
      n.style.left = nq.x + "%"; n.style.top = nq.y + "px"; n.style.width = nq.w + "%"; n.style.height = nq.h + "px";
      put("o-box deco", {x: x, y: y, w: w, h: hh});
    }
  }
  function dropResize(d) {
    if (!d.q) return;
    A.commit(function (doc) {
      var f = Ops.find(doc, d.id);
      if (d.kind === "block") { var map = Ops.eff(f.sec, S.dev); map[d.id] = d.q; Ops.write(f.sec, S.dev, map, [d.id]); }
      else f.item.place[S.dev] = d.q;
    }, t("position"));
  }

  // ---------------------------------------------------------------- marquee
  function marqueeMove(p) {
    clearOvl();
    var r = {x: Math.min(p.x, D.start.x), y: Math.min(p.y, D.start.y), w: Math.abs(p.x - D.start.x), h: Math.abs(p.y - D.start.y)};
    put("o-marq", r);
    var f = Ops.sec(S.doc, D.sec);
    var hits = (f.sec.blocks || []).concat(f.sec.decos || []).filter(function (it) {
      var e = itemEl(it.id);
      return e && RL.overlaps(r, rectOf(e));
    }).map(function (it) { return it.id; });
    S.sel = D.base.concat(hits.filter(function (id) { return D.base.indexOf(id) < 0; }));
    S.sel.forEach(function (id) { var e = itemEl(id); if (e) put("o-box", rectOf(e)); });
  }

  // ================================================================ text editing in place
  function textSpec(blockId, path) {
    var fixed = {"@site.name": 80, "@site.subtitle": 160, "@site.user": 80};
    if (path.charAt(0) === "@") return {kind: "text", max: fixed[path] || 60};
    var f = Ops.find(S.doc, blockId);
    if (!f) return {kind: "text", max: 200};
    var sp = {kind: "dict", fields: S.reg.blocks[f.item.type].props};
    path.split(".").forEach(function (k) {
      if (!sp) return;
      if (sp.kind === "list") { sp = /^\d+$/.test(k) ? sp.item : null; return; }
      var fields = sp.kind === "dict" ? sp.fields : sp.kind === undefined || typeof sp.kind === "object" ? sp : null;
      sp = fields ? fields[k] : null;
    });
    return sp && sp.kind === "text" ? sp : {kind: "text", max: 200};
  }
  function textValue(doc, blockId, path) {
    var m;
    if ((m = /^@site\.(name|subtitle|user)$/.exec(path))) return doc[m[1]] || "";
    if ((m = /^@page\.([a-z0-9-]+)\.nav$/.exec(path))) { var pg = Ops.page(doc, m[1]); return pg ? pg.nav || pg.title || "" : ""; }
    if ((m = /^@group\.([a-z0-9-]+)\.label$/.exec(path))) { var g = (doc.groups || []).filter(function (x) { return x.id === m[1]; })[0]; return g ? g.label || "" : ""; }
    var f = Ops.find(doc, blockId);
    var v = f ? RD.getPath(f.item.props, path) : "";
    return v == null ? "" : String(v);
  }
  function applyText(doc, blockId, path, v) {
    var m;
    if ((m = /^@site\.(name|subtitle|user)$/.exec(path))) { doc[m[1]] = v; return; }
    if ((m = /^@page\.([a-z0-9-]+)\.nav$/.exec(path))) { var pg = Ops.page(doc, m[1]); if (pg) pg.nav = v || pg.title || pg.nav; return; }
    if ((m = /^@group\.([a-z0-9-]+)\.label$/.exec(path))) { var g = (doc.groups || []).filter(function (x) { return x.id === m[1]; })[0]; if (g) g.label = v; return; }
    var f = Ops.find(doc, blockId);
    if (f) RD.setPath(f.item.props, path, v);
  }
  function startEdit(te, path, blockId) {
    finishEdit(true);
    var spec = textSpec(blockId, path), val = textValue(S.doc, blockId, path);
    te.classList.remove("ade-ph"); te.removeAttribute("data-ph");
    te.textContent = val;
    te.setAttribute("contenteditable", "plaintext-only");
    te.setAttribute("spellcheck", "false");
    S.editing = {el: te, path: path, blockId: blockId, orig: val, multi: spec.max >= 1000, max: spec.max};
    te.addEventListener("keydown", editKey);
    te.addEventListener("blur", editBlur);
    try { F.focus(); } catch (x) { /* ignore */ }
    te.focus();
    var r = FD.createRange(); r.selectNodeContents(te);
    var s = F.getSelection(); s.removeAllRanges(); s.addRange(r);
    drawOverlay();
    var st = $("#status"); if (st) st.textContent = S.editing.multi ? t("editHint2") : t("editHint1");
  }
  function editKey(e) {
    if (!S.editing) return;
    e.stopPropagation();
    if (e.key === "Escape") { e.preventDefault(); finishEdit(false); }
    else if (e.key === "Enter" && (!S.editing.multi || e.ctrlKey || e.metaKey)) { e.preventDefault(); finishEdit(true); }
    else if (e.key === "Tab") { e.preventDefault(); finishEdit(true); }
  }
  function editBlur() { setTimeout(function () { if (S.editing && FD.activeElement !== S.editing.el) finishEdit(true); }, 0); }
  function finishEdit(saveIt) {
    var ed = S.editing;
    if (!ed) return;
    S.editing = null;
    ed.el.removeEventListener("keydown", editKey);
    ed.el.removeEventListener("blur", editBlur);
    ed.el.removeAttribute("contenteditable");
    var v = B.cleanText(ed.el.innerText || "", ed.max, ed.multi);
    v = ed.multi ? v.replace(/\n+$/, "") : v.trim();
    if (saveIt && v !== ed.orig) A.commit(function (doc) { applyText(doc, ed.blockId, ed.path, v); }, t("editText"));
    else { FR.update(S.doc, false, S.page); updateStatus(); }
    try { F.focus(); } catch (x) { /* ignore */ }
  }
  A.finishEdit = finishEdit;
  A.editFirstText = function () {
    if (S.sel.length !== 1) return;
    var e = itemEl(S.sel[0]);
    var te = e && e.querySelector("[data-edit]");
    if (te) startEdit(te, te.getAttribute("data-edit"), S.sel[0]);
  };

  // ================================================================ keyboard
  function onKey(e, fromFrame) {
    if (S.editing || !S.doc || e.defaultPrevented) return; // a control already handled it (e.g. Alt+↑/↓ on a list handle)
    if (e.target && e.target.isConnected === false) return; // its panel was rebuilt while handling the key
    var tg = e.target, typing = tg && (/^(INPUT|TEXTAREA|SELECT)$/.test(tg.tagName) || tg.isContentEditable);
    if (typing && !fromFrame) return;
    if ($(".scrim") || $(".menu")) return;
    var k = e.key, mod = e.ctrlKey || e.metaKey, lk = k && k.length === 1 ? k.toLowerCase() : k;
    if (S.preview) { if (k === "Escape") { e.preventDefault(); setPreview(false); } return; }
    if (mod && lk === "z") { e.preventDefault(); if (e.shiftKey) A.redo(); else A.undo(); return; }
    if (mod && lk === "y") { e.preventDefault(); A.redo(); return; }
    // Enter / Tab / Esc keep their meaning on the panels' buttons; the selection shortcuts work from everywhere except
    // text fields, the tab strip and list handles (Alt+arrows reorder there)
    var inPanel = !fromFrame && tg.closest && tg.closest("#left, #right, #top, #bars");
    var canvas = fromFrame || !inPanel;
    if (inPanel && (tg.closest("[role=tablist]") || e.altKey)) return;
    if (!canvas && !(mod && "cxvdga".indexOf(lk) >= 0) && k !== "Delete" && !(k && k.indexOf("Arrow") === 0 && S.sel.length)) return;
    if (mod && lk === "c") { e.preventDefault(); A.copy(); }
    else if (mod && lk === "x") { e.preventDefault(); A.cut(); }
    else if (mod && lk === "v") { e.preventDefault(); A.paste(); }
    else if (mod && lk === "d") { e.preventDefault(); A.duplicate(); }
    else if (mod && lk === "g") { e.preventDefault(); if (e.shiftKey) A.ungroup(); else A.group(); }
    else if (mod && lk === "a") { e.preventDefault(); A.selectAll(); }
    else if (k === "Delete" || k === "Backspace") { if (S.sel.length) { e.preventDefault(); A.removeSel(); } }
    else if (k && k.indexOf("Arrow") === 0) {
      if (!S.sel.length) return;
      e.preventDefault();
      A.nudge(k === "ArrowLeft" ? -1 : k === "ArrowRight" ? 1 : 0, k === "ArrowUp" ? -1 : k === "ArrowDown" ? 1 : 0, e.shiftKey);
    }
    else if (k === "Escape") { if (S.sel.length) setSel([], S.sec); else if (S.sec) setSel([], null); }
    else if ((k === "Enter" || k === "F2") && S.sel.length === 1) { e.preventDefault(); A.editFirstText(); }
    else if (k === "Enter" && fromFrame && !S.sel.length) { e.preventDefault(); A.cycle(1); } // keyboard entry into the canvas
    else if (k === "Tab" && fromFrame && S.sel.length) {
      // Tab walks the elements in reading order; past the last (or before the first) it leaves the canvas: no keyboard trap
      var all = pageItems(), j = all.indexOf(S.sel[0]) + (e.shiftKey ? -1 : 1);
      if (j < 0 || j >= all.length) { setSel([], null); return; }
      e.preventDefault(); A.cycle(e.shiftKey ? -1 : 1);
    }
  }

  // ================================================================ element actions
  A.nudge = function (dx, dy, big) {
    var items = A.selItems().filter(function (x) { return !x.f.item.locked; });
    if (!items.length) { B.toast(t("lockedNoMove")); return; }
    var n = big ? 4 : 1;
    A.commit(function (doc) {
      var bySec = {};
      items.forEach(function (it) { var f = Ops.find(doc, it.id); (bySec[f.sec.id] = bySec[f.sec.id] || {sec: f.sec, ids: []}).ids.push(it.id); });
      Object.keys(bySec).forEach(function (sid) {
        var g = bySec[sid], map = Ops.eff(g.sec, S.dev), moved = [];
        g.ids.forEach(function (id) {
          var f = Ops.find(doc, id);
          if (f.kind === "block") { var p = map[id]; if (!p) return; p.x = clamp(p.x + dx * n, 0, COLS - p.w); p.y = Math.max(0, p.y + dy * n); moved.push(id); }
          else { var q = clone(RL.decoPlace(f.item, S.dev)); q.x = Math.round((q.x + dx * (big ? 5 : 0.5)) * 100) / 100; q.y += dy * (big ? 10 : 1); f.item.place[S.dev] = q; }
        });
        if (moved.length) Ops.write(g.sec, S.dev, map, moved);
      });
    }, t("position"));
  };
  A.copy = function (silent) {
    var items = A.selItems();
    if (!items.length) return false;
    var tables = {};
    items.forEach(function (it) {
      var pr = it.f.item.props || {};
      [pr.source, pr.target].forEach(function (tid) { if (tid && S.doc.data.tables[tid]) tables[tid] = clone(S.doc.data.tables[tid]); });
    });
    S.clip = {items: items.map(function (it) { return {kind: it.kind, item: clone(it.f.item), sec: it.f.sec.id}; }), tables: tables};
    if (!silent) B.toast(t("copied", {n: items.length}));
    return true;
  };
  A.cut = function () { if (A.copy(true)) { A.removeSel(); B.toast(t("copied", {n: S.clip.items.length})); } };
  function targetSec() {
    var pg = Ops.page(S.doc, S.page), sid = curSec();
    if (sid && Ops.sec(S.doc, sid) && Ops.sec(S.doc, sid).page.id === S.page) return sid;
    var ss = pg.sections || [];
    return ss.length ? ss[ss.length - 1].id : null;
  }
  function ensureSec(doc, sid, taken) {
    var f = sid && Ops.sec(doc, sid);
    if (f) return f.sec;
    var s = Ops.newSection(doc, S.reg, "blank", taken);
    Ops.page(doc, S.page).sections.push(s);
    return s;
  }
  // put copies of blocks into a section keeping their arrangement: below everything there (or right under the originals)
  function placeCopies(sec, pairs, below) {
    ["desktop", S.dev].filter(function (d, i, a) { return a.indexOf(d) === i; }).forEach(function (dev) {
      if (dev !== "desktop" && !Ops.hasOwn(sec, dev)) return;
      var news = pairs.map(function (p) { return p[1].id; }), map = Ops.eff(sec, dev, news);
      var src = pairs.map(function (p) { return map[p[0]] || p[1].place[dev] || p[1].place.desktop; });
      var minY = Math.min.apply(null, src.map(function (q) { return q.y; })), maxY = Math.max.apply(null, src.map(function (q) { return q.y + q.h; }));
      var base = below ? maxY : Ops.bottom(map) + (Object.keys(map).length ? 2 : 0);
      pairs.forEach(function (p, k) { var q = src[k]; map[p[1].id] = {x: q.x, y: base + q.y - minY, w: q.w, h: q.h}; });
      Ops.write(sec, dev, map, news);
    });
  }
  function pasteInto(doc, sec, clip, sameSpot) {
    var taken = Ops.taken(doc), gmap = {}, out = [], pairs = [];
    Object.keys(clip.tables || {}).forEach(function (tid) { if (!doc.data.tables[tid]) doc.data.tables[tid] = clone(clip.tables[tid]); });
    clip.items.forEach(function (c) {
      var n = Ops.reId(c.item, taken, gmap);
      delete n.locked;
      if (c.kind === "block") {
        DEVS_OTHER("").forEach(function (x) { delete n.place[x]; });
        sec.blocks.push(n); pairs.push([c.item.id, n]);
      } else {
        if (c.sec === sec.id || sameSpot) Object.keys(n.place).forEach(function (d) { n.place[d].y += 16; n.place[d].x = Math.round((n.place[d].x + 2) * 100) / 100; });
        sec.decos.push(n);
      }
      out.push(n.id);
    });
    if (pairs.length) placeCopies(sec, pairs, sameSpot);
    return out;
  }
  A.paste = function () {
    if (!S.clip || !S.clip.items.length) { B.toast(t("clipEmpty")); return; }
    var sid = targetSec(), ids = [];
    A.commit(function (doc) {
      var sec = ensureSec(doc, sid, Ops.taken(doc));
      ids = pasteInto(doc, sec, S.clip, false);
    }, t("paste"));
    setSel(ids);
    if (ids[0]) { reveal(ids[0]); flash(ids[0]); }
    B.toast(t("pasted", {n: ids.length}));
  };
  A.duplicate = function () {
    var items = A.selItems();
    if (!items.length) return;
    var clip = {items: items.map(function (it) { return {kind: it.kind, item: clone(it.f.item), sec: it.f.sec.id}; }), tables: {}};
    var sid = items[0].f.sec.id, ids = [];
    A.commit(function (doc) { ids = pasteInto(doc, Ops.sec(doc, sid).sec, {items: clip.items.filter(function (c) { return c.sec === sid; }), tables: {}}, true); }, t("duplicate"));
    setSel(ids);
  };
  A.removeSel = function () {
    var items = A.selItems(), locked = items.filter(function (x) { return x.f.item.locked; });
    var ids = items.filter(function (x) { return !x.f.item.locked; }).map(function (x) { return x.id; });
    if (locked.length) B.toast(t("lockedNoDel"));
    if (!ids.length) return;
    A.commit(function (doc) {
      ids.forEach(function (id) { var f = Ops.find(doc, id); if (f) f.list.splice(f.index, 1); });
    }, t("del"));
    S.sel = []; selChanged();
  };
  A.group = function () {
    var items = A.selItems();
    if (items.length < 2) { B.toast(t("needTwo")); return; }
    if (items.some(function (x) { return x.f.sec.id !== items[0].f.sec.id; })) { B.toast(t("sameSection"), true); return; }
    A.commit(function (doc) {
      var gid = RD.uid("g", Ops.taken(doc));
      items.forEach(function (it) { Ops.find(doc, it.id).item.group = gid; });
    }, t("group"));
  };
  A.ungroup = function () {
    var items = A.selItems();
    A.commit(function (doc) { items.forEach(function (it) { delete Ops.find(doc, it.id).item.group; }); }, t("ungroup"));
  };
  A.align = function (how) {
    var items = A.selItems();
    if (items.length < 2) { B.toast(t("needTwo")); return; }
    var sid = items[0].f.sec.id;
    if (items.some(function (x) { return x.f.sec.id !== sid; })) { B.toast(t("sameSection"), true); return; }
    A.commit(function (doc) {
      var sec = Ops.sec(doc, sid).sec, dev = S.dev;
      var bl = items.filter(function (x) { return x.kind === "block" && !x.f.item.locked; }).map(function (x) { return x.id; });
      var map = Ops.eff(sec, dev), ps = bl.map(function (id) { return map[id]; }).filter(Boolean);
      if (ps.length >= 2) {
        var L = Math.min.apply(null, ps.map(function (p) { return p.x; })), R = Math.max.apply(null, ps.map(function (p) { return p.x + p.w; }));
        var T = Math.min.apply(null, ps.map(function (p) { return p.y; })), Bt = Math.max.apply(null, ps.map(function (p) { return p.y + p.h; }));
        bl.forEach(function (id) {
          var p = map[id];
          if (!p) return;
          if (how === "left") p.x = L; if (how === "right") p.x = R - p.w; if (how === "center") p.x = Math.round((L + R) / 2 - p.w / 2);
          if (how === "top") p.y = T; if (how === "bottom") p.y = Bt - p.h; if (how === "middle") p.y = Math.round((T + Bt) / 2 - p.h / 2);
        });
        Ops.write(sec, dev, map, bl);
      }
      var dl = items.filter(function (x) { return x.kind === "deco" && !x.f.item.locked; });
      if (dl.length >= 2) {
        var dp = dl.map(function (x) { var f = Ops.find(doc, x.id); return {f: f, q: clone(RL.decoPlace(f.item, dev))}; });
        var l = Math.min.apply(null, dp.map(function (o) { return o.q.x; })), r = Math.max.apply(null, dp.map(function (o) { return o.q.x + o.q.w; }));
        var tp = Math.min.apply(null, dp.map(function (o) { return o.q.y; })), bt = Math.max.apply(null, dp.map(function (o) { return o.q.y + o.q.h; }));
        dp.forEach(function (o) {
          var q = o.q;
          if (how === "left") q.x = l; if (how === "right") q.x = r - q.w; if (how === "center") q.x = (l + r) / 2 - q.w / 2;
          if (how === "top") q.y = tp; if (how === "bottom") q.y = bt - q.h; if (how === "middle") q.y = Math.round((tp + bt) / 2 - q.h / 2);
          q.x = Math.round(q.x * 100) / 100;
          o.f.item.place[dev] = q;
        });
      }
    }, t("align"));
  };
  A.distribute = function (axis) {
    var items = A.selItems();
    if (items.length < 3) { B.toast(t("needThree")); return; }
    var sid = items[0].f.sec.id;
    if (items.some(function (x) { return x.f.sec.id !== sid; })) { B.toast(t("sameSection"), true); return; }
    A.commit(function (doc) {
      var sec = Ops.sec(doc, sid).sec, dev = S.dev, map = Ops.eff(sec, dev);
      var bl = items.filter(function (x) { return x.kind === "block" && map[x.id] && !x.f.item.locked; }).map(function (x) { return x.id; });
      if (bl.length >= 3) {
        var X = axis === "h" ? "x" : "y", W = axis === "h" ? "w" : "h";
        bl.sort(function (a, b) { return map[a][X] - map[b][X]; });
        var first = map[bl[0]], last = map[bl[bl.length - 1]];
        var span = last[X] + last[W] - first[X], total = bl.reduce(function (s, id) { return s + map[id][W]; }, 0);
        var gap = (span - total) / (bl.length - 1), cur = first[X];
        bl.forEach(function (id) { map[id][X] = Math.max(0, Math.round(cur)); cur += map[id][W] + gap; });
        Ops.write(sec, dev, map, bl);
      }
      var dl = items.filter(function (x) { return x.kind === "deco"; });
      if (dl.length >= 3) {
        var dp = dl.map(function (x) { var f = Ops.find(doc, x.id); return {f: f, q: clone(RL.decoPlace(f.item, dev))}; });
        var K = axis === "h" ? "x" : "y", Z = axis === "h" ? "w" : "h";
        dp.sort(function (a, b) { return a.q[K] - b.q[K]; });
        var a0 = dp[0].q, a1 = dp[dp.length - 1].q, tot = dp.reduce(function (s, o) { return s + o.q[Z]; }, 0);
        var g2 = (a1[K] + a1[Z] - a0[K] - tot) / (dp.length - 1), c = a0[K];
        dp.forEach(function (o) { o.q[K] = Math.round(c * 100) / 100; c += o.q[Z] + g2; o.f.item.place[dev] = o.q; });
      }
    }, axis === "h" ? t("distH") : t("distV"));
  };
  A.zOrder = function (how) {
    var items = A.selItems().filter(function (x) { return x.kind === "deco"; });
    if (!items.length) return;
    A.commit(function (doc) {
      items.forEach(function (it) {
        var f = Ops.find(doc, it.id), list = f.list, d = list.splice(f.index, 1)[0];
        if (how === "front") { d.layer = "front"; list.push(d); }
        else if (how === "back") { d.layer = "back"; list.unshift(d); }
        else if (how === "forward") list.splice(Math.min(list.length, f.index + 1), 0, d);
        else list.splice(Math.max(0, f.index - 1), 0, d);
      });
    }, t(how === "front" ? "toFront" : how === "back" ? "toBack" : how === "forward" ? "forward" : "backward"));
  };

  // ---------------------------------------------------------------- insert (elements, shapes, section templates)
  A.insert = function (spec, at) {
    finishEdit(true);
    var sid = at ? at.sec : targetSec(), newId = null, label = "";
    A.commit(function (doc) {
      var taken = Ops.taken(doc), sec = ensureSec(doc, sid, taken), dev = S.dev;
      if (spec.block) {
        var b = Ops.newBlock(doc, S.reg, spec.block, taken), w = b.place.desktop.w, h = b.place.desktop.h;
        label = b.name;
        var dm = Ops.eff(sec, "desktop");
        sec.blocks.push(b);
        var pos = at && dev === "desktop" ? {x: clamp(at.col, 0, COLS - w), y: Math.max(0, at.row), w: w, h: h}
          : dev === "desktop" ? Ops.freeSpot(dm, w, h) : {x: 0, y: Ops.bottom(dm) + (Object.keys(dm).length ? 2 : 0), w: w, h: h};
        dm[b.id] = pos;
        Ops.write(sec, "desktop", dm, [b.id]);
        if (dev !== "desktop") {
          var m = Ops.eff(sec, dev);
          if (m[b.id] && (at || Ops.hasOwn(sec, dev))) {
            var ww = m[b.id].w, others = clone(m);
            delete others[b.id];
            m[b.id] = at ? {x: clamp(at.col, 0, COLS - ww), y: Math.max(0, at.row), w: ww, h: h} : Ops.freeSpot(others, ww, h);
            Ops.write(sec, dev, m, [b.id]);
          }
        }
        newId = b.id;
      } else {
        var d = Ops.newDeco(spec.deco, taken);
        label = d.name;
        if (at) { d.place.desktop.x = Math.round(at.px * 100) / 100; d.place.desktop.y = Math.round(at.py); }
        if (dev !== "desktop") d.place[dev] = clone(d.place.desktop);
        sec.decos.push(d);
        newId = d.id;
      }
    }, t("insert"));
    if (newId) { setSel([newId]); reveal(newId); flash(newId); B.toast(t("inserted", {n: label})); }
  };
  A.addSection = function (tplId, afterSid) {
    finishEdit(true);
    var newId = null, name = "";
    A.commit(function (doc) {
      var pg = Ops.page(doc, S.page), sec = Ops.newSection(doc, S.reg, tplId, Ops.taken(doc));
      var i = afterSid ? pg.sections.map(function (s) { return s.id; }).indexOf(afterSid) : -1;
      pg.sections.splice(i < 0 ? pg.sections.length : i + 1, 0, sec);
      newId = sec.id; name = sec.name;
    }, t("addSection"));
    if (newId) { S.sel = []; S.sec = newId; selChanged(); reveal(newId); flash(newId); B.toast(t("sectionAdded", {n: name})); }
  };
  A.moveSection = function (sid, dir) {
    A.commit(function (doc) {
      var f = Ops.sec(doc, sid), ss = f.page.sections, j = f.index + dir;
      if (j < 0 || j >= ss.length) return false;
      ss.splice(j, 0, ss.splice(f.index, 1)[0]);
    }, dir < 0 ? t("moveUp") : t("moveDown"));
    S.sec = sid; selChanged(); reveal(sid);
  };
  A.dupSection = function (sid) {
    var nid = null;
    A.commit(function (doc) {
      var f = Ops.sec(doc, sid), c = Ops.reId(f.sec, Ops.taken(doc), {});
      c.name = (f.sec.name || t("section")) + " " + t("copySuffix");
      f.page.sections.splice(f.index + 1, 0, c);
      nid = c.id;
    }, t("dupSection"));
    if (nid) { S.sel = []; S.sec = nid; selChanged(); reveal(nid); }
  };
  A.delSection = function (sid) {
    var f = Ops.sec(S.doc, sid);
    if (!f) return;
    function go() { A.commit(function (doc) { var g = Ops.sec(doc, sid); g.page.sections.splice(g.index, 1); }, t("delSection")); S.sec = null; selChanged(); }
    var n = Ops.countBlocks(f.sec);
    if (!n) { go(); return; }
    B.confirm(t("delSecTitle", {n: f.sec.name || ""}), t("delSecBody", {b: n}), t("del"), go, true);
  };
  A.resetDevice = function (sid) {
    A.commit(function (doc) { (Ops.sec(doc, sid).sec.blocks || []).forEach(function (b) { delete b.place[S.dev]; }); }, t("resetDevice", {d: t(S.dev)}));
  };

  // ---------------------------------------------------------------- menus on the canvas
  function itemMenu(x, y, items, textEl) {
    var one = items.length === 1, decos = items.every(function (i) { return i.kind === "deco"; });
    var locked = items.every(function (i) { return i.f.item.locked; }), hiddenHere = items.every(function (i) { return (i.f.item.hidden || []).indexOf(S.dev) >= 0; });
    B.menuAt(x, y, [
      one && textEl ? {label: t("editText"), icon: "t-text", kbd: "Enter", on: function () { startEdit(textEl, textEl.getAttribute("data-edit"), items[0].id); }} : null,
      {label: t("copy"), icon: "copy", kbd: "Ctrl+C", on: function () { A.copy(); }},
      {label: t("cut"), kbd: "Ctrl+X", on: A.cut},
      {label: t("paste"), kbd: "Ctrl+V", on: A.paste, disabled: !S.clip},
      {label: t("duplicate"), kbd: "Ctrl+D", on: A.duplicate},
      {label: t("del"), icon: "trash", kbd: "Delete", on: A.removeSel},
      "-",
      items.length > 1 ? {head: t("align")} : null,
      items.length > 1 ? {label: t("alignLeft"), icon: "alignLeft", on: function () { A.align("left"); }} : null,
      items.length > 1 ? {label: t("alignCenter"), icon: "alignCenter", on: function () { A.align("center"); }} : null,
      items.length > 1 ? {label: t("alignRight"), icon: "alignRight", on: function () { A.align("right"); }} : null,
      items.length > 1 ? {label: t("alignTop"), icon: "alignTop", on: function () { A.align("top"); }} : null,
      items.length > 1 ? {label: t("alignBottom"), icon: "alignBottom", on: function () { A.align("bottom"); }} : null,
      items.length > 2 ? {label: t("distH"), icon: "distH", on: function () { A.distribute("h"); }} : null,
      items.length > 2 ? {label: t("distV"), icon: "distV", on: function () { A.distribute("v"); }} : null,
      items.length > 1 ? "-" : null,
      items.length > 1 && !A.selGroup() ? {label: t("group"), icon: "group", kbd: "Ctrl+G", on: A.group} : null,
      A.selGroup() || (one && items[0].f.item.group) ? {label: t("ungroup"), kbd: "Ctrl+Shift+G", on: A.ungroup} : null,
      {label: locked ? t("unlock") : t("lock"), icon: locked ? "unlock" : "lock", on: function () { A.setLocked(S.sel.slice(), !locked); }},
      {label: hiddenHere ? t("showHere") : t("hideHere"), icon: hiddenHere ? "eye" : "eyeOff", on: function () { A.setHidden(S.sel.slice(), S.dev, !hiddenHere); }},
      decos ? "-" : null,
      decos ? {label: t("toFront"), on: function () { A.zOrder("front"); }} : null,
      decos ? {label: t("forward"), on: function () { A.zOrder("forward"); }} : null,
      decos ? {label: t("backward"), on: function () { A.zOrder("backward"); }} : null,
      decos ? {label: t("toBack"), on: function () { A.zOrder("back"); }} : null,
      "-",
      {label: t("selectSection"), icon: "section", on: function () { var sid = items[0].f.sec.id; setSel([], sid); }}
    ]);
  }
  function secMenu(x, y, sid) {
    var f = Ops.sec(S.doc, sid);
    B.menuAt(x, y, [
      {head: t("section") + " · " + (f.sec.name || "")},
      {label: t("paste"), kbd: "Ctrl+V", on: A.paste, disabled: !S.clip},
      {label: t("addSection") + "…", icon: "plus", on: function () { sectionMenuAt(x, y, sid); }},
      {label: t("moveUp"), icon: "up", on: function () { A.moveSection(sid, -1); }, disabled: f.index === 0},
      {label: t("moveDown"), icon: "down", on: function () { A.moveSection(sid, 1); }, disabled: f.index === f.page.sections.length - 1},
      {label: t("dupSection"), icon: "copy", on: function () { A.dupSection(sid); }},
      {label: t("delSection"), icon: "trash", on: function () { A.delSection(sid); }}
    ]);
  }
  function sectionMenuAt(x, y, afterSid) {
    var secs = S.reg.sections;
    B.menuAt(x, y, Object.keys(secs).map(function (k) { return {label: B.L(secs[k].name), icon: "section", on: function () { A.addSection(k, afterSid); }}; }));
  }

  // ================================================================ pages
  function gotoPage(id) {
    if (!Ops.page(S.doc, id)) return;
    finishEdit(true);
    if (id === S.page) return;
    S.page = id; S.sel = []; S.sec = null;
    FR.go(id);
    $("#stage").scrollTop = 0;
    renderPanels();
  }
  A.gotoPage = gotoPage;
  function pageMenuAt(x, y, id, anchor) {
    var pg = Ops.page(S.doc, id), doc = S.doc, idx = doc.pages.indexOf(pg);
    var groups = (doc.groups || []).map(function (g) { return {label: "→ " + g.label, icon: "folder", on: function () { setPageGroup(id, g.id); }, disabled: pg.group === g.id}; });
    B.menuAt(x, y, [
      {head: pg.nav || pg.title},
      {label: t("rename"), on: function () { renamePage(id); }},
      {label: t("duplicate"), icon: "copy", on: function () { dupPage(id); }},
      {label: t("setHome"), icon: "home", on: function () { A.commit(function (d) { d.home = id; }, t("setHome")); }, disabled: doc.home === id},
      {label: pg.hidden ? t("showNav") : t("hideNav"), icon: pg.hidden ? "eye" : "eyeOff", on: function () { A.commit(function (d) { var p = Ops.page(d, id); if (p.hidden) delete p.hidden; else p.hidden = true; }, pg.hidden ? t("showNav") : t("hideNav")); }},
      {label: t("moveUp"), icon: "up", on: function () { movePage(id, idx - 1); }, disabled: idx === 0},
      {label: t("moveDown"), icon: "down", on: function () { movePage(id, idx + 1); }, disabled: idx === doc.pages.length - 1},
      "-", {head: t("moveToGroup")},
      {label: t("noGroup"), on: function () { setPageGroup(id, null); }, disabled: !pg.group}
    ].concat(groups).concat([{label: t("newGroup"), icon: "plus", on: function () { newGroup(id); }}, "-",
      {label: t("del"), icon: "trash", on: function () { delPage(id); }, disabled: doc.pages.length < 2}]), anchor);
  }
  function renamePage(id) {
    var pg = Ops.page(S.doc, id);
    B.prompt(t("rename"), t("pageName"), pg.nav || pg.title, function (v) {
      A.commit(function (d) {
        var p = Ops.page(d, id), old = p.title;
        p.title = v; p.nav = v;
        (p.sections || []).forEach(function (s) { (s.blocks || []).forEach(function (b) { if (b.type === "header" && b.props.title === old) b.props.title = v; }); });
      }, t("rename"));
    });
  }
  function dupPage(id) {
    var nid = null;
    A.commit(function (d) {
      var p = Ops.page(d, id), c = Ops.reId(p, Ops.taken(d), {});
      c.title = (p.title || p.nav) + " " + t("copySuffix"); c.nav = (p.nav || p.title) + " " + t("copySuffix");
      d.pages.splice(d.pages.indexOf(p) + 1, 0, c);
      nid = c.id;
    }, t("duplicate"));
    if (nid) gotoPage(nid);
  }
  function delPage(id) {
    if (S.doc.pages.length < 2) { B.toast(t("lastPage"), true); return; }
    var pg = Ops.page(S.doc, id);
    B.confirm(t("delPageTitle", {n: pg.nav || pg.title}), t("delPageBody", {b: Ops.countBlocks(pg)}), t("del"), function () {
      var i = S.doc.pages.indexOf(pg);
      A.commit(function (d) {
        var p = Ops.page(d, id);
        d.pages.splice(d.pages.indexOf(p), 1);
        Ops.removeLinksTo(d, id);
        if (d.home === id) d.home = d.pages[0].id;
      }, t("del"));
      if (S.page === id || !Ops.page(S.doc, S.page)) gotoPage(S.doc.pages[Math.max(0, i - 1)].id);
    }, true);
  }
  function movePage(id, to) {
    A.commit(function (d) {
      var p = Ops.page(d, id), i = d.pages.indexOf(p);
      to = clamp(to, 0, d.pages.length - 1);
      if (to === i) return false;
      d.pages.splice(i, 1); d.pages.splice(to, 0, p);
    }, t("moveUp"));
  }
  function setPageGroup(id, gid) { A.commit(function (d) { var p = Ops.page(d, id); if (gid) p.group = gid; else delete p.group; }, t("moveToGroup")); }
  function newGroup(pageId) {
    B.prompt(t("newGroup").replace("…", ""), t("groupName"), "", function (v) {
      A.commit(function (d) {
        var gid = RD.uid("g", Ops.taken(d));
        d.groups = d.groups || [];
        d.groups.push({id: gid, label: v});
        if (pageId) Ops.page(d, pageId).group = gid;
      }, t("newGroup"));
    });
  }
  function groupMenu(anchor, gid) {
    var g = S.doc.groups.filter(function (x) { return x.id === gid; })[0];
    B.menu(anchor, [
      {label: t("renameGroup"), on: function () { B.prompt(t("renameGroup"), t("groupName"), g.label, function (v) { A.commit(function (d) { d.groups.filter(function (x) { return x.id === gid; })[0].label = v; }, t("renameGroup")); }); }},
      {label: t("deleteGroup"), icon: "trash", on: function () {
        A.commit(function (d) { d.groups = d.groups.filter(function (x) { return x.id !== gid; }); d.pages.forEach(function (p) { if (p.group === gid) delete p.group; }); }, t("deleteGroup"));
      }}]);
  }
  function newPageDialog() {
    var chosen = "form", name = el("input", {"class": "input", type: "text", maxlength: "60", "aria-label": t("pageName")});
    var tpls = S.reg.pages;
    name.value = B.L(tpls[chosen].name);
    var touched = false;
    name.addEventListener("input", function () { touched = true; });
    var body = el("div", null, el("label", {"class": "field"}, el("span", {text: t("pageName")}), name));
    [["basic", "tplBasic"], ["admin", "tplAdmin"], ["hr", "tplHr"], ["agent", "tplAgent"], ["web", "tplWeb"]].forEach(function (k) {
      var ids = Object.keys(tpls).filter(function (id) { return (tpls[id].kind || "basic") === k[0]; });
      if (!ids.length) return;
      body.appendChild(el("div", {"class": "tplgroup"}, el("h3", {text: t(k[1])}), el("div", {"class": "tpl-grid"}, ids.map(function (id) {
        var tp = tpls[id];
        return el("button", {"class": "tpl", type: "button", "data-tpl": id, "aria-pressed": String(id === chosen), onclick: function (e) {
          chosen = id;
          B.$$(".tpl", body).forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-tpl") === id)); });
          if (!touched) name.value = B.L(tp.name);
          if (e.detail === 2) create() && dlg.close();
        }}, el("b", null, B.siteIcon(tp.icon || "page"), el("span", {text: B.L(tp.name)})),
          el("small", {text: tp.sections.map(function (s) { return B.L(S.reg.sections[s].name); }).join(" · ")}));
      }))));
    });
    function create() {
      var v = name.value.trim() || B.L(tpls[chosen].name), nid = null;
      A.commit(function (d) {
        var at = d.pages.indexOf(Ops.page(d, S.page)) + 1;
        nid = Ops.newPage(d, S.reg, chosen, v, at).id;
      }, t("newPage"));
      if (nid) gotoPage(nid);
      return true;
    }
    var dlg = B.dialog(t("newPageTitle"), body, [{label: t("cancel")}, {label: t("create"), cls: "primary", act: "create-page", on: create}], {wide: true, enter: create});
  }
  A.newPageDialog = newPageDialog;

  // ================================================================ left panels
  var PDRAG = null;
  function pagesPanel(box) {
    var doc = S.doc;
    box.appendChild(el("div", {"class": "lhead"}, el("h2", {text: t("pages")}),
      B.btn(t("newPage"), {icon: "plus", text: t("newPage"), id: "add-page", on: newPageDialog})));
    var list = el("ul", {"class": "pg-list", "aria-label": t("pages")});
    var groups = {}, seen = {};
    (doc.groups || []).forEach(function (g) { groups[g.id] = g; });
    doc.pages.forEach(function (p) {
      if (p.group && groups[p.group]) {
        if (seen[p.group]) return;
        seen[p.group] = 1;
        var g = groups[p.group];
        list.appendChild(el("li", {"class": "pg-group"}, icon("folder"),
          el("button", {"class": "gname", type: "button", text: g.label, "data-focus": "g." + g.id, onclick: function (e) { groupMenu(e.currentTarget, g.id); }})));
        doc.pages.filter(function (x) { return x.group === g.id; }).forEach(function (x) { list.appendChild(pageRow(x, true)); });
      } else list.appendChild(pageRow(p, false));
    });
    box.appendChild(list);
    var empty = (doc.groups || []).filter(function (g) { return !seen[g.id]; });
    empty.forEach(function (g) {
      box.appendChild(el("div", {"class": "pg-group"}, icon("folder"), el("button", {"class": "gname", type: "button", text: g.label + " (0)", onclick: function (e) { groupMenu(e.currentTarget, g.id); }})));
    });
    box.appendChild(el("div", {"class": "lfoot"}, B.btn(t("newGroup"), {icon: "folder", text: t("newGroup"), on: function () { newGroup(null); }})));
  }
  function pageRow(p, inGroup) {
    var cur = p.id === S.page;
    var name = el("button", {"class": "name", type: "button", "data-focus": "p." + p.id, "aria-current": cur ? "page" : null, title: p.title || p.nav,
      onclick: function () { gotoPage(p.id); }, ondblclick: function () { renamePage(p.id); }},
      B.siteIcon(p.icon || "page"), el("span", {text: p.nav || p.title || p.id}));
    name.addEventListener("keydown", function (e) {
      if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); movePage(p.id, S.doc.pages.indexOf(Ops.page(S.doc, p.id)) + (e.key === "ArrowUp" ? -1 : 1)); }
      if (e.key === "F2") { e.preventDefault(); renamePage(p.id); }
    });
    var out = S.role && (p.roles || []).length && p.roles.indexOf(S.role) < 0;
    var row = el("li", {"class": "pg-row" + (cur ? " cur" : "") + (inGroup ? " in-group" : "") + (out ? " role-out" : ""), draggable: "true", "data-page-row": p.id},
      name, S.doc.home === p.id ? el("span", {"class": "badge home", text: t("home")}) : null, p.hidden ? el("span", {"class": "badge", text: t("hiddenNav")}) : null,
      (p.roles || []).length ? el("span", {"class": "badge role", title: t("whoSees"), text: p.roles.map(function (id) { var r = (S.doc.roles || []).filter(function (x) { return x.id === id; })[0]; return r ? r.name : id; }).join(" / ")}) : null,
      B.btn(t("pageMenu"), {icon: "more", cls: "ghost", on: function (e) { var r = e.currentTarget.getBoundingClientRect(); pageMenuAt(r.left, r.bottom + 4, p.id, e.currentTarget); }}));
    row.addEventListener("contextmenu", function (e) { e.preventDefault(); pageMenuAt(e.clientX, e.clientY, p.id); });
    row.addEventListener("dragstart", function (e) { PDRAG = p.id; e.dataTransfer.effectAllowed = "move"; try { e.dataTransfer.setData("text/plain", p.id); } catch (x) { /* ignore */ } });
    row.addEventListener("dragover", function (e) {
      if (!PDRAG || PDRAG === p.id) return;
      e.preventDefault();
      var r = row.getBoundingClientRect(), after = e.clientY > r.top + r.height / 2;
      row.classList.toggle("drop-before", !after); row.classList.toggle("drop-after", after);
    });
    row.addEventListener("dragleave", function () { row.classList.remove("drop-before", "drop-after"); });
    row.addEventListener("drop", function (e) {
      e.preventDefault();
      var after = row.classList.contains("drop-after");
      row.classList.remove("drop-before", "drop-after");
      var from = PDRAG; PDRAG = null;
      if (!from || from === p.id) return;
      A.commit(function (d) {
        var src = Ops.page(d, from), i = d.pages.indexOf(src);
        d.pages.splice(i, 1);
        var j = d.pages.indexOf(Ops.page(d, p.id)) + (after ? 1 : 0);
        d.pages.splice(j, 0, src);
        if (p.group) src.group = p.group; else delete src.group;
      }, t("moveDown"));
    });
    row.addEventListener("dragend", function () { PDRAG = null; });
    return row;
  }
  function insertPanel(box) {
    box.appendChild(el("p", {"class": "hint", text: t("insertHint")}));
    var reg = S.reg;
    Object.keys(reg.categories).forEach(function (cat) {
      var types = Object.keys(reg.blocks).filter(function (k) { return reg.blocks[k].cat === cat; });
      if (!types.length) return;
      box.appendChild(el("div", {"class": "cat", text: B.L(reg.categories[cat])}));
      box.appendChild(el("div", {"class": "tiles"}, types.map(function (k) { return tile({block: k}, "t-" + k, B.L(reg.blocks[k].label), "data-insert", k); })));
    });
    box.appendChild(el("div", {"class": "cat", text: t("shapes")}));
    box.appendChild(el("div", {"class": "tiles"}, ["rect", "ellipse", "line", "arrow"].map(function (k) { return tile({deco: k}, "d-" + k, t(k), "data-insert-deco", k); })));
    box.appendChild(el("div", {"class": "cat", text: t("sectionTpls")}));
    // grouped like the page templates (basic, admin system, attendance & leave, public pages)
    [["basic", "tplBasic"], ["admin", "tplAdmin"], ["hr", "tplHr"], ["agent", "tplAgent"], ["web", "tplWeb"]].forEach(function (g) {
      var ks = Object.keys(reg.sections).filter(function (k) { return (reg.sections[k].kind || "basic") === g[0]; });
      if (!ks.length) return;
      box.appendChild(el("div", {"class": "subcat", text: t(g[1])}));
      box.appendChild(el("div", {"class": "sectpls"}, ks.map(function (k) {
        var s = reg.sections[k];
        return el("button", {"class": "sectpl", type: "button", "data-insert-sec": k, onclick: function () { A.addSection(k, targetSec()); }},
          B.siteIcon(s.icon || "page"), el("span", {text: B.L(s.name)}), el("small", {text: String((s.blocks || []).length)}));
      })));
    });
  }
  function tile(spec, ic, label, attr, val) {
    var a = {"class": "tile", type: "button", title: label};
    a[attr] = val;
    var b = el("button", a, icon(ic), el("span", {text: label}));
    b.addEventListener("click", function (e) { if (e.detail === 0) A.insert(spec, null); }); // keyboard
    b.addEventListener("pointerdown", function (e) { if (e.button === 0) insertDrag(e, spec); });
    return b;
  }
  function insertDrag(e, spec) {
    e.preventDefault();
    var src = e.currentTarget, start = {x: e.clientX, y: e.clientY}, moved = false, at = null;
    try { src.setPointerCapture(e.pointerId); } catch (x) { /* ignore */ }
    var size = spec.block ? S.reg.blocks[spec.block].size : null;
    function mv(ev) {
      if (!moved && Math.abs(ev.clientX - start.x) + Math.abs(ev.clientY - start.y) < 5) return;
      moved = true;
      at = null;
      clearOvl();
      var fr = $("#frame").getBoundingClientRect();
      if (ev.clientX < fr.left || ev.clientX > fr.right || ev.clientY < fr.top || ev.clientY > fr.bottom) return;
      var p = {x: (ev.clientX - fr.left) / S.z, y: (ev.clientY - fr.top) / S.z}, sid = secAt(p);
      if (!sid) return;
      var G = geom(sid);
      if (spec.block) {
        var w = S.dev === "desktop" ? size[0] : RL.mapW(size[0], S.dev);
        var col = clamp(G.colAt(p.x - G.left - (w * G.pitch) / 2), 0, COLS - w), row = Math.max(0, G.rowAt(p.y - G.top - 12));
        at = {sec: sid, col: col, row: row};
        cols(G);
        put("o-ghost ins", G.cell({x: col, y: row, w: w, h: size[1]}));
      } else {
        at = {sec: sid, px: (p.x - G.sec.x) / G.sec.w * 100, py: p.y - G.sec.y};
        put("o-ghost ins", {x: p.x, y: p.y, w: G.sec.w * 0.3, h: spec.deco === "line" || spec.deco === "arrow" ? 24 : 120});
      }
    }
    function up() {
      src.removeEventListener("pointermove", mv); src.removeEventListener("pointerup", up); src.removeEventListener("pointercancel", cancel);
      clearOvl();
      if (!moved) { A.insert(spec, null); return; }
      if (at) A.insert(spec, at); else drawOverlay();
    }
    function cancel() { src.removeEventListener("pointermove", mv); src.removeEventListener("pointerup", up); src.removeEventListener("pointercancel", cancel); drawOverlay(); }
    src.addEventListener("pointermove", mv); src.addEventListener("pointerup", up); src.addEventListener("pointercancel", cancel);
  }
  function layersPanel(box) {
    var pg = Ops.page(S.doc, S.page), dev = S.dev;
    box.appendChild(el("div", {"class": "lhead"}, el("h2", {text: (pg.nav || pg.title) + " · " + t(dev)})));
    (pg.sections || []).forEach(function (s) {
      var wrap = el("div", {"class": "lsec"});
      wrap.appendChild(el("div", {"class": "lrow sec" + (S.sec === s.id && !S.sel.length ? " sel" : "")},
        el("button", {"class": "name", type: "button", "data-focus": "s." + s.id, onclick: function () { setSel([], s.id); reveal(s.id); }}, icon("section"),
          el("span", {text: s.name || t("section")}), el("span", {"class": "muted", text: String((s.blocks || []).length + (s.decos || []).length)}))));
      var order = RL.readingOrder(RL.placements(s, dev)).map(function (it) { return it.id; });
      (s.blocks || []).forEach(function (b) { if (order.indexOf(b.id) < 0) order.push(b.id); });
      var items = order.map(function (id) { return (s.blocks || []).filter(function (b) { return b.id === id; })[0]; })
        .concat((s.decos || []).slice().reverse());
      items.forEach(function (it) {
        var isDeco = !!it.kind, hid = (it.hidden || []).indexOf(dev) >= 0;
        wrap.appendChild(el("div", {"class": "lrow child" + (S.sel.indexOf(it.id) >= 0 ? " sel" : "") + (hid ? " dim" : "")},
          el("button", {"class": "name", type: "button", "data-focus": "i." + it.id, "data-layer-item": it.id, onclick: function (e) {
            if (e.shiftKey || e.ctrlKey || e.metaKey) setSel(S.sel.indexOf(it.id) >= 0 ? S.sel.filter(function (x) { return x !== it.id; }) : S.sel.concat([it.id]));
            else setSel([it.id]);
            reveal(it.id);
          }}, icon(isDeco ? "d-" + it.kind : "t-" + it.type), el("span", {text: it.name || (isDeco ? t(it.kind) : B.L(S.reg.blocks[it.type].label))}),
            it.group ? el("span", {"class": "muted", text: "⧉"}) : null),
          B.btn(hid ? t("showHere") : t("hideHere"), {icon: hid ? "eyeOff" : "eye", cls: "ghost", on: function () { A.setHidden([it.id], dev, !hid); }}),
          B.btn(it.locked ? t("unlock") : t("lock"), {icon: it.locked ? "lock" : "unlock", cls: "ghost", on: function () { A.setLocked([it.id], !it.locked); }})));
      });
      box.appendChild(wrap);
    });
    box.appendChild(el("div", {"class": "lfoot"}, B.btn(t("addSection"), {icon: "plus", text: t("addSection"), on: function (e) {
      var r = e.currentTarget.getBoundingClientRect(); sectionMenuAt(r.left, r.bottom + 4, targetSec());
    }})));
  }

  boot();
})();
