"""Role-scoped operations for the exported application."""
import copy
import datetime as dt
import hashlib
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

if __package__:  # the builder imports this as maplestruct.deployment; the exported application keeps the files side by side
    from . import tabular
else:
    import tabular

PRIVATE = Path(__file__).resolve().parent / "private"


def design():
    return json.loads((PRIVATE / "design.json").read_text(encoding="utf8"))


def connect():
    db = sqlite3.connect(PRIVATE / "application.sqlite3", timeout=8)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS accounts(name TEXT PRIMARY KEY,role TEXT NOT NULL,salt BLOB NOT NULL,digest BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,name TEXT NOT NULL,expires REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,src TEXT NOT NULL,body TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS source_idx ON records(src);
    CREATE TABLE IF NOT EXISTS sources(src TEXT PRIMARY KEY,path TEXT NOT NULL,relation TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS runs(agent TEXT,run TEXT,body TEXT NOT NULL,PRIMARY KEY(agent,run));
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS wf_runs(id INTEGER PRIMARY KEY,block TEXT NOT NULL,state TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS wf_events(id INTEGER PRIMARY KEY,run INTEGER NOT NULL,body TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS wf_block ON wf_runs(block);
    """)
    return db


def roles(doc):
    """Designed role IDs; the first is the administrator created at first run."""
    return [r["id"] for r in doc.get("roles", [])] or ["member"]


def seed(db, doc):
    """Load the rows a designer marked as initial data (data.tables.*.origin.seed) once, into empty tables only."""
    for src, table in doc["data"]["tables"].items():
        if not (table.get("origin") or {}).get("seed") or db.execute("SELECT 1 FROM settings WHERE key=?", ("seeded:" + src,)).fetchone():
            continue
        if not db.execute("SELECT 1 FROM records WHERE src=? LIMIT 1", (src,)).fetchone():
            keys = {c["key"] for c in table["columns"]}
            for row in table.get("rows", []):
                db.execute("INSERT INTO records(src,body) VALUES(?,?)", (src, json.dumps({k: v for k, v in row.items() if k in keys})))
        db.execute("INSERT INTO settings VALUES(?,?)", ("seeded:" + src, dt.datetime.now().isoformat(timespec="seconds")))
    db.commit()


NODE_KINDS = ("task", "human", "agent", "approval", "condition", "parallel", "merge", "start", "end")
MAX_OUT = {"parallel": 6, "condition": 4}


def graph(edges, declared=()):
    """Validate a workflow and return (start, outs, info).

    outs[name] = [destination, ...] in design order; info[name] = the declared node (kind, assignee, roles …) or {"name"}.
    Rules shared with the renderer: one start, no cycles, every step reachable, at most two exits for an ordinary
    step (a two-way choice), up to four for a condition and six for a parallel split; an end step has no exit.
    """
    info, outs, labels, incoming = {}, {}, {}, {}
    for n in declared or []:
        name = str(n.get("name", "")).strip()
        if not name or name in info:
            raise ValueError("Each workflow step needs a unique name.")
        info[name] = n
    for name in info:
        outs[name], incoming[name] = [], 0
    for e in edges:
        a, b = (str(e.get(k, "")).strip() for k in ("from", "to"))
        if not a or not b or a == b:
            raise ValueError("Each connection joins two different named steps.")
        for x in (a, b):
            outs.setdefault(x, [])
            incoming.setdefault(x, 0)
            info.setdefault(x, {"name": x})
        if b in outs[a]:
            raise ValueError(f"Duplicate connection {a} → {b}.")
        outs[a].append(b)
        labels[(a, b)] = str(e.get("label", "")).strip()
        incoming[b] += 1
    if not outs:
        raise ValueError("Add at least one workflow step.")
    for name, nxt in outs.items():
        kind = info[name].get("kind") or "task"
        if len(nxt) > MAX_OUT.get(kind, 2):
            raise ValueError(f"Step {name}: at most {MAX_OUT.get(kind, 2)} exits.")
        if kind in ("condition", "parallel") and len(nxt) < 2:
            raise ValueError(f"Step {name}: a {kind} step needs at least two exits.")
        if kind == "end" and nxt:
            raise ValueError(f"Step {name}: an end step has no exit.")
        if kind == "start" and incoming[name]:
            raise ValueError(f"Step {name}: nothing may lead into the start step.")
        if kind == "merge" and incoming[name] < 2:
            raise ValueError(f"Step {name}: a merge step joins at least two branches.")
    starts = [n for n in outs if not incoming[n]]
    if len(starts) != 1:
        raise ValueError("A workflow needs exactly one start step.")
    done = set()

    def visit(node, path):
        if node in path:
            raise ValueError("Workflow contains a cycle.")
        if node not in done:
            for nxt in outs[node]:
                visit(nxt, path | {node})
            done.add(node)
    start = starts[0]
    visit(start, frozenset())
    if done != set(outs):
        raise ValueError("Disconnected workflow.")
    for name in info:
        info[name] = dict(info[name], kind=info[name].get("kind") or "task", label={b: labels[(name, b)] for b in outs[name]})
    return start, outs, info


def predecessors(outs, name):
    return [a for a, nxt in outs.items() if name in nxt]


def may_act(node, account):
    """Workflow permission: a step with roles may only be completed or decided by those roles (checked by the server)."""
    roles = node.get("roles") or []
    return not roles or account["role"] in roles


def may_edit(props, account):
    """Data permission: editRoles limits who may add, change, delete or import through a component (empty = anyone who
    can see it). Visibility (roles) is checked separately."""
    roles = props.get("editRoles") or []
    return not roles or account["role"] in roles


def blocks(doc):
    for page in doc["pages"]:
        for sec in page["sections"]:
            yield from sec["blocks"]


def requirements(doc, strict=True):
    """Business actions the user's AI must implement in functions.py (keyed by stable component ID). With strict, an
    invalid workflow raises, so `app.py check` refuses to deploy it."""
    result = []
    for b in blocks(doc):
        p, typ, bid = b["props"], b["type"], b["id"]
        def need(key, reason):
            result.append({"id": key, "component": typ, "name": b.get("name"), "requirement": reason})
        if typ == "button" and not p.get("link"):
            need(bid, p.get("message") or p.get("label"))
        if typ == "header":
            for i, a in enumerate(p.get("actions", [])):
                if not a.get("link"):
                    need(f"{bid}.{i}", a.get("message") or a.get("label"))
        if typ == "table" and p.get("batchLabel"):
            need(bid + ".batch", p.get("batchMessage") or p["batchLabel"])
        if typ == "form":
            keys = {c["key"] for c in doc["data"]["tables"].get(p.get("target"), {}).get("columns", [])}
            if not keys or any(f["id"] not in keys or f.get("type") == "file" for f in p.get("fields", [])):
                need(bid, "Implement the declared form fields and destination; attachment fields require file storage.")
        if typ in ("summary","list"):
            need(bid, "Return items from the approved data source and authenticated account.")
        if typ == "kpi" and not p.get("source"):
            need(bid, "Return a measured KPI or bind source/aggregate/metric in the designer.")
        if typ == "workflow" and strict:
            graph(p.get("edges", []), p.get("nodes", []))
    return result


def allowed(obj, account):
    return not obj.get("roles") or account["role"] in obj["roles"]


def visible(doc, account):
    view = copy.deepcopy(doc)
    view["roles"] = [r for r in view.get("roles", []) if r["id"] == account["role"]]
    for r in view["roles"]:
        r["user"] = account["name"]
    view["notifications"] = []
    view["user"] = account["name"]
    view["pages"] = [p for p in view["pages"] if allowed(p, account)]
    for p in view["pages"]:
        p["sections"] = [s for s in p["sections"] if allowed(s, account)]
        for s in p["sections"]:
            s["blocks"] = [b for b in s["blocks"] if allowed(b, account)]
            s["decos"] = [d for d in s.get("decos", []) if allowed(d, account)]
            for b in s["blocks"]:
                props = b["props"]
                if b["type"] == "table" and props.get("columns") and not any(allowed(c,account) for c in props["columns"]):
                    props["source"] = ""
                for i,a in enumerate(props.get("actions", [])):
                    a["_handler"] = f"{b['id']}.{i}"
                for attr in ("actions", "fields", "columns"):
                    if attr in props:
                        props[attr] = [v for v in props[attr] if allowed(v,account)]
    pages = [p["id"] for p in view["pages"]]
    home = (view["roles"] or [{}])[0].get("home", view.get("home"))
    view["home"] = home if home in pages else next(iter(pages), "")
    return view


def access(doc, view, account):
    cols, owners, denied = {}, {}, {}
    for b in blocks(doc):
        p = b["props"]
        for c in p.get("columns", []):
            if not allowed(c,account):
                denied.setdefault(p.get("source"), set()).update([c["key"], c.get("sub")])
        for f in p.get("fields", []):
            if not allowed(f,account):
                denied.setdefault(p.get("target"), set()).add(f["id"])
    for b in blocks(view):
        p, typ = b["props"], b["type"]
        src = p.get("source")
        if src in doc["data"]["tables"]:
            keys = {c["key"] for c in doc["data"]["tables"][src]["columns"]}
            if typ == "table" and p.get("columns"):
                keys = {v for c in p["columns"] for v in (c["key"], c.get("sub"))}
            if typ in ("chart","kpi"):  # a figure gets the columns it computes from, its filter included
                keys = {p.get(k) for k in ("x","y","by","target","metric","filterKey")} - {None, ""}
            if p.get("ownRows"):
                owners.setdefault(src,set()).add(p["ownRows"])
                keys.add(p["ownRows"])
            cols.setdefault(src,set()).update(keys)
        for f in p.get("fields", []):
            if f.get("optionsSource"):
                cols.setdefault(f["optionsSource"],set()).update([f.get("valueKey") or "name", f.get("filterKey")])
    return {k:v-denied.get(k,set()) for k,v in cols.items()}, owners, denied


def quote(name):
    return '"' + name.replace('"','""') + '"'


def read_rows(db, src, table):
    link = db.execute("SELECT path,relation FROM sources WHERE src=?", (src,)).fetchone()
    if link:
        with closing(sqlite3.connect(Path(link["path"]).as_uri()+"?mode=ro", uri=True)) as ext:
            fields = [c["key"] for c in table["columns"]]
            actual = {r[1] for r in ext.execute("PRAGMA table_info("+quote(link["relation"])+")")}
            if not set(fields) <= actual:
                raise ValueError("Connected database columns do not match " + src)
            sql = "SELECT " + ",".join(map(quote,fields)) + " FROM " + quote(link["relation"]) + " LIMIT 10001"
            rows = [(None,dict(zip(fields,r))) for r in ext.execute(sql)]
            if len(rows)>10000:
                raise ValueError("Use a database view with at most 10000 rows.")
            return rows
    return [(r["id"],json.loads(r["body"])) for r in db.execute("SELECT id,body FROM records WHERE src=? ORDER BY id",(src,))]


def snapshot(db, doc, account, handlers):
    view = visible(doc, account)
    cols, owners, _ = access(doc,view,account)
    tables = {}
    for src, keys in cols.items():
        if src not in doc["data"]["tables"]:
            continue
        table = doc["data"]["tables"][src]
        rows = [{**{k:v for k,v in row.items() if k in keys}, "_record":rid} for rid,row in read_rows(db,src,table)
                if all(row.get(k)==account["name"] for k in owners.get(src,()))]
        tables[src] = {**table, "columns":[c for c in table["columns"] if c["key"] in keys], "rows":rows}
    view["data"]["tables"] = tables
    view["data"]["today"] = dt.date.today().isoformat()
    # Designed actions without a handler stay visible but are marked, and fixed design numbers are not shown as data.
    missing = {r["id"]: r["requirement"] or "" for r in requirements(doc, strict=False) if not callable(handlers.get(r["id"]))}
    for b in blocks(view):
        p = b["props"]
        if b["id"] in missing:
            p["_missing"] = missing[b["id"]] or "Not implemented"
        for a in p.get("actions", []):
            if a.get("_handler") in missing:
                a["_missing"] = missing[a["_handler"]] or "Not implemented"
        if b["type"]=="workflow":
            start, outs, info = graph(p.get("edges", []), p.get("nodes", []))
            p["_runs"] = runs(db, b["id"])
            p["_can"] = sorted(n for n in outs if may_act(info[n], account))
            p["_canStart"] = may_act(info[start], account)
            # the account sees only its own role entry; a step still says whose turn it is (“waiting for Manager”)
            named = {r for n in p.get("nodes", []) for r in n.get("roles") or []}
            p["_roleNames"] = {r["id"]: r.get("name", r["id"]) for r in doc.get("roles", []) if r["id"] in named}
        if b["type"]=="kpi" and not p.get("source") and b["id"] in handlers:
            p["value"] = str(handlers[b["id"]](db,dict(account),{}))
        if b["type"] in ("summary","list") and b["id"] in handlers:
            p["items"] = handlers[b["id"]](db,dict(account),{})
        if b["type"]=="form" and b["id"] in handlers:
            p["_handler"] = b["id"]
        src = p.get("target") if b["type"]=="form" else p.get("source")
        if src=="usage" or (src and db.execute("SELECT 1 FROM sources WHERE src=?",(src,)).fetchone()):
            p["_readOnly"] = "source"  # usage records and linked databases are not edited here
        elif not may_edit(p, account):
            p["_readOnly"] = "role"    # this account type may read but not change the data
    rev = hashlib.sha256(json.dumps(view,ensure_ascii=False).encode()).hexdigest()
    return {"site":view,"role":account["role"],"revision":rev}


def runs(db, block, limit=20):
    out = []
    for rid, state in db.execute("SELECT id,state FROM wf_runs WHERE block=? ORDER BY id DESC LIMIT ?", (block, limit)):
        item = json.loads(state)
        item["id"] = rid
        item["history"] = [json.loads(e[0]) for e in db.execute("SELECT body FROM wf_events WHERE run=? ORDER BY id DESC LIMIT 12", (rid,))]
        out.append(item)
    return out


def clean(value, column):
    if value is None or value=="":
        return ""
    kind = column.get("type","text")
    if kind=="number":
        number = float(value)
        if isinstance(value,bool) or not math.isfinite(number):
            raise ValueError("Invalid number: "+column["key"])
        return number
    if kind=="bool":
        if str(value).lower() not in ("true","false","0","1"):
            raise ValueError("Invalid boolean: "+column["key"])
        return str(value).lower() in ("true","1")
    if kind=="date":
        return dt.date.fromisoformat(str(value)[:10]).isoformat()
    if not isinstance(value,(str,int,float,bool,dt.date,dt.time)) or len(str(value))>1000:
        raise ValueError("Invalid field: "+column["key"])
    return str(value)


def workbook(raw, columns, name="", sheet=None):
    """Records from an uploaded CSV or .xlsx: the first row names designed fields (by label or ID); other columns are
    reported, not silently dropped. Values are converted to the designed column types; any bad cell rejects the file."""
    parsed = tabular.read(raw, name, sheet)
    names = {c["key"]: c["key"] for c in columns}
    names.update({str(c.get("label") or c["key"]).strip(): c["key"] for c in columns})
    mapping = {h: names.get(h.strip()) for h in parsed["header"]}
    unknown = [h for h, k in mapping.items() if not k]
    if unknown:
        raise ValueError("Unknown columns in the first row: " + ", ".join(unknown[:5]) + ". Use the designed field names.")
    records, problems = tabular.map_rows(parsed, mapping, columns)
    if problems:
        raise ValueError("; ".join(f"row {p['row']} {p['column']}: {p['error']}" for p in problems[:5]) +
                         (f" (+{len(problems) - 5} more)" if len(problems) > 5 else ""))
    return records

