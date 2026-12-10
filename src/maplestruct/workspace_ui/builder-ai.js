/* MapleStruct — the AI assistant panel (Phase 08.2, D-105, D-107).
   The person chats here with the AI they connect: Claude Code or Codex on this computer (their own sign-in), any
   OpenAI-compatible or Anthropic API (their own key, stored encrypted by the server, never sent back here), or a local model.
   A finished answer is merged onto the current draft by the server, checked, and applied here as ONE undo step: the canvas
   jumps to the changed page and highlights what changed. Nothing is approved by the AI. */
(function () {
  "use strict";
  var B = window.ADEB, el = B.el, $ = B.$, t = B.t;
  var AI = B.AI = {st: null, job: null, box: null, marks: {}, draft: "", loading: false, found: {}};
  function A() { return B.app; }
  var ERR = {limit: "aiErr_limit", busy: "aiErr_busy", timeout: "aiErr_timeout", invalid: "aiErr_invalid", offline: "aiErr_offline",
             model: "aiErr_model", truncated: "aiErr_truncated", tools: "aiErr_tools", region: "aiErr_region"};
  var SUM = {"elements added": "aiSum_added", "elements removed": "aiSum_removed", "text edited": "aiSum_text", "moved or resized": "aiSum_moved",
             "other element settings": "aiSum_other", "page added": "aiSum_pageAdded", "page removed": "aiSum_pageRemoved", "page order": "aiSum_order",
             "sample data": "aiSum_data", "sections added": "aiSum_secAdded", "sections removed": "aiSum_secRemoved", "section order": "aiSum_secOrder"};
  var FIELD = {name: ["系统名称", "System name"], subtitle: ["副标题", "Subtitle"], user: ["当前用户", "User"], home: ["首页", "Home page"],
               theme: ["风格", "Style"], nav: ["导航名称", "Navigation name"], title: ["标题", "Title"], icon: ["图标", "Icon"],
               hidden: ["导航中隐藏", "Hidden from navigation"], group: ["分组", "Group"], width: ["宽度", "Width"], bg: ["背景", "Background"],
               roles: ["账号类型", "Account types"]};

  function load() {
    if (AI.loading) return Promise.resolve(AI.st);
    AI.loading = true;
    return B.act("ai-status", {}).then(function (st) {
      AI.loading = false; AI.st = st; AI.err = null;
      var next = st.busy || (st.readyJob !== AI.reviewed ? st.readyJob : null);
      if (next && !AI.job) track(next);
      draw();
      return st;
    }, function (e) { AI.loading = false; AI.err = e.message; draw(); });
  }
  AI.render = function (box) {
    AI.box = box;
    if (!AI.st) { B.clear(box).appendChild(el("p", {"class": "hint ai-pad", text: "…"})); load(); return; }
    draw();
  };
  AI.refresh = function () { var c = $("#ai-ctx"); if (c) c.textContent = ctxText(); var f = $('[data-act="ai-full"] span'); if (f) f.textContent = A().S.full ? t("aiFullExit") : t("aiFull"); };
  AI.focus = function () { var i = $("#ai-input"); if (i) i.focus(); };
  // From the "new system" dialog: open the assistant with the request. It is sent at once when a connection is ready;
  // otherwise it waits in the input while the person switches the assistant on or picks a connection (nothing is faked).
  AI.ask = function (text) {
    AI.draft = text;
    A().setRight("ai");
    var ready = AI.st ? Promise.resolve(AI.st) : B.act("ai-status", {}).then(function (st) { AI.st = st; return st; });
    return ready.then(function (st) {
      draw();
      var p = st && st.settings.enabled ? cur() : null;
      if (!p || !p.ready) { B.toast(B.lang === "en" ? "Switch on the AI assistant and choose a connection, then press Send." : "请先启用 AI 助手并选择可用的连接，然后点击发送。", true); AI.focus(); return false; }
      if (AI.job) { B.toast(t("aiBusyTip"), true); return false; }
      send();
      return true;
    }, function (e) { B.toast(t("aiErr", {e: e.message}), true); return false; });
  };

  function ctxText() {
    var S = A().S, pg = S.doc && B.Ops.page(S.doc, S.page), name = pg ? (pg.nav || pg.title || pg.id) : "";
    return S.sel.length ? t("aiContextSel", {p: name, n: S.sel.length}) : t("aiContext", {p: name});
  }
  // ---------------------------------------------------------------- connections (D-107)
  function provs() { return (AI.st && AI.st.providers) || []; }
  function cur() { var id = AI.st.settings.provider; return provs().filter(function (p) { return p.id === id; })[0] || provs()[0]; }
  function pname(p) { return Array.isArray(p.name) ? p.name[B.lang === "en" ? 1 : 0] : p.name; }
  function builtin(p) { return p.kind === "host" || p.kind === "claude-code" || p.kind === "codex"; }
  function cost(p) { if (p.kind === "host") return B.lang === "en" ? "Host plan" : "宿主额度"; return t(p.cost === "subscription" ? "aiCostSub" : p.cost === "free" ? "aiCostFree" : "aiCostApi"); }
  function problem(p) {
    return {missing: t("aiStatusMissing"), key: t("aiStatusNoKey"), model: t("aiStatusNoModel"), none: t("aiStatusLogin"), "api-key": t("aiStatusApiKey")}[p.problem] || "";
  }
  function setting(b) {
    return B.act("ai-settings", b).then(function (r) { AI.st = r; draw(); return r; }, function (e) { B.toast(t("aiErr", {e: e.message}), true); });
  }
  function provSelect() {
    var s = el("select", {"class": "input", id: "ai-provider", "aria-label": t("aiConn")}, provs().map(function (p) {
      var o = el("option", {value: p.id, text: pname(p) + " · " + cost(p) + (p.ready ? "" : " · " + problem(p))});
      if (p.id === cur().id) o.selected = true;
      return o;
    }).concat([el("option", {value: "__manage", text: t("aiManage")})]));
    s.addEventListener("change", function () {
      if (s.value === "__manage") { s.value = cur().id; manageDialog(); return; }
      setting({provider: s.value});
    });
    return s;
  }
  function modelControl(p, value) {
    if (p.kind === "host") return el("span", {text: B.lang === "en" ? "Current host session" : "由当前宿主决定"});
    if (p.kind === "claude-code") {
      var opts = (p.models || ["sonnet"]).slice();
      if (value && opts.indexOf(value) < 0) opts.push(value);
      var s = el("select", {"class": "input", id: "ai-model", "aria-label": t("aiModel")}, opts.map(function (m) {
        var o = el("option", {value: m, text: t("aiModel_" + m) === "aiModel_" + m ? m : t("aiModel_" + m)}); if (m === value) o.selected = true; return o;
      }));
      s.addEventListener("change", function () { setting({model: s.value}); });
      return s;
    }
    var list = (p.models || []).concat(AI.found[p.id] || []);
    var inp = el("input", {"class": "input", id: "ai-model", "aria-label": t("aiModel"), value: value || "", list: "ai-model-list",
                           placeholder: p.kind === "codex" ? (B.lang === "en" ? "Codex default" : "Codex 默认模型") : t("aiModelName")});
    inp.addEventListener("change", function () { setting({model: inp.value.trim()}); });
    return [inp, el("datalist", {id: "ai-model-list"}, list.map(function (m) { return el("option", {value: m}); }))];
  }
  function moreMenu(e) {
    var st = AI.st;
    B.menu(e.currentTarget, [
      {label: t("aiManage"), icon: "spark", act: "ai-manage", on: function () { manageDialog(); }},
      {label: t("aiClear"), icon: "trash", act: "ai-clear", disabled: !!AI.job || !st.messages.length, on: function () {
        B.act("ai-clear", {}).then(function (r) { AI.st = r; AI.marks = {}; draw(); }, function (x) { B.toast(t("aiErr", {e: x.message}), true); });
      }},
      {label: t("aiDisable"), icon: "x", act: "ai-off", disabled: !!AI.job, on: function () { setting({enabled: false}); }}]);
  }

  // ---------------------------------------------------------------- drawing
  function draw() {
    var box = AI.box;
    if (!box || box.hidden) return;
    var had = document.activeElement && document.activeElement.id === "ai-input";
    B.clear(box);
    if (AI.err && !AI.st) { box.appendChild(el("p", {"class": "hint ai-pad bad", text: t("aiErr", {e: AI.err})})); return; }
    var st = AI.st;
    if (!st) return;
    var p = cur();
    if (!st.settings.enabled || !p) { box.appendChild(consent()); return; }
    box.appendChild(el("div", {"class": "ai-head"},
      el("div", {"class": "ai-headrow"}, el("label", {"class": "ai-modelbox"}, el("span", {text: t("aiConn")}), provSelect()),
        B.btn(t("more"), {icon: "more", cls: "ghost", id: "ai-more", on: moreMenu})),
      el("label", {"class": "ai-modelbox"}, el("span", {text: t("aiModel")}), modelControl(p, st.settings.model)),
      p.ready ? null : el("p", {"class": "hint bad", text: t("aiNotReady", {p: problem(p)})})));
    var log = el("div", {"class": "ai-log", id: "ai-log", role: "log", "aria-live": "polite", "aria-label": t("ai"), tabindex: "0"});
    var msgs = st.messages || [];
    if (!msgs.length) {
      log.appendChild(el("div", {"class": "ai-msg ai"}, el("div", {"class": "who", text: t("aiName")}), el("p", {text: t("aiHello")})));
      log.appendChild(el("div", {"class": "ai-tries"}, ["aiTry1", "aiTry2", "aiTry3"].map(function (k) {
        return el("button", {type: "button", "class": "ai-try", "data-act": "ai-try", text: t(k), onclick: function () { var i = $("#ai-input"); i.value = t(k); AI.draft = i.value; i.focus(); }});
      })));
    }
    var last = lastApplied(msgs);
    msgs.forEach(function (m) { log.appendChild(m.role === "user" ? userMsg(m) : aiMsg(m, m.job === last)); });
    if (AI.job) log.appendChild(el("div", {"class": "ai-msg ai working", id: "ai-working"}, el("div", {"class": "who", text: pname(p)}),
      el("p", null, el("span", {"class": "dots", "aria-hidden": "true"}), el("span", {id: "ai-secs", text: workingText()}))));
    box.appendChild(log);
    var input = el("textarea", {"class": "input", id: "ai-input", rows: "3", maxlength: "4000", placeholder: t("aiPlaceholder"), "aria-label": t("aiPlaceholder")});
    input.value = AI.draft;
    input.addEventListener("input", function () { AI.draft = input.value; });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); send(); }
    });
    box.appendChild(el("div", {"class": "ai-compose"},
      el("div", {"class": "ai-ctx", id: "ai-ctx", text: ctxText()}),
      input,
      el("div", {"class": "ai-row"}, el("small", {"class": "muted", text: t("aiSendTip")}), el("span", {"class": "spacer"}),
        AI.job ? B.btn(t("aiStop"), {icon: "stop", text: t("aiStop"), id: "ai-stop", on: stop})
               : B.btn(t("aiSend"), {icon: "send", text: t("aiSend"), cls: "primary", id: "ai-send", on: send, disabled: !p.ready}))));
    log.scrollTop = log.scrollHeight;
    if (had) input.focus();
  }
  function consent() {
    var p = cur(), items;
    if (p.kind === "host") items = [B.lang === "en" ? "Your host must collect the task with workspace host next and return its edits. The builder sends no API request." : "由当前宿主运行 workspace host next 领取任务并回传修改。构建器不会自动调用模型服务。"];
    else if (p.kind === "claude-code") items = [t("aiIntro1", {v: p.version || "claude"}), t("aiIntro2"), t("aiIntro3")];
    else if (p.kind === "codex") items = [t("aiIntroCodex", {v: p.version || "codex"}), t("aiIntroSend", {h: "OpenAI（Codex）"}), t("aiIntro3")];
    else if (p.scope === "lan") items = [B.lang === "en" ? "This private-network endpoint receives project data." : "项目数据将发送到此私有网络端点。", t("aiIntroSend", {h: p.host}), t("aiIntro3")];
    else if (p.local) items = [t("aiIntroLocal", {h: p.host}), t("aiIntroSend", {h: p.host}), t("aiIntro3")];
    else items = [t("aiIntroApi", {n: pname(p)}), t("aiIntroSend", {h: p.host}), t("aiIntro3")];
    return el("div", {"class": "ai-card", id: "ai-consent"},
      el("h3", {text: t("aiIntroTitle")}),
      el("label", {"class": "ai-modelbox"}, el("span", {text: t("aiConn")}), provSelect()),
      el("ul", null, items.map(function (x) { return el("li", {text: x}); })),
      el("label", {"class": "ai-modelbox"}, el("span", {text: t("aiModel")}), modelControl(p, AI.st.settings.model)),
      p.ready ? null : el("p", {"class": "hint bad", text: t("aiNotReady", {p: problem(p)})}),
      el("div", {"class": "ai-acts"},
        B.btn(t("aiEnable"), {text: t("aiEnable"), cls: "primary", act: "ai-enable", disabled: !p.ready, on: function () {
          var m = $("#ai-model");
          setting({enabled: true, consent: true, provider: p.id, model: m ? m.value.trim() : AI.st.settings.model}).then(function () { AI.focus(); });
        }}),
        B.btn(t("aiManage"), {text: t("aiManage"), act: "ai-manage", on: function () { manageDialog(); }})));
  }
  function errText(m) {
    var k = m.kind, c = m.code, api = k === "openai" || k === "anthropic";
    if (c === "login") return t(k === "codex" ? "aiErr_loginCodex" : api ? "aiErr_loginApi" : "aiErr_login");
    if (c === "api-key") return t(k === "codex" ? "aiErr_apikeyCodex" : "aiErr_apikey");
    if (c === "network") return t("aiErr_network", {e: m.error || ""});
    return ERR[c] ? t(ERR[c]) : t("aiErr", {e: m.error || "?"});
  }

  // ---------------------------------------------------------------- managing connections (D-107)
  function manageDialog() {
    var body = el("div", {"class": "conn", id: "conn"});
    var dlg = B.dialog(t("aiConnTitle"), body, [{label: t("close")}], {wide: true, onclose: function () { draw(); }});
    function row(p) {
      var meta = [p.host, p.model || (p.kind === "codex" ? "" : null), cost(p)].filter(Boolean).join(" · ");
      if (p.kind === "claude-code" || p.kind === "codex") meta = [p.version ? "v" + p.version : null, cost(p)].filter(Boolean).join(" · ");
      return el("div", {"class": "conn-row", "data-conn": p.id},
        el("div", {"class": "conn-name"}, el("b", {text: pname(p)}), el("small", {"class": "muted", text: meta})),
        el("span", {"class": "badge" + (p.ready ? " ok" : ""), text: p.ready ? t("aiStatusReady") : problem(p)}),
        builtin(p) ? null : [B.btn(t("aiEdit") + " · " + pname(p), {text: t("aiEdit"), act: "conn-edit", on: function () { render(p); }}),
                             B.btn(t("aiDelete") + " · " + pname(p), {icon: "trash", cls: "ghost", act: "conn-del", on: function () { del(p); }})]);
    }
    function render(edit) {
      B.clear(body);
      body.appendChild(el("p", {"class": "hint", text: t("aiConnHint")}));
      body.appendChild(el("h3", {"class": "conn-h", text: t("aiBuiltin")}));
      provs().filter(builtin).forEach(function (p) { body.appendChild(row(p)); });
      var mine = provs().filter(function (p) { return !builtin(p); });
      body.appendChild(el("h3", {"class": "conn-h", text: t("aiYours")}));
      mine.forEach(function (p) { body.appendChild(row(p)); });
      if (edit) { body.appendChild(form(edit)); var f = $("#conn-name"); if (f) f.focus(); return; }
      var pre = el("select", {"class": "input", id: "conn-preset", "aria-label": t("aiService")}, (AI.st.presets || []).map(function (x) {
        return el("option", {value: x.id, text: B.L({zh: x.name[0], en: x.name[1]})});
      }));
      body.appendChild(el("div", {"class": "conn-add"}, el("label", {"class": "ai-modelbox"}, el("span", {text: t("aiService")}), pre),
        B.btn(t("aiAdd"), {icon: "plus", text: t("aiAdd"), cls: "primary", act: "conn-add", on: function () {
          var x = (AI.st.presets || []).filter(function (q) { return q.id === pre.value; })[0];
          render({preset: x.id, kind: x.kind, name: B.L({zh: x.name[0], en: x.name[1]}), baseUrl: x.baseUrl, model: "", models: x.models || [],
                  needsKey: x.key, isNew: true});
        }})));
    }
    function form(p) {
      var local = p.isNew ? !p.needsKey : p.local;
      var keyRec = p.key || {};
      var name = el("input", {"class": "input", id: "conn-name", value: p.name || "", maxlength: "60"});
      var url = el("input", {"class": "input", id: "conn-url", value: p.baseUrl || "", placeholder: "https://…/v1", spellcheck: "false"});
      var src = el("select", {"class": "input", id: "conn-keysrc"}, [el("option", {value: "typed", text: t("aiKeyTyped")}), el("option", {value: "env", text: t("aiKeyEnv")})]);
      if (p.keyEnv) src.value = "env";
      var key = el("input", {"class": "input", id: "conn-key", type: "password", autocomplete: "off", spellcheck: "false",
                             placeholder: keyRec.source === "stored" ? t("aiKeyStored", {h: keyRec.hint || ""}) : local ? t("aiKeyNone") : "sk-…"});
      var envName = el("input", {"class": "input", id: "conn-keyenv", value: p.keyEnv || "", placeholder: "DEEPSEEK_API_KEY", spellcheck: "false"});
      var model = el("input", {"class": "input", id: "conn-model", value: p.model || "", list: "conn-models", spellcheck: "false"});
      var models = el("datalist", {id: "conn-models"}, (p.models || []).concat(AI.found[p.id] || []).map(function (m) { return el("option", {value: m}); }));
      var maxt = el("input", {"class": "input", id: "conn-maxtokens", type: "number", min: "256", max: "200000", value: p.maxTokens || ""});
      var json = el("input", {type: "checkbox", id: "conn-json"}); json.checked = p.jsonMode !== false;
      var note = el("p", {"class": "hint", id: "conn-note", role: "status"});
      var keyRow = el("label", {"class": "field"}, el("span", {text: t("aiKey")}), key);
      var envRow = el("label", {"class": "field"}, el("span", {text: t("aiKeyEnvName")}), envName);
      function sync() { keyRow.hidden = src.value !== "typed"; envRow.hidden = src.value !== "env"; }
      src.addEventListener("change", sync); sync();
      function payload() {
        var b = {name: name.value.trim(), baseUrl: url.value.trim(), model: model.value.trim(), jsonMode: json.checked, maxTokens: maxt.value.trim()};
        if (p.isNew) b.preset = p.preset; else b.id = p.id;
        if (src.value === "env") b.keyEnv = envName.value.trim(); else { b.keyEnv = ""; if (key.value.trim()) b.key = key.value.trim(); }
        return b;
      }
      function save(quiet) {
        return B.act("ai-provider-save", payload()).then(function (r) {
          AI.st = r; key.value = "";
          if (p.isNew) { p = provs().filter(function (x) { return x.id === r.saved; })[0] || p; }
          if (!quiet) { B.toast(t("aiSaved")); render(null); }
          return r;
        }, function (e) { note.textContent = t("aiErr", {e: e.message}); note.className = "hint bad"; throw e; });
      }
      function fetchModels() {
        save(true).then(function (r) {
          return B.act("ai-models", {id: r.saved}).then(function (m) {
            if (!m.ok) { note.textContent = errText({code: m.code, error: m.error, kind: p.kind}); note.className = "hint bad"; return; }
            AI.found[r.saved] = m.models;
            B.clear(models); m.models.forEach(function (x) { models.appendChild(el("option", {value: x})); });
            if (!model.value && m.models.length) model.value = m.models[0];
            note.textContent = t("aiModelsFound", {n: m.models.length}); note.className = "hint";
          });
        }).catch(function () { /* shown in the note */ });
      }
      return el("div", {"class": "conn-form", id: "conn-form"},
        el("label", {"class": "field"}, el("span", {text: t("aiName2")}), name),
        el("label", {"class": "field"}, el("span", {text: t("aiAddress")}), url),
        el("label", {"class": "field"}, el("span", {text: t("aiKeySource")}), src), keyRow, envRow,
        el("label", {"class": "field"}, el("span", {text: t("aiModelName")}), model, models),
        el("details", null, el("summary", {text: t("aiAdvanced")}),
          el("label", {"class": "field"}, el("span", {text: t("aiMaxTokens")}), maxt),
          el("label", {"class": "check"}, json, el("span", {text: t("aiJsonMode")}))),
        note,
        el("div", {"class": "ai-acts"},
          B.btn(t("aiSaveConn"), {text: t("aiSaveConn"), cls: "primary", act: "conn-save", on: function () { save(false).catch(function () {}); }}),
          B.btn(t("aiFetchModels"), {text: t("aiFetchModels"), act: "conn-models", on: fetchModels}),
          B.btn(t("cancel"), {text: t("cancel"), act: "conn-cancel", on: function () { render(null); }})));
    }
    function del(p) {
      B.confirm(t("aiDelete"), t("aiDelConfirm", {n: pname(p)}), t("del"), function () {
        B.act("ai-provider-delete", {id: p.id}).then(function (r) { AI.st = r; B.toast(t("aiDeleted")); render(null); },
          function (e) { B.toast(t("aiErr", {e: e.message}), true); });
      }, true);
    }
    render(null);
    return dlg;
  }
  function userMsg(m) { return el("div", {"class": "ai-msg you"}, el("div", {"class": "who", text: t("aiYou")}), el("p", {text: m.text})); }
  function aiMsg(m, isLast) {
    var mdl = m.model ? (/^[a-z]+$/.test(m.model) ? m.model.charAt(0).toUpperCase() + m.model.slice(1) : m.model) : "";
    var body = [el("div", {"class": "who", text: (m.provider || t("aiName")) + (mdl ? " · " + mdl : "") + (m.seconds >= 1 ? " · " + Math.round(m.seconds) + (B.lang === "en" ? " s" : " 秒") : "")
      + (m.tokens ? " · " + kfmt(m.tokens.in + m.tokens.out) + " tokens" : "")})];
    if (m.status === "error") body.push(el("p", {"class": "bad", text: errText(m)}));
    else if (m.status === "cancelled") body.push(el("p", {"class": "muted", text: t("aiCancelled")}));
    else if (m.text) body.push(el("p", {text: m.text}));
    if (m.status === "done" && m.changed) {
      var rows = (m.summary || []).slice(0, 8);
      body.push(el("div", {"class": "ai-sum"}, el("b", {text: t("aiChanged")}), el("ul", null, rows.map(function (r) { return el("li", {text: sumLine(r)}); }))));
      var acts = [];
      if (m.undone) acts.push(el("span", {"class": "badge", text: t("aiUndone")}));
      else if (isLast && AI.marks[m.job]) acts.push(B.btn(t("aiUndo"), {icon: "undo", text: t("aiUndo"), act: "ai-undo", on: function () { undoJob(m.job); }}));
      if (!m.undone) acts.push(B.btn(A().S.full ? t("aiFullExit") : t("aiFull"), {icon: "eye", text: A().S.full ? t("aiFullExit") : t("aiFull"), act: "ai-full",
        on: function () { A().fullView(!A().S.full); draw(); }}));
      body.push(el("div", {"class": "ai-acts"}, acts));
    } else if (m.status === "done" && !m.changed && !m.text) body.push(el("p", {"class": "muted", text: t("aiNoChange")}));
    return el("div", {"class": "ai-msg ai" + (m.status === "error" ? " err" : ""), "data-job": m.job || null}, body);
  }
  function kfmt(n) { return n >= 1000 ? (Math.round(n / 100) / 10) + "k" : String(n); }
  function lastApplied(msgs) {
    for (var i = msgs.length - 1; i >= 0; i--) if (msgs[i].role === "ai" && msgs[i].changed && msgs[i].status === "done") return msgs[i].job;
    return null;
  }
  function sumLine(r) {
    var parts = String(r.param).split(" · "), what = parts.pop(), where = parts.join(" · ");
    var label = SUM[what] ? t(SUM[what]) : FIELD[what] ? FIELD[what][B.lang === "en" ? 1 : 0] : what;
    if (what === "home" && typeof r.to === "string") { var hp = B.Ops.page(A().S.doc, r.to); if (hp) r = {param: r.param, from: null, to: hp.nav || hp.title || r.to}; } // a page by its name, not its id
    if (r.to === "") return (where ? where + " · " : "") + label + (B.lang === "en" ? ": (cleared)" : "：（已清空）");
    var val = typeof r.to === "number" ? (B.lang === "en" ? ": " + r.to : "：" + r.to + " 处") : r.to !== null && r.to !== undefined && typeof r.to !== "object" ? "：" + r.to
            : r.from !== null && r.from !== undefined && typeof r.from !== "object" ? "：" + r.from : "";
    return (where ? where + " · " : "") + label + val;
  }
  function workingText() { if (cur().kind === "host") return B.lang === "en" ? "Awaiting host reply" : "等待宿主领取并回复"; return t(AI.job && AI.job.attempt > 1 ? "aiRepair" : "aiWorking", {s: Math.round(AI.job ? AI.job.seconds : 0)}); }

  // ---------------------------------------------------------------- running
  function send() {
    var i = $("#ai-input"), text = (i ? i.value : AI.draft).trim(), S = A().S;
    if (!text || AI.job || !S.doc) return;
    var sendBtn = $("#ai-send"); if (sendBtn) sendBtn.disabled = true;
    B.act("ai-chat", {message: text, site: S.doc, page: S.page, sel: S.sel.slice()}).then(function (v) {
      AI.draft = "";
      AI.st.messages.push({role: "user", text: text, job: v.job});
      track(v.job);
      draw();
    }, function (e) { if (sendBtn) sendBtn.disabled = false; B.toast(t("aiErr", {e: e.message}), true); });
  }
  function busyTab(on) { var b = $("#rtab-ai"); if (b) { b.classList.toggle("busy", on); if (on) b.title = t("aiBusyTip"); else b.removeAttribute("title"); } }
  function track(jid) {
    AI.job = {id: jid, seconds: 0, attempt: 1};
    busyTab(true);
    var tick = function () {
      if (!AI.job || AI.job.id !== jid) return;
      B.act("ai-job", {job: jid}).then(function (v) {
        if (!AI.job || AI.job.id !== jid) return;
        AI.job.seconds = v.seconds; AI.job.attempt = v.attempt;
        var s = $("#ai-secs"); if (s) s.textContent = workingText();
        if (v.status === "running") { setTimeout(tick, 1000); return; }
        AI.job = null; AI.reviewed = jid;
        busyTab(false);
        var after = v.status === "done" && v.changed && !v.applied ? apply(v) : Promise.resolve();
        after.then(load);
      }, function (e) {
        if (e.status === 404) { AI.job = null; busyTab(false); load(); return; } // the server restarted: the run is gone
        setTimeout(tick, 2000);
      });
    };
    setTimeout(tick, 800);
  }
  function stop() { if (AI.job) B.act("ai-cancel", {job: AI.job.id}).catch(function () { /* finished meanwhile */ }); }
  function apply(v) {
    var S = A().S;
    var base = S.doc;
    return B.act("ai-apply", {job: v.job, site: base}).then(function (r) {
      if (S.doc !== base) return apply(v);
      var n = (r.summary || []).reduce(function (a, x) { return a + (typeof x.to === "number" ? x.to : 1); }, 0);
      A().applyDoc(r.site, t("aiApplied", {n: n}));
      AI.marks[v.job] = JSON.stringify(A().S.doc);
      var target = (r.pages || []).filter(function (p) { return B.Ops.page(A().S.doc, p); })[0];
      if (target && target !== A().S.page) A().gotoPage(target);
      setTimeout(function () { (r.ids || []).slice(0, 12).forEach(A().flash); if (r.ids && r.ids[0]) A().reveal(r.ids[0]); }, 250);
      B.toast(t("aiApplied", {n: n}));
      if (r.overwritten && r.overwritten.length) B.toast(t("aiOverwritten", {p: r.overwritten.join(B.lang === "en" ? ", " : "、")}));
      if (r.skipped && r.skipped.length) B.toast(t("aiSkipped", {n: r.skipped.length}), true);
    }, function (e) { B.toast(t("aiErr", {e: e.message}), true); });
  }
  function undoJob(jid) {
    if (AI.marks[jid] !== JSON.stringify(A().S.doc)) { B.toast(t("aiUndoLater"), true); delete AI.marks[jid]; draw(); return; }
    A().undoStep();
    delete AI.marks[jid];
    B.act("ai-undone", {job: jid}).then(load, load);
  }
})();
