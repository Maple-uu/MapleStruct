"""AI connections of the system builder (Phase 08.2, D-107): the assistant can use any model the person has.

Kinds of connection
* claude-code  the official Claude Code CLI on this computer (the person's Claude sign-in; see ai_assist.run_cli)
* codex        the official Codex CLI on this computer (the person's ChatGPT sign-in)
* openai       any OpenAI-compatible chat API: OpenAI, DeepSeek, Qwen (DashScope), Kimi, GLM, Gemini, OpenRouter,
               SiliconFlow, … and local servers (Ollama, LM Studio, vLLM)
* anthropic    the Anthropic Messages API

Protections (SECURITY.md, Phase 08.2)
* Only fixed programs and fixed flags are started; a request never names a program, a flag or a file. A connection's
  address must be https (http only for this computer or the local network), with no user name, query or fragment;
  redirects are never followed.
* The CLIs get no tools: Claude Code `--tools ""` (ai_assist), Codex with its command, file, browser, image, web-search,
  plugin and MCP features turned off, plus a read-only sandbox, an ignored user config and no AGENTS.md; any command,
  file change or tool call reported in Codex's event stream stops the run. Both run in an empty temporary folder.
* Subscription CLIs never switch to API billing: API-key variables are removed from their environment (by name, values
  are never read), Claude Code stops when its `apiKeySource` is not "none", and Codex runs only when `codex login status`
  reports a ChatGPT sign-in.
* API keys the person types in are stored in the user's MapleStruct config folder, encrypted for this Windows account (DPAPI),
  bound to the address they were entered for, and never sent back to the browser. Changing the address drops the key.
  A key can also come from an environment variable the person names.
* Answers are only data: ai_assist merges and validates them before anything reaches the draft.
"""
from __future__ import annotations

import base64
import ctypes
import http.client
import ipaddress
import json
import os
import pathlib
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

from . import config as CFG

KINDS = ("claude-code", "codex", "openai", "anthropic")
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+\-]{0,127}$")
ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
MAX_RESPONSE = 16 * 1024 * 1024
HTTP_TIMEOUT = 480

