/* ADE Design Gallery (Phase 08). Live previews, viewer, comparison, filters; feedback draft (Phase 06).
   This page never saves anything: choices and feedback are copied to the agent, which confirms before writing. */
(function () {
  "use strict";
  var D = JSON.parse(document.getElementById("ade-gallery-data").textContent);
  var $ = function (s, r) { return (r || document).querySelector(s); }, $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // ---------- preview state shared by every frame ----------
  var cfg = window.ADE_SITE || {};
  var S = {page: "dashboard", device: "desktop", scenario: cfg.scenario || "procurement", lang: cfg.lang || "en"};
  var m = /[?&]page=([a-z]+)/.exec(location.search); if (m) S.page = m[1];
  if ($("#g-scenario")) { $("#g-scenario").value = S.scenario; $("#g-lang").value = S.lang; $("#g-page").value = S.page; }
  function url(card, page) {
    var kind = card.getAttribute("data-kind") === "library" ? "library" : "candidate";
    return D.site + "/index.html?" + kind + "=" + encodeURIComponent(card.getAttribute("data-key")) +
      "&scenario=" + S.scenario + "&lang=" + S.lang + "#/" + (page || S.page);
  }
  function fit(frame, maxH) {
    var ifr = frame.querySelector("iframe"), d = D.devices[S.device], stage = frame.parentNode;
    var cw = stage.clientWidth - (S.device === "desktop" ? 0 : 24);
    var s = Math.min(cw / d[0], (maxH || cw * d[1] / d[0]) / d[1]);
    if (!(s > 0)) return;
    ifr.width = d[0]; ifr.height = d[1];
    ifr.style.width = d[0] + "px"; ifr.style.height = d[1] + "px"; ifr.style.transform = "scale(" + s + ")";
    frame.style.width = Math.floor(d[0] * s) + "px"; frame.style.height = Math.floor(d[1] * s) + "px";
    stage.style.padding = S.device === "desktop" ? "0" : "12px 0";
  }
  function thumbMax(frame) { var w = frame.parentNode.clientWidth; return S.device === "desktop" ? w * 900 / 1440 : Math.min(460, w); }
  function load(card) {
    var ifr = card.querySelector(".frame iframe");
    if (!ifr) return;
    var want = url(card);
    if (ifr.getAttribute("src") !== want && (ifr.getAttribute("src") || !ifr.hasAttribute("data-src") || !card.closest("[hidden]"))) ifr.setAttribute("src", want);
    fit(ifr.parentNode, thumbMax(ifr.parentNode));
  }
  // re-fit whenever a stage really changes size (fonts, scrollbar, grid reflow) — a stale scale would crop the preview
  var RO = window.ResizeObserver && new ResizeObserver(function (es) {
    es.forEach(function (e) { var f = e.target.querySelector(".frame"); if (!f || e.target.closest("[hidden]")) return;
      fit(f, e.target.closest(".cmp-col") ? 560 : thumbMax(f)); });
  });
  function watch() { if (RO) $$(".stage").forEach(function (s) { if (!s.hasAttribute("data-ro")) { s.setAttribute("data-ro", "1"); RO.observe(s); } }); }
  function all() { watch(); $$(".card").forEach(load); $$(".cmp-col").forEach(function (c) { var f = c.querySelector(".frame"); f.querySelector("iframe").setAttribute("src", url(cardOf(c.getAttribute("data-for")))); fit(f, 560); }); if (V.open) showV(); }
  function cardOf(id) { return document.getElementById(id); }

  // ---------- toolbar ----------
  function on(id, ev, fn) { var el = document.getElementById(id); if (el) el.addEventListener(ev, fn); }
  on("g-page", "change", function (e) { S.page = e.target.value; all(); });
  on("g-scenario", "change", function (e) { S.scenario = e.target.value; all(); });
  on("g-lang", "change", function (e) { S.lang = e.target.value; all(); });
  function setDevice(dev) {
    S.device = dev;
    $$(".dev, .vdev").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-device") === dev)); });
    all();
  }
  $$(".dev").forEach(function (b) { b.addEventListener("click", function () { setDevice(b.getAttribute("data-device")); }); });

  // ---------- filters ----------
  function filter() {
    var th = $("#f-theme").value, ly = $("#f-layout").value, nv = $("#f-nav").value, shown = 0, total = 0;
    $$(".card").forEach(function (c) {
      var okc = (!th || c.getAttribute("data-theme") === th) && (!ly || c.getAttribute("data-layout") === ly) && (!nv || c.getAttribute("data-nav") === nv);
      c.hidden = !okc;
      if (!c.closest("#more-cards[hidden]")) { total++; if (okc) shown++; }
    });
    $("#f-count").textContent = (th || ly || nv) ? shown + " of " + total + " designs match" : total + " designs";
  }
  ["f-theme", "f-layout", "f-nav"].forEach(function (id) { on(id, "change", filter); });
  on("more-show", "click", function (e) {
    var box = $("#more-cards"), open = box.hidden;
    box.hidden = !open; e.currentTarget.setAttribute("aria-expanded", String(open));
    e.currentTarget.textContent = open ? "Hide more directions" : "Show more directions";
    if (open) $$(".card", box).forEach(load);
    filter();
  });

  // ---------- pick (choice is copied to the agent; nothing is saved here) ----------
  var pick = null;
  function setPick(card) {
    pick = card;
    $$(".card").forEach(function (c) { c.classList.toggle("picked", c === card); var b = c.querySelector(".pick"); if (b) b.setAttribute("aria-pressed", String(c === card)); });
    $("#pick-name").textContent = card ? card.getAttribute("data-name") : "none yet";
    $("#pick-box").hidden = !card;
    if (card) $("#pick-text").textContent = (card.getAttribute("data-kind") === "library" ?
      "You want to try “" + card.getAttribute("data-name") + "”. Ask your agent to add it as a candidate: " :
      "You picked “" + card.getAttribute("data-name") + "”. Ask your agent to select it (you confirm before it is approved): ") + card.getAttribute("data-cmd");
  }
  $$(".card .pick").forEach(function (b) { b.addEventListener("click", function () { var c = b.closest(".card"); setPick(pick === c ? null : c); }); });
  on("pick-clear", "click", function () { setPick(null); });
  on("pick-copy", "click", function () { copy($("#pick-text").textContent, $("#pick-text")); });
  function copy(text, statusEl) {
    var done = function () { statusEl.setAttribute("data-copied", "1"); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () {});
  }

  // ---------- comparison ----------
  function compare() {
    var sel = $$(".card .cmp").filter(function (x) { return x.checked; }).map(function (x) { return x.closest(".card"); });
    var box = $("#cmp-cols");
    while (box.firstChild) box.removeChild(box.firstChild);
    sel.forEach(function (c) {
      var col = document.createElement("div"); col.className = "cmp-col"; col.setAttribute("data-for", c.id);
      var hd = document.createElement("h3"); hd.textContent = c.getAttribute("data-name");
      var st = document.createElement("div"); st.className = "stage";
      var fr = document.createElement("div"); fr.className = "frame";
      var ifr = document.createElement("iframe"); ifr.title = "Comparison: " + c.getAttribute("data-name"); ifr.setAttribute("src", url(c));
      fr.appendChild(ifr); st.appendChild(fr); col.appendChild(hd); col.appendChild(st); box.appendChild(col);
    });
    $("#compare").hidden = sel.length < 2;
    $$(".cmp-col .frame").forEach(function (f) { fit(f, 560); });
    $$(".card .cmp").forEach(function (x) { x.disabled = !x.checked && sel.length >= 3; });
    return sel.length;
  }
  $$(".card .cmp").forEach(function (x) { x.addEventListener("change", function () { if (compare() >= 2) $("#compare").scrollIntoView({block: "start"}); }); });
  on("cmp-close", "click", function () { $$(".card .cmp").forEach(function (x) { x.checked = false; }); compare(); });

  // ---------- full-screen viewer ----------
  var V = {open: false, card: null}, dlg = $("#viewer");
  function visibleCards() { return $$(".card").filter(function (c) { return !c.hidden && !c.closest("[hidden]"); }); }
  function showV() {
    var c = V.card, stage = $("#v-stage");
    $("#v-name").textContent = c.getAttribute("data-name");
    $("#v-page").value = S.page;
    $$(".vdev").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-device") === S.device)); });
    $("#v-pick").textContent = c.getAttribute("data-kind") === "library" ? "Add to candidates" : "Choose this design";
    var fr = stage.querySelector(".frame");
    if (!fr) { fr = document.createElement("div"); fr.className = "frame"; fr.appendChild(document.createElement("iframe")); stage.appendChild(fr); }
    var ifr = fr.querySelector("iframe"); ifr.title = "Live preview: " + c.getAttribute("data-name");
    if (ifr.getAttribute("src") !== url(c)) ifr.setAttribute("src", url(c));
    fit(fr, stage.clientHeight - 24);
  }
  function openV(card) { V.card = card; V.open = true; if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", ""); showV(); }
  function step(n) { var cs = visibleCards(), i = cs.indexOf(V.card); V.card = cs[(i + n + cs.length) % cs.length]; showV(); }
  $$(".card .open, .card .open-btn").forEach(function (b) { b.addEventListener("click", function () { openV(b.closest(".card")); }); });
  on("v-close", "click", function () { dlg.close(); });
  if (dlg) dlg.addEventListener("close", function () { V.open = false; var b = V.card && V.card.querySelector(".open-btn"); if (b) b.focus(); });
  on("v-prev", "click", function () { step(-1); });
  on("v-next", "click", function () { step(1); });
  on("v-page", "change", function (e) { S.page = e.target.value; $("#g-page").value = S.page; all(); });
  $$(".vdev").forEach(function (b) { b.addEventListener("click", function () { setDevice(b.getAttribute("data-device")); }); });
  on("v-pick", "click", function () { setPick(V.card); dlg.close(); });
  var rz; window.addEventListener("resize", function () { clearTimeout(rz); rz = setTimeout(all, 120); });

  // ---------- feedback draft (Phase 06; unchanged behaviour) ----------
  var draft = {schema: "ade.feedback-draft/1", createdAt: new Date().toISOString().slice(0, 19), page: "gallery", events: []};
  var out = document.getElementById("fb-draft"), status = document.getElementById("fb-status");
  function scope() {
    var r = document.querySelector('input[name="fb-scope"]:checked');
    var v = r ? r.value : "project";
    return v === "context" && !D.context.context ? "project" : v;
  }
  function subject() {
    var s = {user: D.context.user, org: D.context.org, project: D.context.project};
    if (D.context.context) s.context = D.context.context;
    return s;
  }
  function show() {
    out.value = JSON.stringify(draft, null, 1);
    status.textContent = draft.events.length + " item(s) in the draft" + (draft.settings ? " + a settings change" : "") + ".";
  }
  function add(ev) {
    draft.events.push(Object.assign({subject: subject(), source: "user", explicit: true, persistence: "long-term"}, ev));
    show();
  }
  $$(".fb").forEach(function (box) {
    var tid = box.getAttribute("data-template");
    function reasons() { return $$(".fb-r", box).filter(function (c) { return c.checked; }).map(function (c) { return c.value; }); }
    function send(type, btn) {
      var ev = {type: type, appliesTo: scope(), target: {templateId: tid, compared: D.candidates.slice()}};
      var r = reasons(), note = box.querySelector(".fb-note").value.trim();
      if (r.length) ev.reasonParams = r;
      if (note) ev.reason = note.slice(0, 300);
      add(ev);
      btn.setAttribute("aria-pressed", "true");
    }
    box.querySelector(".fb-fav").addEventListener("click", function (e) { send("template-favorited", e.currentTarget); });
    box.querySelector(".fb-no").addEventListener("click", function (e) { send("template-rejected", e.currentTarget); });
  });
  $$(".fb-revoke").forEach(function (b) {
    b.addEventListener("click", function () {
      var sc = JSON.parse(b.getAttribute("data-scope")), events = b.getAttribute("data-events").split(",").filter(Boolean);
      var ev = {type: "preference-revoked", appliesTo: sc.level === "org" ? "user" : sc.level};
      if (b.getAttribute("data-kind") === "explicit" && events.length === 1) ev.refs = {revokes: events[0]};
      else ev.refs = {item: {param: b.getAttribute("data-param"), scope: sc}};
      add(ev);
      b.disabled = true; b.textContent = "Revoked (in draft)";
    });
  });
  var lt = document.getElementById("fb-learning");
  if (lt) lt.addEventListener("click", function () {
    var next = lt.getAttribute("data-state") === "on" ? "off" : "on";
    draft.settings = {learning: next}; lt.setAttribute("data-state", next);
    lt.textContent = "Learning will be " + next + " (in draft)"; show();
  });
  document.getElementById("fb-clear").addEventListener("click", function () { draft.events = []; delete draft.settings; show(); });
  document.getElementById("fb-copy").addEventListener("click", function () {
    var text = "Please save this design feedback from the ADE Gallery (show me what will be saved first):\n" + out.value;
    var done = function () { status.textContent = "Copied. Paste it into your conversation with the agent."; };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { out.select(); status.textContent = "Select-all is active: press Ctrl+C."; });
    } else { out.select(); status.textContent = "Select-all is active: press Ctrl+C."; }
  });
  document.getElementById("fb-download").addEventListener("click", function () {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([out.value], {type: "application/json"}));
    a.download = "gallery-feedback.json"; document.body.appendChild(a); a.click(); a.remove();
  });
  show();
  if (/[?&]why=open/.test(location.search)) $$("details.why").forEach(function (d) { d.open = true; });
  filter(); all();
  if (/[?&]compare=1/.test(location.search)) { $$(".card .cmp").slice(0, 3).forEach(function (x) { x.checked = true; }); compare(); }
  var vq = /[?&]view=([a-z0-9-]+)/.exec(location.search);
  if (vq && document.getElementById("candidate-" + vq[1])) openV(document.getElementById("candidate-" + vq[1]));
  var dq = /[?&]device=(desktop|tablet|phone)/.exec(location.search); if (dq) setDevice(dq[1]);

  // ---------- self-test (tests): feedback draft (Phase 06) + previews, filters, comparison, viewer (Phase 08) ----------
  if (/[?&]selftest=1/.test(location.search)) {
    var R = [], ok = function (n, c, i) { R.push({check: n, pass: !!c, info: i || ""}); };
    ok("no-events-before-click", draft.events.length === 0);
    var cards = $$("#cands .card");
    ok("one-live-preview-per-candidate", cards.length === D.candidates.length && cards.every(function (c) {
      var s = c.querySelector("iframe").getAttribute("src") || ""; return s.indexOf("candidate=" + c.getAttribute("data-key")) > 0; }));
    ok("no-broken-images", $$("img").every(function (i) { return i.complete && i.naturalWidth > 0; }), $$("img").length + " images");
    ok("thumbnails-fit-their-card", cards.every(function (c) {           // whole 1440 px page visible, nothing cropped
      var f = c.querySelector(".frame"), st = f.parentNode, i = f.querySelector("iframe");
      var sc = +(/scale\(([\d.]+)\)/.exec(i.style.transform) || [0, 0])[1];
      return f.getBoundingClientRect().width <= st.clientWidth + 1 && Math.abs(i.width * sc - f.getBoundingClientRect().width) <= 2; }),
      cards.map(function (c) { return c.querySelector(".frame").getBoundingClientRect().width.toFixed(0) + "/" + c.querySelector(".frame").parentNode.clientWidth; }).join(" "));
    ok("thumbnails-not-focusable", $$("#cands .frame").every(function (f) { return f.inert || f.hasAttribute("inert"); }));
    $("#g-scenario").value = "lab"; $("#g-scenario").dispatchEvent(new Event("change"));
    $("#g-lang").value = "zh"; $("#g-lang").dispatchEvent(new Event("change"));
    $("#g-page").value = "orders"; $("#g-page").dispatchEvent(new Event("change"));
    ok("toolbar-drives-all-previews", cards.every(function (c) { var s = c.querySelector("iframe").getAttribute("src"); return /scenario=lab/.test(s) && /lang=zh/.test(s) && /#\/orders$/.test(s); }));
    setDevice("phone");
    var f0 = cards[0].querySelector(".frame"), i0 = f0.querySelector("iframe");
    ok("device-switch", +i0.width === 390 && +i0.height === 844 && parseFloat(f0.style.height) > parseFloat(f0.style.width), i0.width + "x" + i0.height);
    setDevice("desktop");
    var themes = cards.map(function (c) { return c.getAttribute("data-theme"); });
    $("#f-theme").value = themes[0]; $("#f-theme").dispatchEvent(new Event("change"));
    ok("filter-hides-non-matching", cards.every(function (c) { return c.hidden === (c.getAttribute("data-theme") !== themes[0]); }), $("#f-count").textContent);
    $("#f-theme").value = ""; $("#f-theme").dispatchEvent(new Event("change"));
    var boxes = cards.slice(0, 2).map(function (c) { return c.querySelector(".cmp"); });
    boxes.forEach(function (x) { x.checked = true; });
    ok("compare-two", compare() === 2 && !$("#compare").hidden && $$(".cmp-col iframe").length === 2);
    boxes.forEach(function (x) { x.checked = false; }); compare();
    ok("compare-closed", $("#compare").hidden);
    openV(cards[1]);
    ok("viewer-opens", dlg.open && /candidate=/.test($("#v-stage iframe").getAttribute("src")) && $("#v-name").textContent === cards[1].getAttribute("data-name"));
    step(1); ok("viewer-next", V.card === cards[2 % cards.length]);
    dlg.close();
    cards[0].querySelector(".pick").click();
    ok("pick-is-local-only", !$("#pick-box").hidden && $("#pick-text").textContent.indexOf(cards[0].getAttribute("data-cmd")) > 0 && draft.events.length === 0);
    setPick(null);
    var more = $("#more-show");
    if (more) { more.click(); var lc = $$("#more-cards .card"); ok("more-directions-load", lc.length > 0 && lc.every(function (c) { return /library=/.test(c.querySelector("iframe").getAttribute("src") || ""); }), lc.length + " library designs"); more.click(); }
    // Phase 06 feedback checks
    var fbs = document.querySelectorAll(".fb");
    var b0 = fbs[0];
    b0.querySelector('.fb-r[value="layout"]').checked = true;
    b0.querySelector('.fb-r[value="nav"]').checked = true;
    b0.querySelector(".fb-note").value = "clear structure";
    var ctxRadio = document.querySelector('input[name="fb-scope"][value="' + (D.context.context ? "context" : "user") + '"]');
    ctxRadio.checked = true;
    b0.querySelector(".fb-fav").click();
    var e0 = draft.events[0];
    ok("favourite-recorded", e0 && e0.type === "template-favorited" && e0.target.templateId === b0.getAttribute("data-template"));
    ok("reasons-and-note", e0 && e0.reasonParams.join() === "layout,nav" && e0.reason === "clear structure");
    ok("scope-from-radio", e0 && e0.appliesTo === (D.context.context ? "context" : "user"));
    ok("compared-set", e0 && e0.target.compared.length === D.candidates.length);
    document.querySelector('input[name="fb-scope"][value="project"]').checked = true;
    fbs[1].querySelector(".fb-no").click();
    var e1 = draft.events[1];
    ok("dislike-without-reason", e1 && e1.type === "template-rejected" && !e1.reasonParams && e1.appliesTo === "project");
    var rv = document.querySelector(".fb-revoke");
    if (rv) { rv.click(); ok("revoke-added", draft.events[2] && draft.events[2].type === "preference-revoked" && !!draft.events[2].refs); }
    ok("draft-json", JSON.parse(out.value).events.length === draft.events.length);
    var pass = R.every(function (x) { return x.pass; });
    var pre = document.createElement("pre"); pre.id = "ade-selftest"; pre.setAttribute("data-result", pass ? "PASS" : "FAIL");
    pre.textContent = JSON.stringify({results: R, draft: draft}); document.body.appendChild(pre);
    document.title = "SELFTEST:" + (pass ? "PASS" : "FAIL");
  }
})();
