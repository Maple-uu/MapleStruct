"""Every write of the exported application. Each operation re-checks, on the server, what the signed-in account may
see (the role-scoped view) and may change (editRoles, workflow step roles); hiding a button is never the check."""
import datetime as dt
import json
import math
from business import access, blocks, clean, graph, may_act, may_edit, predecessors, workbook

COST_TYPES = ("provider-reported", "calculated", "estimated", "subscription", "local-infra")
USAGE_SOURCES = ("provider-api", "meter", "manual", "simulated")
CONNECTION = ("notConnected", "simulated", "connected", "error", "unknown")


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


AUTO = ("parallel", "merge", "end")  # routing and end steps: no one has to "do" them


def _complete(state, outs, info, node, to):
    """Finish an active step; returns the steps it led to. A merge step waits until every incoming branch arrived."""
    nxt = outs[node]
    if info[node]["kind"] == "parallel" or len(nxt) <= 1:
        targets = list(nxt)
    elif to in nxt:
        targets = [to]
    else:
        raise ValueError("Choose one of the connected next steps.")
    state["active"].remove(node)
    for t in targets:
        if info[t]["kind"] == "merge":
            got = set(state["arrived"].get(t, [])) | {node}
            state["arrived"][t] = sorted(got)
            if not set(predecessors(outs, t)) <= got:
                continue
            state["arrived"].pop(t)
        if t not in state["active"]:
            state["active"].append(t)
    return targets


def workflow(db, block, account, op, values):
    p = block["props"]
    start, outs, info = graph(p.get("edges", []), p.get("nodes", []))
    events = []
    if op == "wf-start":
        if not may_act(info[start], account):
            raise PermissionError("Your role cannot start this workflow.")
        title = str(values.get("title", "")).strip()[:120]
        if not title:
            raise ValueError("Name the new item.")
        state = {"title": title, "status": "running", "active": [start], "arrived": {}, "by": account["name"], "at": now()}
        events.append({"at": state["at"], "by": account["name"], "node": start, "action": "start"})
        if info[start]["kind"] == "start" and len(outs[start]) <= 1:  # starting an item is doing its start step
            events[-1]["to"] = _complete(state, outs, info, start, None)
        rid = db.execute("INSERT INTO wf_runs(block,state) VALUES(?,?)", (block["id"], "{}")).lastrowid
    else:
        rid, node = values.get("run"), values.get("node")
        row = db.execute("SELECT state FROM wf_runs WHERE id=? AND block=?", (rid, block["id"])).fetchone() if isinstance(rid, int) else None
        if not row:
            raise ValueError("Unknown workflow item.")
        state = json.loads(row[0])
        if state["status"] != "running" or node not in state["active"]:
            raise ValueError("This step is not waiting for action.")
        step = info[node]
        if not may_act(step, account):
            raise PermissionError("Your role cannot complete this step.")
        action = values.get("decision") if values.get("decision") in ("approve", "reject") else "complete"
        if step["kind"] == "agent":
            action = "manual-complete"  # no Agent connector runs here: a person records the result (clearly labelled)
        targets = _complete(state, outs, info, node, values.get("to"))
        events.append({"at": now(), "by": account["name"], "node": node, "action": action, "to": targets,
                       "note": str(values.get("note", ""))[:300]})
    for _ in range(len(outs) * 2):  # routing steps pass on by themselves
        auto = next((n for n in state["active"] if info[n]["kind"] in AUTO), None)
        if not auto:
            break
        events.append({"at": now(), "by": "system", "node": auto, "action": "finish" if info[auto]["kind"] == "end" else "route",
                       "to": _complete(state, outs, info, auto, None)})
    if not state["active"]:
        state["status"] = "done"
    db.execute("UPDATE wf_runs SET state=? WHERE id=?", (json.dumps(state, ensure_ascii=False), rid))
    for e in events:
        db.execute("INSERT INTO wf_events(run,body) VALUES(?,?)", (rid, json.dumps(e, ensure_ascii=False)))


