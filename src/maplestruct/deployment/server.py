"""Exported application entry point. Run python app.py --help."""
import argparse
from contextlib import closing
import getpass
import hashlib
import hmac
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import secrets
import sqlite3
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from urllib.parse import unquote

import business as core
import contract
from operations import connection, mutate, simulate, usage
from functions import HANDLERS

PUBLIC = Path(__file__).resolve().parent / "public"
ATTEMPTS = {}
LOCK = threading.Lock()
SETUP = {"code": None}  # one-time code printed by `serve` while no account exists


def hash_password(password,salt):
    return hashlib.pbkdf2_hmac("sha256",password.encode(),salt,450000)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, mime="application/json; charset=utf-8", cookie=None):
        if not isinstance(body,bytes):
            body = json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","same-origin")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if cookie is not None:
            self.send_header("Set-Cookie","ade_session="+cookie+"; HttpOnly; SameSite=Strict; Path=/"+("; Secure" if self.server.origin.startswith("https:") else ""))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def dispatch(self,post):
        origin = self.server.origin
        if self.headers.get("Host")!=urlsplit(origin).netloc:
            return self.reply(403,{"error":"Invalid host."})
        path = urlsplit(self.path).path
        try:
            with closing(core.connect()) as db, db:
                jar = SimpleCookie()
                jar.load(self.headers.get("Cookie",""))
                token = jar["ade_session"].value if "ade_session" in jar else ""
                digest = hashlib.sha256(token.encode()).hexdigest()
                user = db.execute("SELECT a.name,a.role FROM accounts a JOIN sessions s ON s.name=a.name WHERE token=? AND expires>?",(digest,time.time())).fetchone()
                if post:
                    if self.headers.get("X-App-Request")!="1" or self.headers.get("Origin",origin)!=origin:
                        return self.reply(403,{"error":"Invalid request origin."})
                    size = int(self.headers.get("Content-Length","0"))
                    if not 0<=size<=4_500_000:
                        return self.reply(413,{"error":"Request too large."})
                    raw = self.rfile.read(size)
                    body = json.loads(raw) if path!="/api/import" else {}
                    if not isinstance(body,dict):
                        raise ValueError("Expected object.")
                    if path=="/api/login":
                        return self.login(db,body)
                    if path=="/api/setup":
                        return self.first_run(db,body)
                    if not user:
                        return self.reply(401,{"error":"Sign in."})
                    if path=="/api/logout":
                        db.execute("DELETE FROM sessions WHERE token=?",(digest,))
                        db.commit()
                        return self.reply(200,{},cookie="")
                    if path not in ("/api/change","/api/import"):
                        return self.reply(404,{})
                    if path=="/api/import":
                        body = {"block":self.headers.get("X-Block"),"op":"import","revision":self.headers.get("X-Revision"),
                                "name":unquote(self.headers.get("X-File-Name",""))[:200]}
                    db.execute("BEGIN IMMEDIATE")
                    doc = core.design()
                    state = core.snapshot(db,doc,user,HANDLERS)
                    if state["revision"]!=body.get("revision"):
                        return self.reply(409,{"error":"数据已更新，请刷新后重试。"})
                    mutate(db,doc,user,state,body,HANDLERS,raw if path=="/api/import" else None)
                    result = core.snapshot(db,doc,user,HANDLERS)
                    db.commit()
                    return self.reply(200,result)
                if path=="/api/state":
                    if not user:
                        setup = not db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone() and SETUP["code"] is not None
                        return self.reply(401,{"error":"Sign in.","setup":setup,"role":core.roles(core.design())[0]})
                    return self.reply(200,core.snapshot(db,core.design(),user,HANDLERS))
                name = "index.html" if path=="/" else path.lstrip("/")
                if name.startswith("assets/") and not user:
                    return self.reply(401,{})
                file = (PUBLIC/name).resolve()
                if PUBLIC.resolve() not in file.parents or not file.is_file():
                    return self.reply(404,{})
                self.reply(200,file.read_bytes(),mimetypes.guess_type(name)[0] or "application/octet-stream")
        except PermissionError as e:
            self.reply(403,{"error":str(e)})
        except (ValueError,TypeError,KeyError,IndexError) as e:
            self.reply(400,{"error":str(e)})
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception as e:
            print(type(e).__name__,file=sys.stderr)
            self.reply(500,{"error":"Service or data source unavailable."})

    def throttled(self):
        """Sign-in and first-run setup share one limit: 15 attempts a minute per address."""
        ip = self.client_address[0]
        with LOCK:
            recent = [t for t in ATTEMPTS.get(ip,[]) if t>time.time()-60]
            if len(recent)>=15:
                return True
            ATTEMPTS[ip] = recent+[time.time()]
        return False

    def login(self,db,body):
        if self.throttled():
            return self.reply(429,{"error":"稍后再试。"})
        row = db.execute("SELECT * FROM accounts WHERE name=?",(body.get("name"),)).fetchone()
        pw = body.get("password","")
        if not isinstance(pw,str) or len(pw)>512:
            raise ValueError("Invalid password.")
        hashed = hash_password(pw,row["salt"] if row else bytes(16))
        if not row or not hmac.compare_digest(row["digest"],hashed):
            return self.reply(401,{"error":"账号或密码错误。"})
        return self.session(db,row["name"])

    def session(self,db,name):
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=?",(time.time(),))
        db.execute("INSERT INTO sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),name,time.time()+28800))
        db.commit()
        return self.reply(200,{},cookie=token)

    def first_run(self,db,body):  # not “setup”: BaseRequestHandler.setup() opens the connection
        """First run: whoever holds the one-time code printed on the server console creates the first account, with the
        first designed role (the administrator). Refused as soon as any account exists."""
        if self.throttled():
            return self.reply(429,{"error":"稍后再试。"})
        with LOCK:
            code = SETUP["code"]
            if code is None or db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
                return self.reply(403,{"error":"Setup is closed. Sign in instead."})
            if not hmac.compare_digest(str(body.get("code","")).strip(),code):
                return self.reply(403,{"error":"一次性设置码不正确。请看启动服务的窗口。"})
            name,pw = str(body.get("name","")).strip(),body.get("password","")
            add_account(db,name,core.roles(core.design())[0],pw)
            SETUP["code"] = None
        return self.session(db,name)


def add_account(db,name,role,pw):
    roles = core.roles(core.design())
    if role not in roles or not name or len(name)>100:
        raise ValueError("Valid roles: "+", ".join(roles))
    if not isinstance(pw,str) or not 12<=len(pw)<=512:
        raise ValueError("Use a password of 12–512 characters.")
    if db.execute("SELECT 1 FROM accounts WHERE name=?",(name,)).fetchone():
        raise ValueError("Account exists.")
    salt = secrets.token_bytes(16)
    db.execute("INSERT INTO accounts VALUES(?,?,?,?)",(name,role,salt,hash_password(pw,salt)))
    db.commit()


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd",required=True)
    user = sub.add_parser("user",help="Create an account with a designed role")
    user.add_argument("name")
    user.add_argument("--role",required=True)
    user.add_argument("--password-stdin",action="store_true")
    link = sub.add_parser("link-sqlite",help="Bind a designed table to a read-only database table or view")
    for field in ("source","database","relation"):
        link.add_argument(field)
    sub.add_parser("usage-event",help="Read one usage / cost record from stdin as JSON (see AI_HANDOFF.md)")
    sim = sub.add_parser("simulate-usage",help="Add clearly labelled SIMULATED usage records (no model or service is contacted)")
    sim.add_argument("agent")
    sim.add_argument("--runs",type=int,default=3)
    status = sub.add_parser("agent-status",help="Record a registered resource's connection status, as reported by its connector")
    status.add_argument("name")
    status.add_argument("status",choices=["notConnected","simulated","connected","error","unknown"])
    status.add_argument("--detail",default="")
    sub.add_parser("check",help="Show what each designed component can do and what is still missing")
    serve = sub.add_parser("serve")
    serve.add_argument("--port",type=int,default=8000)
    serve.add_argument("--origin",help="Public HTTPS origin behind a reverse proxy")
    serve.add_argument("--strict",action="store_true",help="Refuse to start while any designed action lacks its handler")
    args = parser.parse_args()
    args.strict = getattr(args,"strict",False)
    doc = core.design()
    with closing(core.connect()) as db, db:
        core.seed(db,doc)
        if args.cmd=="user":
            pw = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else getpass.getpass("Password: ")
            add_account(db,args.name.strip(),args.role,pw)
            return
        if args.cmd=="simulate-usage":
            db.execute("BEGIN IMMEDIATE")
            simulate(db,doc,args.agent,max(1,min(args.runs,50)))
            print("Added simulated usage records (source: simulated). They are not real costs.")
            return
        if args.cmd=="agent-status":
            db.execute("BEGIN IMMEDIATE")
            connection(db,doc,args.name,args.status,args.detail)
            return
        if args.cmd=="link-sqlite":
            table = doc["data"]["tables"].get(args.source)
            if not table:
                raise ValueError("Unknown designed table.")
            path = Path(args.database).resolve(strict=True)
            if path==(core.PRIVATE/"application.sqlite3").resolve():
                raise ValueError("Use a separate business database.")
            db.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?)",(args.source,str(path),args.relation))
            core.read_rows(db,args.source,table)
            return
        if args.cmd=="usage-event":
            db.execute("BEGIN IMMEDIATE")
            usage(db,doc,json.load(sys.stdin))
            return
        if args.cmd=="check":
            rep = contract.report(doc)
            for item in rep["components"]:
                if item["status"]!="implemented" or item["integrations"]:
                    why = "; ".join(r["reason"] for r in item["reasons"] if r["status"]!="implemented") or "; ".join(i["todo"] for i in item["integrations"])
                    print(f"[{item['status']}] {item['type']} {item['id']} {item['title'] or item['name']}: {why}")
            print("Components:",", ".join(f"{k} {v}" for k,v in rep["counts"].items()))
        accounts = db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
    missing = [r for r in core.requirements(doc) if not callable(HANDLERS.get(r["id"]))]
    if missing and (args.cmd=="check" or args.strict):
        raise ValueError("Implement these components in functions.py before deployment (see AI_HANDOFF.md):\n"+json.dumps(missing,ensure_ascii=False,indent=2))
    if missing:
        print(f"Warning: {len(missing)} designed actions are not implemented yet; they are marked 未实现 in the application. "
              "Run python app.py check for details.",file=sys.stderr,flush=True)
    if args.cmd=="serve":
        if args.origin and (urlsplit(args.origin).scheme!="https" or not urlsplit(args.origin).hostname or args.origin!="https://"+urlsplit(args.origin).netloc):
            raise ValueError("Use the HTTPS origin of the deployment proxy.")
        with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
            server.origin = args.origin or f"http://127.0.0.1:{server.server_port}"
            print(server.origin,flush=True)
            if not accounts:
                SETUP["code"] = secrets.token_hex(4)
                print(f"First run: open the address above and create the administrator account with this one-time code: {SETUP['code']}",flush=True)
            server.serve_forever()
    else:
        print("Application contracts ready.")


if __name__=="__main__":
    try:
        main()
    except (ValueError,sqlite3.Error,OSError) as exc:
        sys.exit(str(exc))

