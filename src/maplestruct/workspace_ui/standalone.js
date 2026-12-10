/* The approved site and every mutation come from the authenticated application. */
(async function () {
  "use strict";
  const app = document.getElementById("app"), renderer = window.MAPLESTRUCT_SITE_RENDER;
  let revision, busy = false, polling = false, generation = 0;
  const en = document.documentElement.lang === "en";
  function report(message) {
    const region = document.getElementById("toasts");
    const item = document.createElement("div"); item.className = "toast";
    item.textContent = message; region.append(item); setTimeout(() => item.remove(), 6500);
  }
  async function request(path, options) {
    const r = await fetch(path, options);
    const result = await r.json();
    if (r.status === 401 && revision) location.reload();
    if (!r.ok) { const e = Error(result.error || r.statusText); e.status = r.status; throw e; }
    return result;
  }
  function post(path, data) {
    return request(path, {method:"POST", headers:{"Content-Type":"application/json","X-App-Request":"1"}, body:JSON.stringify(data)});
  }
  function login(setup) {
    app.className = "";
    app.innerHTML = '<form class="card ade-login"><h1></h1><p class="muted"></p><label hidden><span></span><input class="input" name="code" autocomplete="one-time-code"></label><label><span></span><input class="input" name="name" autocomplete="username" required></label><label><span></span><input class="input" name="password" type="password" autocomplete="current-password" required minlength="1"></label><button class="btn btn-primary" type="submit"></button><p role="alert"></p></form>';
    const form = app.firstChild, labels = form.querySelectorAll("label span"), boxes = form.querySelectorAll("label");
    form.querySelector("h1").textContent = setup ? (en ? "Create the administrator" : "创建管理员账号") : (en ? "Sign in" : "登录管理系统");
    form.querySelector("p.muted").textContent = setup ? (en ? "First run: enter the one-time code shown in the server window. Passwords need at least 12 characters."
      : "首次使用：输入启动窗口中显示的一次性设置码。密码至少 12 个字符。") : "";
    labels[0].textContent=en?"One-time code":"一次性设置码"; labels[1].textContent=en?"Account":"账号"; labels[2].textContent=en?"Password":"密码";
    if (setup) { boxes[0].hidden = false; form.code.required = true; form.password.minLength = 12; form.password.autocomplete = "new-password"; }
    form.querySelector("button").textContent=setup?(en?"Create and sign in":"创建并登录"):(en?"Sign in":"登录");
    form.onsubmit = async e => {
      e.preventDefault();
      try { await post(setup?"/api/setup":"/api/login",Object.fromEntries(new FormData(form))); location.reload(); }
      catch (err) { form.querySelector("[role=alert]").textContent=err.message; }
    };
  }
  function apply(state) { revision=state.revision; renderer.update(state.site); }
  async function change(payload, file) {
    if (busy) return false;
    busy=true; generation++;
    try {
      const state=file ? await request("/api/import",{method:"POST",headers:{"X-App-Request":"1","X-Block":payload.block,"X-Revision":revision,"X-File-Name":encodeURIComponent(file.name||"")},body:file})
        : await post("/api/change",Object.assign({revision},payload));
      apply(state); document.dispatchEvent(new Event("ade-saved")); return true;
    } catch (err) {
      if (err.status === 409) { // someone else saved first: show their data at once, then the person decides again
        try { apply(await request("/api/state")); } catch (e) { /* the message below still applies */ }
        report(en ? "Someone else changed the data. The page now shows the latest version; please try again." : "数据已被其他人更新，页面已刷新为最新内容，请重试。");
      } else report(err.message);
      return false;
    }
    finally { busy=false; }
  }
  try {
    const response = await fetch("/api/state");
    if (response.status===401) { const why = await response.json().catch(() => ({})); return login(!!why.setup); }
    if (!response.ok) throw Error(response.statusText);
    const state = await response.json();
    const logout = async () => { try { await post("/api/logout",{}); location.reload(); } catch(err){ report(err.message); } };
    if (!state.site.pages.length) {
      app.textContent=en?"No pages assigned.":"此角色尚未分配页面。";
      const btn=document.createElement("button");btn.textContent=en?"Sign out":"退出登录";btn.onclick=logout;app.append(btn);return;
    }
    renderer.setThemes(await request("/themes.json"),true);
    revision=state.revision;
    renderer.mount(state.site,{role:state.role,operation:change,importRecords:(block,file)=>change({block},file),logout});
    // Keep unsaved form input and edit dialogs intact when another user writes.
    let dirty=false;
    document.addEventListener("input",e=>{if(e.target.closest("form[data-component=form]")) dirty=true;});
    document.addEventListener("click",e=>{if(e.target.closest("a[href^='#/']")) dirty=false;});
    function editing(){return dirty || document.querySelector("dialog[open]") || document.activeElement?.matches("input,textarea,select");}
    const sync=async()=>{
      if (document.hidden || busy || polling || editing()) return;
      polling=true; const token=generation;
      try { const next=await request("/api/state"); if (token===generation && !editing() && next.revision!==revision) apply(next); }
      catch(err){report(err.message);} finally{polling=false;}
    };
    document.addEventListener("ade-saved",()=>{dirty=false;});
    setInterval(sync,4000);
  } catch(err) { app.textContent=(en?"Cannot open application · ":"无法打开应用 · ")+err.message; }
})();