def mutate(db, doc, account, state, payload, handlers, upload=None):
    view = state["site"]
    block = next((b for b in blocks(view) if b["id"]==payload.get("block")),None)
    if not block:
        raise PermissionError("Component unavailable.")
    p, typ, op = block["props"], block["type"], payload.get("op")
    values = payload.get("values", {})
    if not isinstance(values,dict):
        raise ValueError("Expected field values.")
    if typ == "workflow" and op in ("wf-start", "wf-step"):
        # the design copy, not the account's view, holds every step's roles
        design = next(b for b in blocks(doc) if b["id"] == block["id"])
        return workflow(db, design, account, op, values)
    src = p.get("target") if typ=="form" else p.get("source")
    table = doc["data"]["tables"].get(src,{})
    if op=="action":
        key = payload.get("handler")
        keys = {block["id"]} if typ in ("button","form") else {a["_handler"] for a in p.get("actions",[])}
        if typ=="table" and p.get("batchLabel"):
            keys.add(block["id"]+".batch")
            ids = {row["_record"] for row in view["data"]["tables"].get(src,{}).get("rows",[])}
            selected = values.get("records",[])
            if not selected or not isinstance(selected,list) or any(i not in ids for i in selected):
                raise PermissionError("Selection unavailable.")
        if key not in keys or key not in handlers:
            raise PermissionError("Action unavailable.")
        handlers[key](db,dict(account),values)
        return
    if not may_edit(p, account):
        raise PermissionError("Your role can view but not change this data.")
    if not table or p.get("_readOnly"):
        raise PermissionError("Data source is read-only or unavailable.")
    cols,owners,denied = access(doc,view,account)
    schema = {c["key"]:c for c in table["columns"]}
    fields = {}
    if typ=="form" and op=="insert":
        fields = {f["id"]:f for f in p.get("fields",[])}
        keys = fields.keys() & schema.keys()
    elif typ=="table" and p.get("editable") and op in ("update","delete","import"):
        keys = set(c["key"] for c in p.get("columns",[])) if p.get("columns") else set(schema)
        keys &= cols.get(src,set())
    elif typ=="tasks" and op=="update":
        keys = {"done"}
    else:
        raise PermissionError("Operation unavailable.")
    keys -= denied.get(src,set())
    owner = owners.get(src,set())
    if op in ("update","delete"):
        rid = payload.get("record")
        if not isinstance(rid,int):
            raise ValueError("Record ID required.")
        saved = db.execute("SELECT body FROM records WHERE src=? AND id=?",(src,rid)).fetchone()
        if not saved:
            raise ValueError("Record unavailable.")
        before = json.loads(saved[0])
        if any(before.get(k)!=account["name"] for k in owner):
            raise PermissionError("Record unavailable.")
        if op=="delete":
            db.execute("DELETE FROM records WHERE id=?",(rid,))
            return
    items = workbook(upload,[schema[k] for k in keys],payload.get("name","")) if op=="import" else [values]
    for item in items:
        if set(item)-keys:
            raise PermissionError("Field unavailable.")
        row = {k:clean(v,schema[k]) for k,v in item.items()}
        for k in owner:
            if k in row and row[k] not in ("",account["name"]):
                raise PermissionError("Record owner cannot be changed.")
            row[k] = account["name"]
        for k,f in fields.items():
            v = row.get(k)
            if f.get("required") and (v is None or v=="" or v is False):
                raise ValueError("Required: "+f.get("label",k))
            if v not in ("",None) and f.get("type")=="number":
                n = float(v)
                if not math.isfinite(n) or n<f.get("min", -math.inf) or n>f.get("max",math.inf):
                    raise ValueError("Value out of range: "+k)
            if v and f.get("type") in ("select","radio"):
                options = f.get("options",[])
                if f.get("optionsSource"):
                    options = [r.get(f.get("valueKey","name")) for r in view["data"]["tables"].get(f["optionsSource"],{}).get("rows",[])
                               if not f.get("filterKey") or str(r.get(f["filterKey"])).lower()==str(f.get("filterValue","")).lower()]
                if v not in options:
                    raise ValueError("Invalid option: "+k)
        for k,v in row.items():
            if schema[k].get("type")=="status" and v and v not in {s["key"] for s in table.get("statuses",[])}:
                raise ValueError("Invalid status.")
        if op=="update":
            db.execute("UPDATE records SET body=? WHERE id=?",(json.dumps(before|row),rid))
        else:
            for k,c in schema.items():
                if k not in row and c.get("type")=="date":
                    row[k] = dt.date.today().isoformat()
                if k not in row and c.get("type")=="status" and table.get("statuses"):
                    row[k] = table["statuses"][0]["key"]
            cur = db.execute("INSERT INTO records(src,body) VALUES(?,?)",(src,json.dumps(row)))
            if "id" in schema and not row.get("id"):
                row["id"] = "R-"+str(cur.lastrowid)
                db.execute("UPDATE records SET body=? WHERE id=?",(json.dumps(row),cur.lastrowid))


def _count(event, key):
    v = event.get(key)
    if v is None:
        return ""
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        raise ValueError(key + " must be a whole number ≥ 0 (omit it when the source does not report it).")
    return v


