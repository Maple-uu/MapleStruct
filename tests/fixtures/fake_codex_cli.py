"""Stand-in for the Codex CLI in tests (MAPLESTRUCT_CODEX_CLI points here): no network, no account, no cost.

`--version`, `login status` (FAKE_CODEX_LOGIN: chatgpt | api-key | none) and `exec --json …` with the JSONL event stream.
exec refuses to answer unless the safety flags are present; [tool] in the request makes it report a command execution.
The answer is the strict envelope {"reply", "changes": "<JSON string>"}.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_model_server import answer_for  # noqa: E402

args = sys.argv[1:]
if "--version" in args:
    print("codex-cli 9.9.9")
    sys.exit(0)
if args[:2] == ["login", "status"]:
    who = os.environ.get("FAKE_CODEX_LOGIN", "chatgpt")
    sys.stderr.write({"chatgpt": "Logged in using ChatGPT\n", "api-key": "Logged in using an API key - sk-...\n"}.get(who, "Not logged in\n"))
    sys.exit(0 if who != "none" else 1)


def emit(ev):
    sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
    sys.stdout.flush()


prompt = sys.stdin.buffer.read().decode("utf-8")
need = ["exec", "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "--output-schema"]
ok = all(f in args for f in need) and args[args.index("--sandbox") + 1] == "read-only" and "shell_tool" in args and "unified_exec" in args \
    and "project_doc_max_bytes=0" in args and not any(k.upper().startswith("OPENAI_") for k in os.environ)
emit({"type": "thread.started", "thread_id": "t-1"})
emit({"type": "turn.started"})
if not ok:
    emit({"type": "turn.failed", "error": {"message": "stand-in: unsafe flags or API-key variables"}})
    sys.exit(1)
request = prompt.split("\nREQUEST:\n", 1)[-1]
if "[tool]" in request:
    emit({"type": "item.started", "item": {"id": "i1", "type": "command_execution", "command": "dir C:\\"}})
    import time
    time.sleep(5)
    sys.exit(0)
ans = answer_for(prompt)
env = {"reply": ans.pop("reply"), "changes": json.dumps(ans, ensure_ascii=False) if ans else ""}
emit({"type": "item.completed", "item": {"id": "i2", "type": "agent_message", "text": json.dumps(env, ensure_ascii=False)}})
emit({"type": "turn.completed", "usage": {"input_tokens": len(prompt) // 3, "cached_input_tokens": 0, "output_tokens": 150}})
