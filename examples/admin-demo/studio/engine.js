/* ADE theme engine — JavaScript port of src/ade_design/{color,tokens,theme}.py for live preview only.
   Python remains the authority (accept/export recompile there). Parity is asserted by the Studio self-test
   against CSS compiled by Python (state.js → parity). Keep the two in step. */
window.ADE_ENGINE = (function () {
  "use strict";
  var WHITE = "#ffffff", INK = "#0b0f19", MIN_TEXT = 4.5, MIN_UI = 3.0;
  var SEMANTIC = [["success", "#1f9d55"], ["warning", "#c27803"], ["danger", "#d64545"], ["info", "#2f6fdb"]];
  var CHART_SEEDS = ["#3b5bdb", "#0ca678", "#e67700", "#ae3ec9", "#1098ad"];
  var TYPE = [["xs", -2, 1.333, 400, 0], ["sm", -1, 1.385, 400, 0], ["md", 0, 1.429, 400, 0], ["lg", 2, 1.5, 500, 0],
              ["xl", 10 / 7, 1.4, 600, 1], ["2xl", 12 / 7, 1.333, 600, 1], ["3xl", 16 / 7, 1.25, 600, 1]];
  var SPACE_STEPS = [0, 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64];
  // Phase 03.2: lookup tables are NOT duplicated here any more — they come from the parameter registry
  // (src/ade_design/registry/design-params.json → Studio state → reg[param].css.table), exactly what theme.py reads.
  var REG = null, ORDER = [], NEUTRAL, FONTS, SPACING, RADIUS, ROW, MOTION, SHADOW, CARD, CONTENT_MAX, HEADING, BUTTON, BADGE, BACKDROP, TABLE, CHART, ICON;
  function useRegistry(reg) {
    if (reg === REG) return;
    var T = function (k) { return reg[k].css.table; };
    NEUTRAL = T("neutral"); FONTS = T("font"); SPACING = T("spacing"); RADIUS = T("radius"); ROW = T("density"); MOTION = T("motion");
    SHADOW = T("shadow"); CARD = T("card"); CONTENT_MAX = T("layout"); HEADING = T("heading"); BUTTON = T("button"); BADGE = T("badge");
    BACKDROP = T("backdrop"); TABLE = T("table"); CHART = T("chart"); ICON = T("icon");
    REG = reg; ORDER = Object.keys(reg); affectedCache = {};
  }

  // ---- colour (mirrors color.py; Python round() is round-half-to-even) ----
  function pyRound(x) { var f = Math.floor(x), d = x - f; if (d === 0.5) return f % 2 === 0 ? f : f + 1; return Math.round(x); }
  function hexToRgb(h) {
    h = h.trim().replace(/^#/, "");
    if (h.length === 3) h = h.split("").map(function (c) { return c + c; }).join("");
    if (!/^[0-9a-fA-F]{6}$/.test(h)) throw new Error("invalid hex colour: " + h);
    return [0, 2, 4].map(function (i) { return parseInt(h.slice(i, i + 2), 16); });
  }
  function rgbToHex(rgb) { return "#" + rgb.map(function (c) { var v = Math.max(0, Math.min(255, pyRound(c))); return (v < 16 ? "0" : "") + v.toString(16); }).join(""); }
  function mix(a, b, t) { var ra = hexToRgb(a), rb = hexToRgb(b); return rgbToHex(ra.map(function (x, i) { return x + (rb[i] - x) * t; })); }
  function lin(c) { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }
  function luminance(h) { var r = hexToRgb(h).map(lin); return 0.2126 * r[0] + 0.7152 * r[1] + 0.0722 * r[2]; }
  function contrast(a, b) { var la = luminance(a), lb = luminance(b); if (la < lb) { var t = la; la = lb; lb = t; } return (la + 0.05) / (lb + 0.05); }
  function darkenUntil(color, bg, target, ink, steps) {
    steps = steps || 40;
    for (var i = 0; i <= steps; i++) { var c = mix(color, ink, i / steps); if (contrast(c, bg) >= target) return c; }
    throw new Error("cannot reach contrast " + target + " for " + color + " on " + bg);
  }
  function scale(base) {
    var s = {};
    [[50, .94], [100, .86], [200, .72], [300, .52], [400, .26]].forEach(function (x) { s[x[0]] = mix(base, WHITE, x[1]); });
    s[500] = base;
    [[600, .16], [700, .32], [800, .48], [900, .62], [950, .74]].forEach(function (x) { s[x[0]] = mix(base, INK, x[1]); });
    return s;
  }
  var SCALE_KEYS = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950];

  function colorsLight(seedNeutral, accent) {
    var neutral = scale(mix(seedNeutral, accent, 0.08)), brand = scale(accent);
    var surface = WHITE, subtle = neutral[50];
    var c = {}; // insertion order mirrors the Python dict
    c.bg = mix(neutral[50], WHITE, .5); c.surface = surface; c["surface-subtle"] = subtle; c["surface-sunken"] = neutral[100];
    c.border = neutral[200]; c["border-strong"] = neutral[300]; c.fg = neutral[950];
    c["fg-muted"] = darkenUntil(neutral[500], subtle, MIN_TEXT, INK);
    c["fg-subtle"] = darkenUntil(neutral[400], surface, MIN_UI, INK);
    c.accent = darkenUntil(brand[500], surface, MIN_TEXT, INK);
    c["accent-hover"] = null; c["accent-subtle"] = brand[50]; c["accent-fg"] = WHITE;
    c.focus = darkenUntil(brand[400], surface, MIN_UI, INK);
    c.accent = darkenUntil(c.accent, c["accent-subtle"], MIN_TEXT, INK);
    c["accent-hover"] = mix(c.accent, INK, .15);
    SEMANTIC.forEach(function (s) { c[s[0] + "-subtle"] = mix(s[1], WHITE, .9); c[s[0]] = darkenUntil(s[1], c[s[0] + "-subtle"], MIN_TEXT, INK); });
    var chart = [accent].concat(CHART_SEEDS.slice(1)).map(function (x) { return darkenUntil(x, surface, MIN_UI, INK); });
    return [c, neutral, brand, chart];
  }
  function colorsDark(seedNeutral, accent) {
    var neutral = scale(mix(seedNeutral, accent, 0.08)), brand = scale(accent);
    var bg = mix(neutral[950], "#000000", .35), surface = mix(neutral[950], neutral[900], .35), subtle = mix(surface, neutral[700], .30);
    var c = {};
    c.bg = bg; c.surface = surface; c["surface-subtle"] = subtle; c["surface-sunken"] = mix(surface, neutral[700], .55);
    c.border = mix(surface, neutral[500], .38); c["border-strong"] = mix(surface, neutral[400], .62); c.fg = neutral[50];
    c["fg-muted"] = darkenUntil(neutral[300], subtle, MIN_TEXT, WHITE);
    c["fg-subtle"] = darkenUntil(neutral[500], surface, MIN_UI, WHITE);
    var accSubtle = mix(brand[500], surface, .78), acc = darkenUntil(brand[400], subtle, MIN_TEXT, WHITE), accentFg = null, found = false;
    for (var i = 0; i <= 40; i++) {
      var cand = mix(acc, WHITE, i / 40), fg = contrast(INK, cand) >= contrast(WHITE, cand) ? INK : WHITE;
      if (contrast(fg, cand) >= MIN_TEXT && contrast(cand, surface) >= MIN_TEXT && contrast(cand, accSubtle) >= MIN_TEXT) { acc = cand; accentFg = fg; found = true; break; }
    }
    if (!found) throw new Error("no accessible dark accent for " + accent);
    c.accent = acc; c["accent-hover"] = mix(acc, WHITE, .14); c["accent-subtle"] = accSubtle; c["accent-fg"] = accentFg;
    c.focus = darkenUntil(brand[300], surface, MIN_UI, WHITE);
    SEMANTIC.forEach(function (s) { c[s[0] + "-subtle"] = mix(s[1], surface, .80); c[s[0]] = darkenUntil(s[1], c[s[0] + "-subtle"], MIN_TEXT, WHITE); });
    var chart = [accent].concat(CHART_SEEDS.slice(1)).map(function (x) { return darkenUntil(x, surface, MIN_UI, WHITE); });
    return [c, neutral, brand, chart];
  }

  function backdropTint(c, brand, dark) { // mirrors theme._backdrop
    var toward = dark ? WHITE : INK;
    c.bg = dark ? mix(c.bg, brand[900], .35) : mix(c.bg, brand[100], .45);
    ["fg-muted", "accent", "success", "warning", "danger", "info"].forEach(function (k) { c[k] = darkenUntil(c[k], c.bg, MIN_TEXT, toward); });
  }
  function navColors(style, dark, c, neutral) { // mirrors theme._nav (key order matters for CSS parity)
    if (style === "soft" || style === "line") {
      return {bg: c.surface, fg: c.fg, muted: c["fg-muted"], hover: c["surface-subtle"], "active-bg": style === "soft" ? c["accent-subtle"] : c.surface,
              "active-fg": c.accent, border: c.border, indicator: style === "soft" ? "transparent" : c.accent};
    }
    if (style === "contrast") {
      var bg = dark ? mix(c.bg, "#000000", .5) : c.fg;
      return {bg: bg, fg: dark ? c.fg : WHITE, muted: darkenUntil(dark ? neutral[400] : neutral[300], bg, MIN_TEXT, WHITE),
              hover: mix(bg, WHITE, dark ? .08 : .10), "active-bg": c.accent, "active-fg": c["accent-fg"],
              border: dark ? mix(bg, WHITE, .08) : bg, indicator: "transparent"};
    }
    var abg = c.accent, afg = c["accent-fg"];
    return {bg: abg, fg: afg, muted: darkenUntil(mix(afg, abg, .3), abg, MIN_TEXT, afg), hover: c["accent-hover"],
            "active-bg": c.surface, "active-fg": c.accent, border: abg, indicator: "transparent"};
  }

  function stack(fonts) { return fonts.map(function (f) { return f.indexOf(" ") >= 0 ? '"' + f + '"' : f; }).join(", "); }
  function g(x) { return String(parseFloat(x.toPrecision(6))); } // Python "%g" for the values used here

  function normalize(reg, params) {
    var out = {};
    Object.keys(reg).forEach(function (k) { out[k] = reg[k]["default"]; });
    Object.keys(params || {}).forEach(function (k) { if (k in reg && params[k] !== null && params[k] !== undefined) out[k] = reg[k].values === "hex" ? String(params[k]).toLowerCase() : params[k]; });
    return out;
  }

  function build(p, full) {
    var cols = (p.theme === "dark" ? colorsDark : colorsLight)(NEUTRAL[p.neutral], p.accent);
    var color = cols[0], neutral = cols[1], brand = cols[2], chart = cols[3];
    if (p.backdrop === "tint") backdropTint(color, brand, p.theme === "dark");
    var nav = navColors(p.nav_style, p.theme === "dark", color, neutral);
    var b = p.font_size, f = SPACING[p.spacing], row = ROW[p.density], r = RADIUS[p.radius], sh = SHADOW[p.theme][p.shadow];
    var heading = FONTS[p.heading_font === "same" ? p.font : p.heading_font];
    var V = []; // ordered [name, value] — same order as theme.css_vars()
    Object.keys(color).forEach(function (k) { V.push(["--ade-color-" + k, color[k]]); });
    SCALE_KEYS.forEach(function (k) { V.push(["--ade-neutral-" + k, neutral[k]]); });
    chart.forEach(function (v, i) { V.push(["--ade-chart-" + (i + 1), v]); });
    V.push(["--ade-font-sans", stack(FONTS[p.font])]);
    V.push(["--ade-font-mono", stack(FONTS.mono)]);
    TYPE.forEach(function (t) {
      var size = t[4] ? pyRound(b * t[1]) : b + t[1];
      V.push(["--ade-text-" + t[0], g(size / 16) + "rem"]); V.push(["--ade-leading-" + t[0], String(t[2])]); V.push(["--ade-weight-" + t[0], String(t[3])]);
    });
    [["regular", 400], ["medium", 500], ["semibold", 600]].forEach(function (w) { V.push(["--ade-weight-" + w[0], String(w[1])]); });
    SPACE_STEPS.forEach(function (k) { V.push(["--ade-space-" + k, pyRound(k * f) + "px"]); });
    [["sm", r[0]], ["md", r[1]], ["lg", r[2]], ["pill", 999]].forEach(function (x) { V.push(["--ade-radius-" + x[0], x[1] + "px"]); });
    [["row", row], ["control", row], ["toolbar", row + 8], ["sidebar", p.nav === "rail" ? 72 : 240], ["content-max", CONTENT_MAX[p.layout]]]
      .forEach(function (x) { V.push(["--ade-size-" + x[0], x[1] + "px"]); });
    [["sm", sh[0]], ["md", sh[1]], ["lg", sh[2]]].forEach(function (x) { V.push(["--ade-shadow-" + x[0], x[1]]); });
    V.push(["--ade-duration-fast", MOTION[p.motion][0] + "ms"]); V.push(["--ade-duration-base", MOTION[p.motion][1] + "ms"]);
    V.push(["--ade-ease", "cubic-bezier(.2,0,0,1)"]);
    var card = CARD[p.card], tbl = TABLE[p.table], ch = CHART[p.chart];
    [["font-heading", stack(heading)], ["color-scheme", p.theme], ["layout-nav", p.nav], ["card-border-color", card[0]], ["card-shadow", card[1]],
     ["table-rule", tbl[0]], ["table-stripe", tbl[1]], ["table-head-bg", tbl[2]], ["chart-bar-radius", ch[0]], ["chart-grid-dash", ch[1]],
     ["chart-grid-opacity", ch[2]], ["chart-line-width", ch[3]], ["icon-stroke", String(ICON[p.icon])]].forEach(function (x) { V.push(["--ade-" + x[0], x[1]]); });
    // Phase 03.1 structural style variables (same order as theme._build)
    var hd = HEADING[p.heading], bt = BUTTON[p.button], bd = BADGE[p.badge], bk = BACKDROP[p.backdrop];
    function size(v) { return typeof v === "string" ? v : pyRound(b * v) + "px"; }
    var X = [["card-bg", card[2]], ["card-border-width", card[3]], ["card-pad-x", card[4]], ["card-radius", card[5]], ["layout", p.layout]];
    Object.keys(nav).forEach(function (k) { X.push(["nav-" + k, nav[k]]); });
    X.push(["h1-size", size(hd[0])], ["h1-weight", String(hd[1])], ["h1-tracking", hd[2]], ["h1-transform", hd[3]],
           ["h2-size", size(hd[4])], ["h2-weight", String(hd[5])], ["h2-tracking", hd[6]], ["h2-transform", hd[7]],
           ["label-transform", hd[8]], ["label-tracking", hd[9]], ["kpi-size", size(hd[10])], ["kpi-weight", String(hd[11])],
           ["btn-radius", bt[0]], ["btn-border-width", bt[1]], ["btn-shadow", bt[2]], ["btn-transform", bt[3]], ["btn-tracking", bt[4]],
           ["btn-pad-x", bt[5]], ["btn-primary-bg", bt[6]], ["btn-primary-fg", bt[7]], ["btn-primary-border", bt[8]],
           ["btn-border-color", bt[9]], ["btn-primary-hover-bg", bt[10]], ["btn-primary-hover-fg", bt[11]],
           ["badge-bg", bd[0]], ["badge-border-width", bd[1]], ["badge-radius", bd[2]], ["badge-dot", bd[3]], ["badge-pad-x", bd[4]],
           ["badge-transform", bd[5]], ["badge-tracking", bd[6]], ["badge-weight", String(bd[7])],
           ["backdrop-image", bk[0]], ["backdrop-size", bk[1]]);
    // Phase 03.2: declarative parameters (css.mode map/value), appended in registry order (mirrors theme._build)
    // Phase 08: css.emitDefault=false parameters are omitted from :root at their default (mirrors theme.build full=False)
    ORDER.forEach(function (k) {
      var css = REG[k].css;
      if (!full && css.emitDefault === false && String(p[k]) === String(REG[k]["default"])) return;
      if (css.mode === "map") Object.keys(css.vars).forEach(function (v) { X.push([v, String(css.vars[v][String(p[k])])]); });
      else if (css.mode === "value") Object.keys(css.vars).forEach(function (v) { X.push([v, String(css.vars[v]).split("{value}").join(String(p[k]))]); });
    });
    X.forEach(function (x) { V.push(["--ade-" + x[0], x[1]]); });
    var rep = contrastReport(color, chart);
    [["fg", "bg"], ["muted", "bg"], ["active-fg", "active-bg"]].forEach(function (q) {
      var r = contrast(nav[q[0]], nav[q[1]]); rep.push({fg: "nav-" + q[0], bg: "nav-" + q[1], ratio: r, min: MIN_TEXT, pass: r >= MIN_TEXT});
    });
    return {vars: V, color: color, chart: chart, contrast: rep};
  }

  function contrastReport(c, chart) {
    var pairs = [["fg", "bg", MIN_TEXT], ["fg", "surface", MIN_TEXT], ["fg-muted", "surface", MIN_TEXT], ["fg-muted", "surface-subtle", MIN_TEXT],
                 ["accent", "surface", MIN_TEXT], ["accent-fg", "accent", MIN_TEXT], ["fg-subtle", "surface", MIN_UI], ["focus", "surface", MIN_UI],
                 ["border-strong", "surface", 1.0], ["accent", "accent-subtle", MIN_TEXT], ["fg-muted", "bg", MIN_TEXT]];
    SEMANTIC.forEach(function (s) { pairs.push([s[0], "surface", MIN_TEXT]); });
    SEMANTIC.forEach(function (s) { pairs.push([s[0], s[0] + "-subtle", MIN_TEXT]); });
    pairs.push(["accent", "bg", MIN_TEXT]); SEMANTIC.forEach(function (s) { pairs.push([s[0], "bg", MIN_TEXT]); }); // Phase 03.1
    var out = pairs.map(function (p) { var r = contrast(c[p[0]], c[p[1]]); return {fg: p[0], bg: p[1], ratio: r, min: p[2], pass: r >= p[2]}; });
    chart.forEach(function (h, i) { var r = contrast(h, c.surface); out.push({fg: "chart-" + (i + 1), bg: "surface", ratio: r, min: MIN_UI, pass: r >= MIN_UI}); });
    return out;
  }

  function resolve(reg, config, scope) {
    useRegistry(reg);
    var g0 = Object.assign({}, config.global || {});
    if (!scope || scope === "global") return normalize(reg, g0);
    var kind = scope.split(":")[0], name = scope.split(":")[1];
    var over = ((kind === "page" ? config.pages : config.components) || {})[name] || {};
    return normalize(reg, Object.assign(g0, over));
  }
  function varMap(vars) { var m = {}; vars.forEach(function (v) { m[v[0]] = v[1]; }); return m; }
  var affectedCache = {};
  function affected(reg, param, base) {
    var key = param + "|" + JSON.stringify(Object.keys(base).sort().map(function (k) { return [k, base[k]]; }));
    if (affectedCache[key]) return affectedCache[key];
    var ref = build(base, true).vars, refMap = varMap(ref), names = {};
    var probe = reg[param].values === "hex" ? ["#0ca678", "#d6336c", "#1c7ed6"] : reg[param].values;
    probe.forEach(function (v) {
      var p = Object.assign({}, base); p[param] = v;
      var cur = varMap(build(p, true).vars);
      Object.keys(refMap).forEach(function (k) { if (cur[k] !== refMap[k]) names[k] = true; });
    });
    return (affectedCache[key] = ref.map(function (v) { return v[0]; }).filter(function (k) { return names[k]; }));
  }
  function scopes(config) {
    var out = [];
    Object.keys(config.pages || {}).sort().forEach(function (k) { if (Object.keys(config.pages[k]).length) out.push("page:" + k); });
    Object.keys(config.components || {}).sort().forEach(function (k) { if (Object.keys(config.components[k]).length) out.push("component:" + k); });
    return out;
  }
  function selector(scope) { var p = scope.split(":"); return '[data-' + p[0] + '="' + p[1] + '"]'; }

  function compile(reg, config) {
    useRegistry(reg);
    var gp = resolve(reg, config, "global"), gm = build(gp), rows = gm.contrast.map(function (r) { r.scope = "global"; return r; });
    var L = ["/* Generated by ADE (theme compiler). Do not edit by hand: change the design config and recompile. */",
             "/* template: " + (config.template || "-") + " */", ":root {"];
    gm.vars.forEach(function (v) { L.push("  " + v[0] + ": " + v[1] + ";"); });
    L.push("}", "@media (prefers-reduced-motion: reduce) {", "  :root { --ade-duration-fast: 0ms; --ade-duration-base: 0ms; }", "}");
    scopes(config).forEach(function (sc) {
      var kind = sc.split(":")[0], name = sc.split(":")[1], over = (kind === "page" ? config.pages : config.components)[name];
      var sm = build(resolve(reg, config, sc), true), smap = varMap(sm.vars);
      var touched = {};
      Object.keys(over).forEach(function (k) { affected(reg, k, gp).forEach(function (n) { touched[n] = true; }); });
      // mirrors theme._referencing: re-declare variables whose value is var() of a re-declared variable
      for (var grow = true; grow;) {
        grow = false;
        gm.vars.forEach(function (v) {
          if (touched[v[0]]) return;
          var refs = v[1].match(/var\((--ade-[\w-]+)/g) || [];
          if (refs.some(function (r) { return touched[r.slice(4)]; })) { touched[v[0]] = true; grow = true; }
        });
      }
      L.push("/* scope " + sc + " */", selector(sc) + " {");
      sm.vars.forEach(function (v) { if (touched[v[0]]) L.push("  " + v[0] + ": " + v[1] + ";"); });
      L.push("}");
      sm.contrast.forEach(function (r) { r.scope = sc; rows.push(r); });
    });
    return {css: L.join("\n") + "\n", params: gp, contrast: rows, failures: rows.filter(function (r) { return !r.pass; })};
  }

  return {compile: compile, resolve: resolve, normalize: normalize, contrast: contrast, scopes: scopes};
})();
