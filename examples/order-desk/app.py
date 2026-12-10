"""Harbor Supply's local training ledger. Run with a disposable SQLite database."""
import argparse
import hmac
import math
import secrets
import sqlite3
from contextlib import closing
from html import escape
from http.cookies import SimpleCookie
from pathlib import Path
from string import Template
from urllib.parse import parse_qs, urlencode
from wsgiref.simple_server import make_server

ROOT = Path(__file__).resolve().parent
ACCOUNTS = {"reader": ("desk-view", "Viewer"), "buyer": ("desk-buy", "Buyer")}
PAGE_SIZE = 5


def initialize(db):
    with closing(sqlite3.connect(db)) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, item TEXT NOT NULL, units INTEGER NOT NULL, state TEXT NOT NULL)")
        if not con.execute("SELECT count(*) FROM orders").fetchone()[0]:
            names = ["Field notebooks", "Archive folders", "Packing labels", "Safety glasses",
                     "Sample trays", "Storage bins", "Cable ties", "Paper rolls", "Shipping boxes",
                     "Bench mats", "Index cards", "Clipboards"]
            con.executemany("INSERT INTO orders(item,units,state) VALUES (?,?,?)",
                            [(name, 12 + i * 3, "Received" if i % 3 == 0 else "Open") for i, name in enumerate(names)])


def render(root, name, **values):
    return Template((root / "templates" / (name + ".html")).read_text(encoding="utf-8")).substitute(values)