def usage(db, doc, event):
    """Store one Usage / Cost record. Unknown values stay empty (shown as Unknown), never 0.

    cost_type says what the number is: provider-reported (the bill), calculated (measured usage × a stated price),
    estimated, subscription, local-infra (hardware, power, servers). source says where it came from; simulated
    records come only from the built-in simulator and are labelled as such everywhere.
    """
    table = doc["data"]["tables"].get("usage",{})
    have = {c["key"] for c in table.get("columns",[])}
    if not {"name","run_id"} <= have:
        raise ValueError("Add the Agent usage and cost module before importing events.")
    agent, run = event.get("agent"), event.get("run_id")
    if not all(isinstance(s,str) and 0<len(s.strip())<=120 for s in (agent,run)):
        raise ValueError("agent and run_id required.")
    source = event.get("source", "manual")
    if source not in USAGE_SOURCES:
        raise ValueError("source: one of " + ", ".join(USAGE_SOURCES))
    cost = event.get("cost")
    row = {"name": agent, "run_id": run, "tokens": _count(event, "tokens"), "inputTokens": _count(event, "input_tokens"),
           "outputTokens": _count(event, "output_tokens"), "durationMs": _count(event, "duration_ms"),
           "model": str(event.get("model", ""))[:120], "status": str(event.get("status", ""))[:40],
           "source": source, "observedAt": str(event.get("observed_at") or now())[:40], "basis": str(event.get("basis", ""))[:300]}
    if row["tokens"] == "" and row["inputTokens"] != "" and row["outputTokens"] != "":
        row["tokens"] = row["inputTokens"] + row["outputTokens"]
    if cost is None:
        row.update(cost="", currency="", costType="")
    else:
        cost = clean(cost, {"key": "cost", "type": "number"})
        if cost == "" or cost < 0:
            raise ValueError("cost must be a number ≥ 0 (omit it when unknown).")
        currency, kind = event.get("currency"), event.get("cost_type")
        if not (isinstance(currency, str) and len(currency) == 3 and currency.isascii() and currency.isalpha()):
            raise ValueError("A cost needs a three-letter currency.")
        if kind not in COST_TYPES:
            raise ValueError("cost_type: one of " + ", ".join(COST_TYPES))
        if kind == "calculated" and not row["basis"]:
            raise ValueError("A calculated cost needs its basis (usage × price, with the price source).")
        row.update(cost=cost, currency=currency.upper(), costType=kind)
    if db.execute("SELECT 1 FROM sources WHERE src='usage'").fetchone():
        raise ValueError("This deployment reads costs from the linked database.")
    if row["currency"]:  # totals are summed per deployment, so one currency keeps them meaningful
        stored = db.execute("SELECT value FROM settings WHERE key='currency'").fetchone()
        if stored and stored[0] != row["currency"]:
            raise ValueError("Mixed currencies require separate reporting.")
        db.execute("INSERT OR IGNORE INTO settings VALUES('currency',?)", (row["currency"],))
    body = json.dumps({k: v for k, v in row.items() if k in have}, ensure_ascii=False)
    seen = db.execute("SELECT body FROM runs WHERE agent=? AND run=?",(agent,run)).fetchone()
    if seen:  # a resent event is ignored; different figures for the same run are refused (the receive time does not count)
        def same(text):
            return {k: v for k, v in json.loads(text).items() if k != "observedAt" or event.get("observed_at")}
        if same(seen[0]) != same(body):
            raise ValueError("Conflicting usage record for the same run.")
        return
    db.execute("INSERT INTO runs VALUES(?,?,?)",(agent,run,body))
    db.execute("INSERT INTO records(src,body) VALUES('usage',?)",(body,))


def connection(db, doc, name, status, detail=""):
    """Record a resource's connection status as reported by a connector or by the simulator."""
    table = doc["data"]["tables"].get("resources", {})
    if "connection" not in {c["key"] for c in table.get("columns", [])}:
        raise ValueError("The resource registry has no connection column.")
    if status not in CONNECTION:
        raise ValueError("status: one of " + ", ".join(CONNECTION))
    found = 0
    for rid, body in db.execute("SELECT id,body FROM records WHERE src='resources'").fetchall():
        row = json.loads(body)
        if row.get("name") == name:
            row.update(connection=status, checkedAt=now(), detail=str(detail)[:300])
            keys = {c["key"] for c in table["columns"]}
            db.execute("UPDATE records SET body=? WHERE id=?", (json.dumps({k: v for k, v in row.items() if k in keys}, ensure_ascii=False), rid))
            found += 1
    if not found:
        raise ValueError("No registered resource named " + name)


def simulate(db, doc, agent, runs=3):
    """Deterministic, clearly labelled simulated adapter: it never contacts a model or service."""
    import hashlib
    for i in range(1, runs + 1):
        seed = int(hashlib.sha256(f"{agent}:{i}".encode()).hexdigest()[:8], 16)
        tin, tout = 400 + seed % 1600, 100 + seed % 700
        usage(db, doc, {"agent": agent, "run_id": f"sim-{i}", "source": "simulated", "input_tokens": tin, "output_tokens": tout,
                        "duration_ms": 800 + seed % 4000, "status": "ok", "model": "simulated-model",
                        "cost": round((tin * 0.5 + tout * 1.5) / 1_000_000, 6), "currency": "USD", "cost_type": "estimated",
                        "basis": "Simulator: synthetic tokens × example price 0.5/1.5 USD per million; not a real bill."})
    try:
        connection(db, doc, agent, "simulated", "Simulated adapter")
    except ValueError:
        pass  # the agent need not be registered for simulated usage
