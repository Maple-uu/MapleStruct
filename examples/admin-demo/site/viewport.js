/* Viewport harness: loads index.html in an iframe of an exact CSS size and relays the self-test result. Test-only.
   Usage: viewport.html?w=390&h=844&route=dashboard[&selftest=1|&probe=1][&candidate=id|&library=id|&preview=pending|&version=v1][&scenario=lab&lang=zh] */
(function () {
  var p = new URLSearchParams(location.search);
  var w = Math.max(200, Math.min(2000, parseInt(p.get("w"), 10) || 390));
  var h = Math.max(200, Math.min(2000, parseInt(p.get("h"), 10) || 844));
  var route = (p.get("route") || "dashboard").replace(/[^a-z]/g, "");
  var q = new URLSearchParams();
  if (p.get("selftest") === "1") q.set("selftest", "1");
  if (p.get("probe") === "1") q.set("probe", "1");
  ["scenario", "lang"].forEach(function (k) { var v = (p.get(k) || "").replace(/[^a-z]/g, "").slice(0, 20); if (v) q.set(k, v); });
  ["candidate", "library", "version"].forEach(function (k) { var v = (p.get(k) || "").replace(/[^a-z0-9-]/g, ""); if (v) q.set(k, v); });
  if (p.get("preview") === "pending") q.set("preview", "pending");
  var f = document.createElement("iframe");
  f.width = w; f.height = h; f.title = "Demo at " + w + "x" + h;
  f.src = "index.html" + (q.toString() ? "?" + q.toString() : "") + "#/" + route;
  document.body.appendChild(f);
  window.addEventListener("message", function (e) {
    if (e.source !== f.contentWindow || !e.data) return;
    if (e.data.adeProbe) { var pr = document.createElement("pre"); pr.id = "ade-probe"; pr.textContent = e.data.adeProbe; document.body.appendChild(pr); return; }
    if (!e.data.adeSelftest) return;
    var pre = document.createElement("pre");
    pre.id = "ade-selftest"; pre.setAttribute("data-result", e.data.adeSelftest); pre.textContent = e.data.payload;
    document.body.appendChild(pre);
  });
})();
