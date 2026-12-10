"""A local stand-in for model APIs in tests and the builder e2e: OpenAI-compatible (/v1/models, /v1/chat/completions) and
Anthropic (/v1/models, /v1/messages). 127.0.0.1 only, no network, no cost.

The answer depends on markers in the request: [long] → cut off (finish_reason length), [think] → wrapped in <think> and a
code fence, [question] → reply only. Anything else renames the system to “本地模型改的系统” and relabels the first key figure.
"""
from __future__ import annotations

import http.server
import json
import threading

KEY = "test-key-0123456789"


def answer_for(prompt: str) -> dict:
    request = prompt.split("\nREQUEST:\n", 1)[-1].split("\n\nYOUR PREVIOUS ANSWER", 1)[0]
    if "[question]" in request:
        return {"reply": "只回答问题，不修改。"}
    raw = prompt.split("CURRENT DOCUMENT (JSON", 1)[1].split("):\n", 1)[1].split("\n\nREQUEST:\n", 1)[0]
    doc = json.loads(raw)
    kpi = next((b for p in doc["pages"] for s in p.get("sections", []) for b in s.get("blocks", []) if isinstance(b, dict) and b.get("type") == "kpi"), None)
    out = {"reply": "已用本地模型把系统改名，并修改了第一个关键指标。", "site": {"name": "本地模型改的系统"}}
    if kpi:
        out["update"] = [{"id": kpi["id"], "set": {"props": {"label": "本地模型指标"}}}]
    return out


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authed(self):
        if not self.server.require_key:
            return True
        return self.headers.get("Authorization") == "Bearer " + KEY or self.headers.get("x-api-key") == KEY

    def do_GET(self):
        self.server.log.append(("GET", self.path, dict(self.headers), None))
        if self.path.rstrip("/") not in ("/v1/models",):
            return self._send(404, {"error": {"message": "not found"}})
        if not self._authed():
            return self._send(401, {"error": {"message": "Incorrect API key provided"}})
        return self._send(200, {"object": "list", "data": [{"id": "local-test-model"}, {"id": "models/other-model"}]})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        self.server.log.append(("POST", self.path, dict(self.headers), body))
        if not self._authed():
            return self._send(401, {"error": {"message": "Incorrect API key provided"}})
        if self.path == "/v1/chat/completions":
            if "response_format" in body and self.server.reject_json_mode:
                return self._send(400, {"error": {"message": "response_format is not supported by this model"}})
            prompt = body["messages"][-1]["content"]
            text = json.dumps(answer_for(prompt), ensure_ascii=False)
            finish = "stop"
            if "[think]" in prompt.split("\nREQUEST:\n", 1)[-1]:
                text = "<think>先想一想 {不是 JSON}</think>\n```json\n" + text + "\n```"
            if "[long]" in prompt.split("\nREQUEST:\n", 1)[-1]:
                text, finish = text[:40], "length"
            return self._send(200, {"id": "x", "object": "chat.completion", "model": body.get("model"),
                                    "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": finish}],
                                    "usage": {"prompt_tokens": len(prompt) // 3, "completion_tokens": 120}})
        if self.path == "/v1/messages":
            if self.headers.get("anthropic-version") != "2023-06-01":
                return self._send(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "anthropic-version"}})
            prompt = body["messages"][-1]["content"]
            return self._send(200, {"id": "m", "type": "message", "role": "assistant", "model": body.get("model"), "stop_reason": "end_turn",
                                    "content": [{"type": "text", "text": json.dumps(answer_for(prompt), ensure_ascii=False)}],
                                    "usage": {"input_tokens": len(prompt) // 3, "output_tokens": 120}})
        return self._send(404, {"error": {"message": "not found"}})


def start(require_key=True, reject_json_mode=False):
    """Start on a free port; returns (server, base url ending in /v1). Stop with server.shutdown()."""
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.require_key, srv.reject_json_mode, srv.log = require_key, reject_json_mode, []
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/v1"


if __name__ == "__main__":
    s, url = start()
    print(url, flush=True)
    threading.Event().wait()
