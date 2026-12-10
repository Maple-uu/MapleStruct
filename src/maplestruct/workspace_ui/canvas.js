/* MapleStruct canvas page (Phase 08.2). Inside the builder (?embed=builder) it only loads the renderer and waits: the builder
   (same origin) mounts the site document and drives editing. Opened on its own it is the preview ("放映"): it renders the
   site the workspace is working on — the saved draft, else the pending change, else the approved version — with working
   navigation, tables, forms and calendars. ?source=migrate shows the demo pages converted (scenario / lang from the URL). */
(function () {
  "use strict";
  var Q = new URLSearchParams(location.search), R = window.MAPLESTRUCT_SITE_RENDER;
  if (Q.get("embed") === "builder") {
    document.documentElement.classList.add("ade-canvas-edit");
    var l = document.createElement("link"); // editing aids (selection, handles, guides): never part of a preview or export
    l.rel = "stylesheet"; l.href = "/ui/canvas-edit.css";
    document.head.appendChild(l);
    window.ADE_CANVAS = {ready: true};
    return;
  }
  if (Q.get("embed") === "thumb") { window.ADE_CANVAS = {ready: true}; return; } // a design-style preview: the builder mounts it
  function show(site, themes) {
    if (!site) site = R.migrate(window.ADE_DATA, window.ADE_T);
    var map = {};
    (themes || []).forEach(function (x) { map[x.id] = x.css; });
    R.setThemes(map, true);
    R.mount(site, {edit: false, assetBase: "/p/design-session/assets/"});
    window.ADE_CANVAS = {ready: true, site: site};
  }
  if (Q.get("source") === "migrate") return show(null);
  fetch("/api/state", {credentials: "same-origin"}).then(function (r) { return r.ok ? r.json() : null; }).then(function (st) {
    var s = st && st.site;
    var want = Q.get("source");
    var site = !s ? null : want === "approved" ? s.head : want === "pending" ? s.pending : (s.draft && s.draft.site) || s.pending || s.head;
    show(site || null, s && s.themes);
  }, function () { show(null); });
})();