def application(db, root=ROOT):
    initialize(db)
    sessions = {}

    def app(env, start):
        path = env["PATH_INFO"]
        method = env["REQUEST_METHOD"]
        cookies = SimpleCookie(env.get("HTTP_COOKIE", ""))
        sid = cookies["desk"].value if "desk" in cookies else ""
        user, csrf = sessions.get(sid, ("", ""))

        def reply(status, body="", headers=(), mime="text/html; charset=utf-8"):
            start(status, [("Content-Type", mime), ("Cache-Control", "no-store"),
                           ("X-Content-Type-Options", "nosniff"), *headers])
            return [body.encode("utf-8")]

        def redirect(to, headers=()):
            return reply("303 See Other", headers=[("Location", to), *headers])

        def page(title, body, section, sheet=""):
            nav = ""
            if user:
                links = []
                for url, label in [("/", "Dashboard"), ("/orders", "Orders"), ("/new", "New order")]:
                    if url == "/new" and user != "buyer":
                        continue
                    active = ' aria-current="page"' if url == path else ""
                    links.append(f'<a href="{url}"{active}>{label}</a>')
                nav = '<nav aria-label="Main">' + "".join(links) + "</nav><span class=role>" + ACCOUNTS[user][1] + "</span>"
            css = f'<link rel="stylesheet" href="/static/{sheet}.css">' if sheet else ""
            return reply("200 OK", render(root, "shell", title=title, nav=nav, body=body, section=section, sheet=css))

        if method == "GET" and path.startswith("/static/"):
            name = path.removeprefix("/static/")
            if name not in {"base.css", "dashboard.css", "table.css", "desk.js"}:
                return reply("404 Not Found")
            asset = root / "static" / name
            if not asset.is_file():
                return reply("404 Not Found")
            return reply("200 OK", asset.read_text(encoding="utf-8"), mime="text/javascript" if name.endswith(".js") else "text/css")

        data = {}
        if method == "POST":
            size = int(env.get("CONTENT_LENGTH") or 0)
            if not 0 <= size <= 4096:
                return reply("413 Payload Too Large")
            data = {k: v[0] for k, v in parse_qs(env["wsgi.input"].read(size).decode()).items()}
        if path == "/login" and method == "GET":
            return page("Sign in", render(root, "login"), "login")
        if path == "/login" and method == "POST":
            account = data.get("account", "")
            if account not in ACCOUNTS or not hmac.compare_digest(data.get("password", "").encode(), ACCOUNTS[account][0].encode()):
                return reply("403 Forbidden")
            fresh = secrets.token_hex(24)
            sessions[fresh] = (account, secrets.token_hex(24))
            return redirect("/", [("Set-Cookie", f"desk={fresh}; HttpOnly; SameSite=Strict; Path=/")])
        if not user:
            return redirect("/login")
        if method == "POST" or path == "/new":
            if user != "buyer":
                return reply("403 Forbidden")
        with closing(sqlite3.connect(db)) as con, con:
            if method == "POST":
                if not hmac.compare_digest(csrf.encode(), data.get("csrf", "").encode()):
                    return reply("403 Forbidden")
                if path == "/orders":
                    item = data.get("item", "").strip()
                    units = data.get("units", "")
                    if not item or len(item) > 80 or not units.isascii() or not units.isdigit() or len(units) > 4 or int(units) < 1:
                        return reply("400 Bad Request", "Enter an item and 1–9999 units.")
                    con.execute("INSERT INTO orders(item,units,state) VALUES (?,?,'Open')", (item, int(units)))
                    return redirect("/orders")
                if path == "/receive":
                    cur = con.execute("UPDATE orders SET state='Received' WHERE id=? AND state='Open'", (data.get("id"),))
                    return redirect("/orders") if cur.rowcount else reply("409 Conflict")
            elif method == "GET" and path == "/":
                counts = dict(con.execute("SELECT state,count(*) FROM orders GROUP BY state"))
                opened, received = counts.get("Open", 0), counts.get("Received", 0)
                total = opened + received
                units = con.execute("SELECT COALESCE(sum(units),0) FROM orders").fetchone()[0]
                body = render(root, "dashboard", total=total, opened=opened, received=received, units=units)
                return page("Dashboard", body, "dashboard", "dashboard")
            elif method == "GET" and path == "/new":
                return page("New order", render(root, "new", csrf=csrf), "new")
            elif method == "GET" and path == "/orders":
                query = {k: v[0] for k, v in parse_qs(env.get("QUERY_STRING", "")).items()}
                term = query.get("q", "")[:80]
                state = query.get("state", "")
                sort = query.get("sort", "newest")
                order = {"item": "item, id", "units": "units DESC, id", "newest": "id DESC"}.get(sort, "id DESC")
                where = " WHERE instr(lower(item),lower(?))>0 AND (?='' OR state=?)"
                args = (term, state, state)
                count = con.execute("SELECT count(*) FROM orders" + where, args).fetchone()[0]
                pages = max(1, math.ceil(count / PAGE_SIZE))
                raw = query.get("page", "1")
                number = min(max(1, int(raw)), pages) if raw.isascii() and raw.isdigit() and len(raw) < 8 else 1
                rows = []
                for key, item, qty, status in con.execute("SELECT * FROM orders" + where + " ORDER BY " + order + " LIMIT ? OFFSET ?", (*args, PAGE_SIZE, (number-1)*PAGE_SIZE)):
                    action = ""
                    if user == "buyer" and status == "Open":
                        action = render(root, "receive", key=key, csrf=csrf)
                    rows.append(f'<tr><th scope="row">PO-{key:03}</th><td>{escape(item)}</td><td>{qty}</td><td><span class="status">{status}</span></td><td>{action}</td></tr>')
                links = []
                for n, label in [(number-1, "Previous"), (number+1, "Next")]:
                    if 1 <= n <= pages:
                        target = escape(urlencode(dict(q=term, state=state, sort=sort, page=n)))
                        links.append(f'<a href="/orders?{target}">{label}</a>')
                def options(pairs, current):
                    return "".join(f'<option value="{v}"' + (' selected' if v == current else '') + f'>{label}</option>' for v,label in pairs)
                body = render(root, "orders", q=escape(term, quote=True), states=options([("", "All states"), ("Open", "Open"), ("Received", "Received")], state),
                              sorts=options([("newest","Newest first"), ("item","Item A–Z"), ("units","Most units")], sort),
                              rows="".join(rows) or '<tr><td colspan="5">No matching orders</td></tr>',
                              number=number, pages=pages, links=" ".join(links))
                return page("Orders", body, "orders", "table")
        return reply("404 Not Found")
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True)
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    with make_server("127.0.0.1", args.port, application(args.database)) as server:
        print(f"Order desk on http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