# presets: kind, base address, whether a key is needed, suggested models (aliases or ids that rarely change)
PRESETS = [
    {"id": "openai", "kind": "openai", "name": ["OpenAI API", "OpenAI API"], "baseUrl": "https://api.openai.com/v1", "key": True},
    {"id": "anthropic", "kind": "anthropic", "name": ["Anthropic API（Claude）", "Anthropic API (Claude)"], "baseUrl": "https://api.anthropic.com",
     "key": True, "models": ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"]},
    {"id": "deepseek", "kind": "openai", "name": ["DeepSeek", "DeepSeek"], "baseUrl": "https://api.deepseek.com/v1", "key": True},
    {"id": "qwen", "kind": "openai", "name": ["通义千问（阿里云百炼）", "Qwen (Alibaba Cloud)"], "baseUrl": "https://dashscope.aliyuncs.com/compatible-mode/v1", "key": True},
    {"id": "kimi", "kind": "openai", "name": ["Kimi（月之暗面）", "Kimi (Moonshot)"], "baseUrl": "https://api.moonshot.cn/v1", "key": True},
    {"id": "glm", "kind": "openai", "name": ["智谱 GLM", "Zhipu GLM"], "baseUrl": "https://open.bigmodel.cn/api/paas/v4", "key": True},
    {"id": "gemini", "kind": "openai", "name": ["Google Gemini", "Google Gemini"], "baseUrl": "https://generativelanguage.googleapis.com/v1beta/openai", "key": True},
    {"id": "openrouter", "kind": "openai", "name": ["OpenRouter（多家模型）", "OpenRouter (many models)"], "baseUrl": "https://openrouter.ai/api/v1", "key": True},
    {"id": "siliconflow", "kind": "openai", "name": ["硅基流动", "SiliconFlow"], "baseUrl": "https://api.siliconflow.cn/v1", "key": True},
    {"id": "ollama", "kind": "openai", "name": ["Ollama（本机模型）", "Ollama (local models)"], "baseUrl": "http://127.0.0.1:11434/v1", "key": False},
    {"id": "vllm", "kind": "openai", "name": ["vLLM（本机模型）", "vLLM (local models)"], "baseUrl": "http://127.0.0.1:8000/v1", "key": False},
    {"id": "lmstudio", "kind": "openai", "name": ["LM Studio（本机模型）", "LM Studio (local models)"], "baseUrl": "http://127.0.0.1:1234/v1", "key": False},
    {"id": "custom", "kind": "openai", "name": ["其他 OpenAI 兼容服务", "Other OpenAI-compatible service"], "baseUrl": "", "key": True},
]
CLAUDE_MODELS = ["sonnet", "opus", "haiku"]
BUILTIN = {
    "host": {"kind": "host", "name": ["当前宿主（项目交接）", "Existing host (project handoff)"]},
    "claude-code": {"kind": "claude-code", "name": ["Claude（本机 Claude Code）", "Claude (Claude Code on this computer)"]},
    "codex": {"kind": "codex", "name": ["ChatGPT（本机 Codex）", "ChatGPT (Codex on this computer)"]},
}


class ProviderError(ValueError):
    pass


# ---------------------------------------------------------------- addresses
def _loopback(host: str) -> bool:
    if not host:
        return False
    if host.lower() in ("localhost",):
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def _private(host: str) -> bool:
    try:
        a = ipaddress.ip_address(host.strip("[]"))
        return a.is_private or a.is_loopback or a.is_link_local
    except ValueError:
        return host.lower().endswith(".local") or host.lower() == "localhost"


def check_base_url(url: str) -> str:
    url = str(url or "").strip()
    if not url or len(url) > 300:
        raise ProviderError("address: required, at most 300 characters")
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("https", "http") or not u.hostname:
        raise ProviderError("address: must start with https:// (or http:// for this computer / the local network)")
    if u.username or u.password or "@" in u.netloc:
        raise ProviderError("address: no user name or password in the address")
    if u.query or u.fragment:
        raise ProviderError("address: no ? or # part")
    if u.scheme == "http" and not _private(u.hostname):
        raise ProviderError("address: internet services must use https://")
    try:
        u.port
    except ValueError:
        raise ProviderError("address: invalid port") from None
    return url.rstrip("/")


def host_of(url: str) -> str:
    try:
        u = urllib.parse.urlsplit(url)
        return (u.hostname or "") + (f":{u.port}" if u.port else "")
    except ValueError:
        return ""


def is_local(prov: dict) -> bool:
    if prov.get("kind") in ("claude-code", "codex"):
        return False
    h = urllib.parse.urlsplit(prov.get("baseUrl") or "").hostname or ""
    return _private(h)


# ---------------------------------------------------------------- stored configuration (user level, outside any project)
def _cfg_path():
    return CFG.config_home() / "ai-providers.json"


def _keys_path():
    return CFG.config_home() / "ai-keys.json"


def _read(p, default):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(p, obj, private=False):
    p = pathlib.Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if private:
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
    os.replace(tmp, p)


_LOCK = threading.RLock()


def configured() -> list[dict]:
    return [p for p in _read(_cfg_path(), {}).get("providers", []) if isinstance(p, dict) and p.get("kind") in ("openai", "anthropic")]


def get(pid: str) -> dict | None:
    if pid in BUILTIN:
        return {"id": pid, **BUILTIN[pid]}
    return next((dict(p) for p in configured() if p.get("id") == pid), None)


def save(b: dict) -> dict:
    """Create or change a connection. The key is write-only: it is stored encrypted and never returned."""
    preset = next((x for x in PRESETS if x["id"] == b.get("preset")), None)
    with _LOCK:
        provs = configured()
        cur = next((p for p in provs if p["id"] == b.get("id")), None) if b.get("id") else None
        if b.get("id") and not cur:
            raise ProviderError("unknown connection")
        if not cur and not preset:
            raise ProviderError("choose a kind of service first")
        kind = (cur or preset)["kind"]
        p = dict(cur or {"id": "c-" + secrets.token_hex(3), "preset": preset["id"], "kind": kind})
        name = str(b.get("name", p.get("name") or (preset["name"][0] if preset else ""))).strip()[:60]
        if not name:
            raise ProviderError("name: required")
        p["name"] = name
        url = check_base_url(b.get("baseUrl", p.get("baseUrl") or (preset or {}).get("baseUrl", "")))
        host_changed = cur is not None and host_of(cur.get("baseUrl", "")) != host_of(url)
        p["baseUrl"] = url
        model = str(b.get("model", p.get("model", "")) or "").strip()
        if model and not MODEL_RE.match(model):
            raise ProviderError("model: letters, digits and . _ : / @ + - only")
        p["model"] = model
        env = str(b.get("keyEnv", p.get("keyEnv", "")) or "").strip()
        if env and not ENV_RE.match(env):
            raise ProviderError("environment variable: letters, digits and _ only")
        p["keyEnv"] = env
        p["jsonMode"] = bool(b.get("jsonMode", p.get("jsonMode", True)))
        mt = b.get("maxTokens", p.get("maxTokens"))
        if mt in ("", None):
            p.pop("maxTokens", None)
        else:
            try:
                mt = int(mt)
            except (TypeError, ValueError):
                raise ProviderError("longest answer: a whole number") from None
            if not 256 <= mt <= 200000:
                raise ProviderError("longest answer: 256…200000 tokens")
            p["maxTokens"] = mt
        key = b.get("key")
        if isinstance(key, str) and key.strip():
            u = urllib.parse.urlsplit(url)
            if u.scheme != "https" and not _loopback(u.hostname or ""):
                raise ProviderError("an API key is only sent over https (or to this computer)")
            set_key(p["id"], key.strip(), host_of(url))
        elif host_changed or b.get("clearKey"):
            delete_key(p["id"])
        provs = [x for x in provs if x["id"] != p["id"]] + [p]
        _write(_cfg_path(), {"schema": "ade.ai-providers/0.1", "providers": provs})
    return public(p)


def delete(pid: str) -> None:
    with _LOCK:
        provs = configured()
        if not any(p["id"] == pid for p in provs):
            raise ProviderError("unknown connection")
        _write(_cfg_path(), {"schema": "ade.ai-providers/0.1", "providers": [p for p in provs if p["id"] != pid]})
        delete_key(pid)


# ---------------------------------------------------------------- keys (encrypted for this Windows account)
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> bytes:
    c32, k32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, len(data))
    ent = b"ade-ai-connection"
    ebuf = ctypes.create_string_buffer(ent, len(ent))
    blob_in = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_ent = _BLOB(len(ent), ctypes.cast(ebuf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _BLOB()
    fn = c32.CryptProtectData if protect else c32.CryptUnprotectData
    ok = fn(ctypes.byref(blob_in), None, ctypes.byref(blob_ent), None, None, 0x1, ctypes.byref(blob_out))
    if not ok:
        raise ProviderError("the key could not be " + ("encrypted" if protect else "decrypted") + " for this Windows account")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        k32.LocalFree(blob_out.pbData)


def _protect(raw: bytes) -> dict:
    if sys.platform == "win32":
        return {"dpapi": base64.b64encode(_dpapi(raw, True)).decode()}
    return {"plain": base64.b64encode(raw).decode()}  # elsewhere: readable only by this user (file mode 600)


def _unprotect(rec: dict) -> bytes:
    if "dpapi" in rec:
        return _dpapi(base64.b64decode(rec["dpapi"]), False)
    return base64.b64decode(rec.get("plain", ""))


def set_key(pid, key: str, host: str):
    if len(key) > 500 or any(ord(ch) < 33 for ch in key):
        raise ProviderError("API key: no spaces or line breaks, at most 500 characters")
    with _LOCK:
        ks = _read(_keys_path(), {}).get("keys", {})
        ks[pid] = {**_protect(key.encode("utf-8")), "host": host, "hint": key[-4:], "savedAt": time.strftime("%Y-%m-%dT%H:%M:%S")}
        _write(_keys_path(), {"schema": "ade.ai-keys/0.1", "note": "encrypted API keys of the AI connections; never commit or share",
                              "keys": ks}, private=True)


def delete_key(pid):
    with _LOCK:
        ks = _read(_keys_path(), {}).get("keys", {})
        if pid in ks:
            ks.pop(pid)
            _write(_keys_path(), {"schema": "ade.ai-keys/0.1", "keys": ks}, private=True)


def key_info(p: dict) -> dict:
    if p.get("keyEnv"):
        return {"source": "env", "env": p["keyEnv"], "present": bool(os.environ.get(p["keyEnv"]))}
    rec = _read(_keys_path(), {}).get("keys", {}).get(p.get("id"))
    if rec and rec.get("host") == host_of(p.get("baseUrl", "")):
        return {"source": "stored", "hint": "…" + str(rec.get("hint", ""))[-4:], "present": True}
    return {"source": None, "present": False}


def key_for(p: dict) -> str | None:
    if p.get("keyEnv"):
        return os.environ.get(p["keyEnv"]) or None
    rec = _read(_keys_path(), {}).get("keys", {}).get(p.get("id"))
    if not rec or rec.get("host") != host_of(p.get("baseUrl", "")):
        return None
    return _unprotect(rec).decode("utf-8")


# ---------------------------------------------------------------- CLIs on this computer
def _exe(names, env_var, extra=()):
    o = os.environ.get(env_var)
    if o:
        return o if pathlib.Path(o).is_file() else None
    for n in names:
        w = shutil.which(n)
        if w:
            return w
    for c in extra:
        if pathlib.Path(c).is_file():
            return str(c)
    return None


def find_codex() -> str | None:
    la = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData" / "Local")
    return _exe(["codex"], "MAPLESTRUCT_CODEX_CLI", [la / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe"])


def argv(cli: str) -> list[str]:
    return [sys.executable, cli] if cli.lower().endswith(".py") else [cli]


def with_system_proxy(env: dict) -> tuple[dict, str | None]:
    """CLIs read HTTPS_PROXY but not the Windows system proxy that proxy / VPN tools set. When the environment names no proxy,
    pass the system proxy on (as a browser would) so the CLI reaches its service the same way the person's own terminal does.
    Returns (env, "env" | "system" | None); the proxy address itself is never logged."""
    if any(k.upper() in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY") for k in env):
        return env, "env"
    try:
        sysp = urllib.request.getproxies()
    except OSError:
        sysp = {}
    https = sysp.get("https") or sysp.get("http")
    if not https:
        return env, None
    https = https if "://" in https else "http://" + https
    http_p = sysp.get("http") or https
    http_p = http_p if "://" in http_p else "http://" + http_p
    return {**env, "HTTPS_PROXY": https, "HTTP_PROXY": http_p, "NO_PROXY": "localhost,127.0.0.1,::1"}, "system"


def codex_env() -> dict:
    out = {}
    for k, v in os.environ.items():
        u = k.upper()
        if u.startswith(("OPENAI_", "AZURE_OPENAI_", "ANTHROPIC_")) or u in ("CODEX_API_KEY", "CLAUDECODE") or \
                (u.startswith("CLAUDE_CODE_") and u != "CLAUDE_CODE_OAUTH_TOKEN"):
            continue
        out[k] = v
    return with_system_proxy(out)[0]


_CACHE: dict = {}


def _cached(key, fn, ttl=60):
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    v = fn()
    _CACHE[key] = (time.time(), v)
    return v


def _version(cli, env):
    try:
        r = subprocess.run(argv(cli) + ["--version"], capture_output=True, timeout=20, env=env,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        m = re.search(r"(\d+(?:\.\d+)+)", (r.stdout or r.stderr or b"").decode("utf-8", "replace"))
        return m.group(1) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def codex_login() -> str:
    """'chatgpt' | 'api-key' | 'none' | 'unknown' — from `codex login status` (Codex reads its own sign-in; MapleStruct never does)."""
    cli = find_codex()
    if not cli:
        return "none"

    def probe():
        try:
            r = subprocess.run(argv(cli) + ["login", "status"], capture_output=True, timeout=30, env=codex_env(),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            return "unknown"
        t = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace").lower()
        if "chatgpt" in t:
            return "chatgpt"
        if "api key" in t or "api-key" in t:
            return "api-key"
        if "not logged in" in t:
            return "none"
        return "unknown"
    return _cached(("codex-login", cli), probe)


def codex_info() -> dict:
    cli = find_codex()
    return {"found": bool(cli), "version": _cached(("codex-ver", cli), lambda: _version(cli, codex_env())) if cli else None,
            "login": codex_login() if cli else "none"}


CODEX_OFF = ("shell_tool", "unified_exec", "view_image", "image_generation", "browser_use", "browser_use_external", "computer_use",
             "apps", "plugins", "in_app_browser", "hooks", "sleep_tool", "goals", "tool_suggest", "multi_agent", "code_mode_host",
             "remote_plugin", "workspace_dependencies", "skill_mcp_dependency_install", "deferred_tool_world_state")
CODEX_BAD_ITEMS = {"command_execution", "file_change", "mcp_tool_call", "web_search", "collab_tool_call", "image_generation",
                   "image_view", "computer_use", "browser_use"}
ENVELOPE = {"type": "object", "properties": {"reply": {"type": "string"}, "changes": {"type": "string"}},
            "required": ["reply", "changes"], "additionalProperties": False}


def codex_command(cli, model, work, schema_file) -> list[str]:
    if model and not MODEL_RE.match(model):
        raise ProviderError("model: letters, digits and . _ : / @ + - only")
    cmd = argv(cli) + ["exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
                       "--sandbox", "read-only", "--output-schema", str(schema_file), "-C", str(work),
                       "-c", 'approval_policy="never"', "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0"]
    for f in CODEX_OFF:
        cmd += ["--disable", f]
    if model:
        cmd += ["-m", model]
    return cmd + ["-"]


def run_codex(model: str, prompt: str, timeout: int = HTTP_TIMEOUT, on_start=None) -> dict:
    meta = {"model": model or "(Codex default)", "kind": "codex"}
    cli = find_codex()
    if not cli:
        return {"ok": False, "code": "start", "error": "Codex (the codex command) was not found on this computer", "meta": meta}
    login = codex_login()
    meta["login"] = login
    if login == "api-key":
        return {"ok": False, "code": "api-key", "error": "Codex is signed in with an API key (billed separately); sign in with ChatGPT instead.", "meta": meta}
    if login == "none":
        return {"ok": False, "code": "login", "error": "Codex is not signed in", "meta": meta}
    work = pathlib.Path(tempfile.mkdtemp(prefix="ade-ai-"))
    t0 = time.time()
    try:
        (work / "schema.json").write_text(json.dumps(ENVELOPE), encoding="utf-8")
        run_dir = work / "run"
        run_dir.mkdir()
        try:
            proc = subprocess.Popen(codex_command(cli, model, run_dir, work / "schema.json"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, cwd=run_dir, env=codex_env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            return {"ok": False, "code": "start", "error": str(e), "meta": meta}
        if on_start:
            on_start(proc)
        err_buf: list[bytes] = []
        def feed():
            try:
                proc.stdin.write(prompt.encode("utf-8"))
                proc.stdin.close()
            except OSError:
                pass
        threading.Thread(target=feed, daemon=True).start()
        err_t = threading.Thread(target=lambda: err_buf.append(proc.stderr.read()), daemon=True)
        err_t.start()
        timer = threading.Timer(timeout, proc.kill)
        timer.start()
        text, err, stop, usage = None, None, None, {}
        try:
            for line in proc.stdout:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                t = ev.get("type")
                item = ev.get("item") or {}
                if t in ("item.started", "item.updated", "item.completed") and item.get("type") in CODEX_BAD_ITEMS:
                    stop = ("tools", f"Codex tried to use a tool ({item.get('type')}); stopped.")
                    proc.kill()
                    break
                if t == "item.completed" and item.get("type") == "agent_message":
                    text = item.get("text")
                elif t == "turn.completed":
                    usage = ev.get("usage") or {}
                elif t == "turn.failed":
                    err = str((ev.get("error") or {}).get("message") or "turn failed")
                elif t == "error" and not err:
                    err = str(ev.get("message") or "error")
        finally:
            timer.cancel()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
            err_t.join(timeout=5)
            for f in (proc.stdout, proc.stderr):
                try:
                    f.close()
                except OSError:
                    pass
    finally:
        shutil.rmtree(work, ignore_errors=True)
    meta["seconds"] = round(time.time() - t0, 1)
    meta["tokens"] = {k: usage.get(k) for k in ("input_tokens", "output_tokens", "cached_input_tokens") if k in usage}
    if stop:
        return {"ok": False, "code": stop[0], "error": stop[1], "meta": meta}
    if text is None:
        msg = err or (b"".join(err_buf).decode("utf-8", "replace").strip()[-400:]) or f"exit code {proc.returncode}"
        return {"ok": False, "code": "timeout" if meta["seconds"] >= timeout - 1 else classify(msg), "error": msg[:600], "meta": meta}
    out = parse_json(text)
    if not isinstance(out, dict):
        return {"ok": False, "code": "format", "error": "The answer was not in the expected format.", "meta": meta}
    return {"ok": True, "out": out, "meta": meta}


# ---------------------------------------------------------------- HTTP
class _Conn:
    """A cancellable request: kill() closes the socket from another thread."""

    def __init__(self, conn):
        self.conn = conn

    def kill(self):
        try:
            if self.conn.sock:
                self.conn.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.conn.close()
        except OSError:
            pass


def _proxy_for(u) -> str | None:
    if _loopback(u.hostname or "") or _private(u.hostname or ""):
        return None
    try:
        if urllib.request.proxy_bypass(u.hostname):
            return None
    except OSError:
        pass
    return urllib.request.getproxies().get(u.scheme) or urllib.request.getproxies().get("https" if u.scheme == "https" else "http")


def fetch(method: str, url: str, headers: dict, body: bytes | None = None, timeout: int = HTTP_TIMEOUT, on_start=None) -> tuple[int, bytes]:
    """One request, no redirects. Uses the system proxy for internet addresses (never for this computer / the LAN)."""
    u = urllib.parse.urlsplit(url)
    https = u.scheme == "https"
    port = u.port or (443 if https else 80)
    ctx = ssl.create_default_context() if https else None
    proxy = _proxy_for(u)
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    if proxy:
        pu = urllib.parse.urlsplit(proxy if "://" in proxy else "http://" + proxy)
        ph = {}
        if pu.username:
            ph["Proxy-Authorization"] = "Basic " + base64.b64encode(f"{urllib.parse.unquote(pu.username)}:{urllib.parse.unquote(pu.password or '')}".encode()).decode()
        if https:
            conn = http.client.HTTPSConnection(pu.hostname, pu.port or 80, timeout=timeout, context=ctx)
            conn.set_tunnel(u.hostname, port, headers=ph or None)
        else:
            conn = http.client.HTTPConnection(pu.hostname, pu.port or 80, timeout=timeout)
            path = url
            headers = {**headers, **ph}
    else:
        conn = http.client.HTTPSConnection(u.hostname, port, timeout=timeout, context=ctx) if https else http.client.HTTPConnection(u.hostname, port, timeout=timeout)
    if on_start:
        on_start(_Conn(conn))
    try:
        conn.request(method, path, body=body, headers={"User-Agent": "ade-workspace", "Accept": "application/json", **headers})
        r = conn.getresponse()
        data = r.read(MAX_RESPONSE + 1)
        if len(data) > MAX_RESPONSE:
            raise ProviderError("the answer was too large")
        return r.status, data
    finally:
        conn.close()


def _err_text(data: bytes) -> str:
    try:
        j = json.loads(data)
        e = j.get("error", j)
        if isinstance(e, dict):
            return str(e.get("message") or e.get("msg") or e)[:400]
        return str(e)[:400]
    except ValueError:
        return data[:300].decode("utf-8", "replace")


def classify(msg: str, status: int | None = None) -> str:
    m = (msg or "").lower()
    if any(w in m for w in ("isn't allowed", "is not allowed", "unsupported region", "unsupported_country", "not available in your country",
                            "region is not supported", "request blocked before")):
        return "region"
    if status in (401, 403) or any(w in m for w in ("not logged in", "log in", "login", "authenticat", "unauthorized", "invalid api key",
                                                    "incorrect api key", "api key")):
        return "login"
    if status == 429 or any(w in m for w in ("usage limit", "rate limit", "limit reached", "quota", "insufficient", "balance", "too many")):
        return "limit"
    if status in (500, 502, 503, 504, 529) or "overloaded" in m:
        return "busy"
    if status == 404 or "model" in m and ("not found" in m or "does not exist" in m):
        return "model"
    return "error"


def parse_json(text):
    """The JSON object in a text answer: code fences, <think> blocks and text around it are tolerated."""
    if not isinstance(text, str):
        return None
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except ValueError:
        i, j = t.find("{"), t.rfind("}")
        if 0 <= i < j:
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                return None
    return None


def _endpoint(prov, path):
    base = prov["baseUrl"].rstrip("/")
    if prov["kind"] == "anthropic" and not base.endswith("/v1"):
        base += "/v1"
    return base + path


def _headers(prov, key):
    if prov["kind"] == "anthropic":
        h = {"anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        if key:
            h["x-api-key"] = key
        return h
    h = {"Content-Type": "application/json"}
    if key:
        h["Authorization"] = "Bearer " + key
    return h


def _need_key(prov, key):
    if key or is_local(prov):
        return None
    ki = key_info(prov)
    if ki.get("source") == "env":
        return f"the environment variable {prov['keyEnv']} is empty for the workspace (set it, then restart the workspace)"
    return "no API key saved for this connection"


def run_http(prov: dict, model: str, system: str, prompt: str, timeout: int = HTTP_TIMEOUT, on_start=None) -> dict:
    meta = {"model": model, "kind": prov["kind"], "requestAttempts": 0, "host": host_of(prov.get("baseUrl", ""))}
    t0 = time.time()
    if not model:
        return {"ok": False, "code": "model", "error": "choose a model for this connection first", "meta": meta}
    key = key_for(prov)
    miss = _need_key(prov, key)
    if miss:
        return {"ok": False, "code": "login", "error": miss, "meta": meta}
    hdr = _headers(prov, key)
    if prov["kind"] == "anthropic":
        body = {"model": model, "max_tokens": int(prov.get("maxTokens") or 16000), "system": system, "messages": [{"role": "user", "content": prompt}]}
        url = _endpoint(prov, "/messages")
    else:
        body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if prov.get("maxTokens"):
            body["max_tokens"] = int(prov["maxTokens"])
        if prov.get("jsonMode", True):
            body["response_format"] = {"type": "json_object"}
        url = _endpoint(prov, "/chat/completions")
    try:
        meta["requestAttempts"] = 1
        status, data = fetch("POST", url, hdr, json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout, on_start)
        if status == 400 and "response_format" in body:
            meta["jsonModeFallback"] = True  # some servers do not know JSON mode: ask again without it (the prompt asks for JSON)
            body.pop("response_format")
            meta["requestAttempts"] += 1
            status, data = fetch("POST", url, hdr, json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout, on_start)
    except (OSError, http.client.HTTPException, ProviderError) as e:
        meta["seconds"] = round(time.time() - t0, 1)
        msg = str(e) or type(e).__name__
        code = "offline" if isinstance(e, (ConnectionRefusedError, socket.gaierror)) or "refused" in msg.lower() else \
            "timeout" if isinstance(e, (socket.timeout, TimeoutError)) else "network"
        return {"ok": False, "code": code, "error": msg[:400], "meta": meta}
    meta["seconds"] = round(time.time() - t0, 1)
    if status >= 300:
        msg = _err_text(data)
        return {"ok": False, "code": classify(msg, status), "error": f"HTTP {status}: {msg}", "meta": meta}
    try:
        j = json.loads(data)
    except ValueError:
        return {"ok": False, "code": "format", "error": "the service did not answer with JSON", "meta": meta}
    if prov["kind"] == "anthropic":
        text = "".join(c.get("text", "") for c in j.get("content", []) if isinstance(c, dict) and c.get("type") == "text")
        trunc = j.get("stop_reason") == "max_tokens"
        u = j.get("usage") or {}
        meta["tokens"] = {"input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens")}
    else:
        ch = (j.get("choices") or [{}])[0]
        text = (ch.get("message") or {}).get("content") or ""
        trunc = ch.get("finish_reason") == "length"
        u = j.get("usage") or {}
        meta["tokens"] = {"input_tokens": u.get("prompt_tokens"), "output_tokens": u.get("completion_tokens")}
    if trunc:
        return {"ok": False, "code": "truncated", "error": "the answer was cut off (longest answer reached)", "meta": meta}
    out = parse_json(text)
    if not isinstance(out, dict):
        return {"ok": False, "code": "format", "error": "The answer was not in the expected format.", "meta": meta}
    return {"ok": True, "out": out, "meta": meta}


def list_models(prov: dict) -> dict:
    """The models a service offers (GET …/models: free, no generation). Used by “获取模型列表” and the connection test."""
    if prov["kind"] == "claude-code":
        return {"ok": True, "models": CLAUDE_MODELS}
    if prov["kind"] in ("host", "codex"):
        return {"ok": True, "models": []}
    key = key_for(prov)
    miss = _need_key(prov, key)
    if miss:
        return {"ok": False, "code": "login", "error": miss}
    try:
        status, data = fetch("GET", _endpoint(prov, "/models"), _headers(prov, key), None, 30)
    except (OSError, http.client.HTTPException, ProviderError) as e:
        msg = str(e) or type(e).__name__
        return {"ok": False, "code": "offline" if "refused" in msg.lower() or isinstance(e, ConnectionRefusedError) else "network", "error": msg[:300]}
    if status >= 300:
        msg = _err_text(data)
        return {"ok": False, "code": classify(msg, status), "error": f"HTTP {status}: {msg}"}
    try:
        j = json.loads(data)
        ids = [str(m.get("id")) for m in (j.get("data") or j.get("models") or []) if isinstance(m, dict) and m.get("id")]
    except (ValueError, AttributeError):
        return {"ok": False, "code": "format", "error": "unexpected answer"}
    ids = [re.sub(r"^models/", "", i) for i in ids if MODEL_RE.match(re.sub(r"^models/", "", i))]
    return {"ok": True, "models": sorted(set(ids))[:500]}


# ---------------------------------------------------------------- what the GUI sees
def public(p: dict) -> dict:
    kind = p["kind"]
    out = {"id": p["id"], "kind": kind, "preset": p.get("preset"), "name": p.get("name") or "", "model": p.get("model", "")}
    if kind in ("openai", "anthropic"):
        pre = next((x for x in PRESETS if x["id"] == p.get("preset")), {})
        local = is_local(p)
        ki = key_info(p)
        scope = "loopback" if _loopback(urllib.parse.urlsplit(p["baseUrl"]).hostname or "") else ("lan" if local else "external")
        out.update(scope=scope, baseUrl=p.get("baseUrl", ""), host=host_of(p.get("baseUrl", "")), local=local, cost="free" if local else "api",
                   key=ki, keyEnv=p.get("keyEnv", ""), jsonMode=p.get("jsonMode", True), maxTokens=p.get("maxTokens"),
                   models=pre.get("models", []),
                   ready=bool(p.get("model")) and (local or ki.get("present")),
                   problem=None if p.get("model") else "model",)
        if not out["problem"] and not (local or ki.get("present")):
            out["problem"] = "key"
    return out


def listing(claude_info: dict) -> dict:
    ci = codex_info()
    builtins = [
        {"id": "host", **BUILTIN["host"], "ready": True, "cost": "host", "models": []},
        {"id": "claude-code", "kind": "claude-code", "name": BUILTIN["claude-code"]["name"], "cost": "subscription", "local": False,
         "models": CLAUDE_MODELS, "found": claude_info.get("found"), "version": claude_info.get("version"), "ready": bool(claude_info.get("found")),
         "problem": None if claude_info.get("found") else "missing", "host": "Claude Code"},
        {"id": "codex", "kind": "codex", "name": BUILTIN["codex"]["name"], "cost": "subscription", "local": False, "models": [],
         "found": ci["found"], "version": ci["version"], "login": ci["login"], "host": "Codex",
         "ready": ci["found"] and ci["login"] in ("chatgpt", "unknown"),
         "problem": None if ci["found"] and ci["login"] in ("chatgpt", "unknown") else ("missing" if not ci["found"] else ci["login"])},
    ]
    return {"providers": builtins + [public(p) for p in configured()],
            "presets": [{"id": x["id"], "kind": x["kind"], "name": x["name"], "baseUrl": x["baseUrl"], "key": x["key"], "models": x.get("models", [])}
                        for x in PRESETS]}
