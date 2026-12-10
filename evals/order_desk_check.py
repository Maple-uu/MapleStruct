"""Measure the reviewed training application with fresh synthetic storage on loopback."""
import argparse
import contextlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples/order-desk"
sys.path.insert(0, str(ROOT / "src"))
from maplestruct.capture import find_browser, find_node


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


class Threaded(ThreadingMixIn, WSGIServer):
    """An idle browser pre-connection must not block other requests (the evaluator uses two browser contexts)."""
    daemon_threads = True


@contextlib.contextmanager
def serve(target, database=None):
    """Serve `target` (templates/static of a fixture copy) on a loopback port with disposable SQLite; yield the origin."""
    spec = importlib.util.spec_from_file_location("order_desk_fixture", FIXTURE / "app.py")
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    with tempfile.TemporaryDirectory() as tmp:
        db = database or pathlib.Path(tmp) / "training.sqlite"
        server = make_server("127.0.0.1", 0, app.application(db, target), server_class=Threaded, handler_class=Quiet)
        with server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                thread.join()


def eval_job(origin, *, viewports=((1280, 800), (768, 900), (390, 844)), keyboard=(1280, 390)):
    """Visual-evaluation job for the order desk (buyer view + anonymous sign-in page)."""
    return {"origin": origin, "target": "Harbor Supply order desk",
            "login": {"url": origin + "/login", "fields": [["Account", "buyer"], ["Password", "desk-buy"]], "submit": "Sign in"},
            "pages": [{"name": "login", "url": origin + "/login", "anonymous": True}, {"name": "dashboard", "url": origin + "/"},
                      {"name": "orders", "url": origin + "/orders"}, {"name": "new", "url": origin + "/new"}],
            "viewports": [list(v) for v in viewports], "keyboardWidths": list(keyboard)}


def check(target, out, database=None):
    spec = importlib.util.spec_from_file_location("order_desk_fixture", FIXTURE / "app.py")
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        db = database or pathlib.Path(tmp) / "training.sqlite"
        server = make_server("127.0.0.1", 0, app.application(db, target), handler_class=Quiet)
        with server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                subprocess.run([find_node(), str(ROOT / "tools/js/order_desk_check.mjs"), find_browser(),
                                f"http://127.0.0.1:{server.server_port}", str(out.resolve())], check=True, timeout=180)
            finally:
                server.shutdown()
                thread.join()
    return json.loads((out / "browser.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=pathlib.Path)
    args = ap.parse_args()
    check(FIXTURE, args.out)
