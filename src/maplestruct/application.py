"""Review, approval and exact file transactions for a design-to-code plan."""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import integration as I


def save(work, state, status, **extra):
    state.update(extra, status=status)
    I.atomic(work/"state.json", I.encoded(state))
    return {"status":status,"plan":state["plan"]}


@contextlib.contextmanager
def target_lock(target):
    key = I.sha(os.path.normcase(str(target)).encode())
    # OS releases the advisory lock on exit, including unexpected process termination.
    with (Path(tempfile.gettempdir())/("maplestruct-design-"+key+".lock")).open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@contextlib.contextmanager
def serialized(work):
    target = Path(I.read(work/"state.json")["target"]).resolve()
    with target_lock(target):
        yield load(work)


def load(work):
    state = I.read(work/"state.json")
    plan = I.read(work/"plan.json")
    I.require(I.sha(I.encoded(plan)) == state["plan"] and I.sha((work/"code.diff").read_bytes()) == state["diff"],
              "reviewed plan/diff changed")
    target = Path(state["target"])
    I.require(target == target.resolve(strict=True), "target was redirected after planning")
    return state, plan, target


def payload(work, entry, side):
    path = I.local(work/side, entry["path"])
    data = path.read_bytes()
    I.require(I.sha(data) == entry[side], "snapshot checksum mismatch: "+entry["path"])
    return data


def verify_design(state, plan):
    mapfile = Path(state["mapfile"])
    m = I.mapping(mapfile)
    case = m["cases"][plan["case"]]
    cfg, _ = I.design(Path(state["session"]), Path(state["package"]), case)
    I.require(I.sha(mapfile.read_bytes()) == plan["mappingSha256"] and cfg == plan["design"],
              "design inputs changed; create a new review")
    return m


def preview(work, dest):
    dest = dest.resolve()
    with serialized(work) as (state, plan, target):
        I.require(state["status"] == "planned", "preview needs a new plan")
        for p in (target,work,Path(state["session"]),Path(state["package"])):
            I.separate(dest, p)
        m = verify_design(state, plan)
        profile = I.read(work/"project-profile.json")
        I.require(I.sha(I.encoded(profile)) == plan["profileSha256"], "profile changed")
        dest.mkdir(parents=True, exist_ok=False)
        after = {e["path"]:payload(work,e,"after") for e in plan["files"]}
        I.require(set(after) <= set(m["previewFiles"]), "unpreviewed design file")
        for name in m["previewFiles"]:
            I.require(Path(name).suffix in (".html",".css",".js"), "preview accepts only reviewed presentation files")
            data = I.local(target,name).read_bytes()
            I.require(I.sha(data) == profile["files"][name], "source changed before preview: "+name)
            copied = I.local(dest,name)
            copied.parent.mkdir(parents=True,exist_ok=True)
            copied.write_bytes(after.get(name,data))
        return save(work,state,"previewed",preview=str(dest))


def digest(state, plan):
    return I.sha(I.encoded([state["target"],state["plan"],state["diff"],state["evidence"],plan["scope"]]))


def review(work, before, after):
    with serialized(work) as (state, plan, target):
        I.require(state["status"] == "previewed", "review needs an isolated preview")
        evidence = {}
        for side, path in [("before",before),("after",after)]:
            data = path.read_bytes()
            I.require(data.startswith(b"\x89PNG\r\n\x1a\n") and len(data)>32, "expected screenshot PNG")
            (work/(side+".png")).write_bytes(data)
            evidence[side] = I.sha(data)
        state["evidence"] = evidence
        token = digest(state,plan)
        return save(work,state,"reviewed",reviewId=token) | {"reviewId":token}


# Reviewed mappings of the training application: Phase 04 (A/B/C, baseline 2407cff) and Phase 05 (baseline 66205e3).
FIXTURE_MAPPINGS = ("examples/order-integration/mapping.json", "examples/order-integration/mapping-05.json",
                    "examples/order-integration/mapping-081.json")  # Phase 08.1 Case F: layout-structure


def synthetic_target(target, state):
    base = Path(tempfile.gettempdir()).resolve()
    valid_path = target == I.FIXTURE or (target.parent.parent == base and
                target.parent.name.startswith("ade-order-fixture-") and target.name == "order-desk")
    return (valid_path and Path(state["mapfile"]) in [I.ROOT/m for m in FIXTURE_MAPPINGS] and
            I.sha(I.local(target,"app.py").read_bytes()) == "3a9cc80255a5b52725f471f777ee0c4bfb0e14fd1a6f08af8877a8ef747b91d7")


def evidence_matches(work,state,plan):
    I.require(all(I.sha((work/(side+".png")).read_bytes()) == state["evidence"][side] for side in ("before","after"))
              and state["reviewId"] == digest(state,plan), "review evidence changed")


def approve(work, synthetic=False):
    with serialized(work) as (state, plan, target):
        I.require(state["status"] == "reviewed", "approval requires before/after screenshots and review")
        verify_design(state,plan)
        evidence_matches(work,state,plan)
        if synthetic:
            I.require(synthetic_target(target,state), "synthetic authority is limited to the order desk fixture")
        else:
            # An unconfirmed design (e.g. the v1 working baseline) may only reach the synthetic fixture.
            I.require(plan["design"]["userConfirmed"] is True,
                      f"design {plan['design']['versionId']} is not user-confirmed; the user must confirm it "
                      "(session annotate --user-confirmed yes) and a new plan must be created before a real target")
            I.require(sys.stdin.isatty(), "real application approval requires the user's interactive terminal")
            print(f"Review {work} for {target}, scope {plan['scope']}.\n{state['reviewId']}",file=sys.stderr)
            I.require(input("Type the review ID to authorize these exact file changes: ").strip() == state["reviewId"],
                      "approval declined")
        approval = {"kind":"synthetic" if synthetic else "interactive-user","userConfirmed":not synthetic,
                    "reviewId":state["reviewId"],"at":datetime.now(timezone.utc).isoformat()}
        return save(work,state,"approved",approval=approval)


def reject(work):
    with serialized(work) as (state, _, target):
        I.require(state["status"] in ("planned","previewed","reviewed","approved"), "already applied; use rollback")
        return save(work,state,"rejected")


def hashes(target, entries, side):
    for e in entries:
        I.require(I.sha(I.local(target,e["path"]).read_bytes()) == e[side], "target drift: "+e["path"])


def restore(work, target, entries):
    for e in entries:
        payload(work,e,"before")
        current = I.sha(I.local(target,e["path"]).read_bytes())
        I.require(current in (e["before"],e["after"]), "rollback conflict: "+e["path"])
    for e in reversed(entries):
        dest = I.local(target,e["path"])
        if I.sha(dest.read_bytes()) == e["after"]:
            I.swap(dest,e["after"],payload(work,e,"before"))
    hashes(target,entries,"before")


def apply(work):
    with serialized(work) as (state, plan, target):
        I.require(state["status"] in ("approved","applied","recorded"), "apply requires approval")
        verify_design(state,plan)
        evidence_matches(work,state,plan)
        I.require(state["approval"]["reviewId"] == state["reviewId"], "approval does not cover this review")
        authority = (state["approval"]["kind"], state["approval"]["userConfirmed"])
        I.require(authority in (("synthetic",False),("interactive-user",True)), "invalid application authority")
        if authority[0] == "synthetic":
            I.require(synthetic_target(target,state), "synthetic approval cannot move to another project")
        else:
            I.require(plan["design"]["userConfirmed"] is True, "design version is not user-confirmed")
        entries = plan["files"]
        if state["status"] in ("applied","recorded"):
            hashes(target,entries,"after")
            return {"status":"already-applied","writes":0}
        hashes(target,entries,"before")
        profile = I.read(work/"project-profile.json")
        I.require(I.sha(I.encoded(profile)) == plan["profileSha256"], "profile changed")
        for name, checksum in profile["files"].items():
            I.require(I.sha(I.local(target,name).read_bytes()) == checksum, "project changed after preview: "+name)
        for e in entries:
            payload(work,e,"before")
            payload(work,e,"after")
        save(work,state,"applying",owned=[])
        try:
            for e in entries:
                hashes(target,[e],"before")
                # Persist intent before the atomic replace; recover safely on either side of it.
                state["owned"].append(e["path"])
                save(work,state,"applying")
                I.swap(I.local(target,e["path"]),e["before"],payload(work,e,"after"))
            hashes(target,entries,"after")
            return save(work,state,"applied")
        except BaseException:
            restore(work,target,[e for e in entries if e["path"] in state["owned"]])
            save(work,state,"rolled-back")
            raise


def rollback(work):
    with serialized(work) as (state, plan, target):
        I.require(state["status"] in ("applying","applied","recorded","rolling-back","rolled-back"), "no transaction to undo")
        entries = [e for e in plan["files"] if e["path"] in state["owned"]]
        if state["status"] == "rolled-back":
            hashes(target,entries,"before")
            return {"status":"already-rolled-back","writes":0}
        if state["status"] in ("applied","recorded"):
            hashes(target,entries,"after")
        save(work,state,"rolling-back")
        restore(work,target,entries)
        return save(work,state,"rolled-back")


def record(work, result):
    with serialized(work) as (state, plan, target):
        I.require(state["status"] == "applied", "only applied changes can be tested and recorded")
        hashes(target,plan["files"],"after")
        data = I.read(result)
        I.require(data.get("status") in ("Passed","Failed","Skipped","Blocked"), "unknown test status")
        I.require(data.get("reviewId",state["reviewId"]) == state["reviewId"], "test result belongs to another review")
        data["reviewId"] = state["reviewId"]
        I.atomic(work/"tests.json",I.encoded(data))
        if data["status"] != "Passed":
            restore(work,target,plan["files"])
            return save(work,state,"rolled-back",testStatus=data["status"])
        return save(work,state,"recorded",testStatus="Passed")


# Recorded deliveries to the shipped training application: Phase 04 A/B/C; Phase 06 §2 D1/D2 (user decision D-065).
# Undo newest first (a file changed by a later delivery is refused, preserving it).
FIXTURE_DELIVERIES = {c: ("evals/results/design-to-code/cases/"+c, FIXTURE_MAPPINGS[0]) for c in "ABC"} | {
    c: ("evals/results/phase05-decisions/order-desk/"+c, FIXTURE_MAPPINGS[1]) for c in ("D1","D2")}


def restore_fixture(case, target=None):
    """Portable single-file undo for the shipped example after a fresh checkout."""
    target = (target or I.FIXTURE).resolve()
    I.require(case in FIXTURE_DELIVERIES, "unknown fixture case")
    folder, mapname = FIXTURE_DELIVERIES[case]
    folder = I.ROOT/folder
    approved = I.read(folder/"delivery.json")
    mapfile = I.ROOT/mapname
    I.require(synthetic_target(target,{"mapfile":str(mapfile)}), "restore-fixture requires the training application")
    mapping = I.mapping(mapfile)
    name = mapping["cases"][case]["changes"][0]["path"]
    backup, = I.read(folder/"rollback.json")["files"]
    I.require(len(approved["files"]) == 1 and approved["status"] == "recorded" and
              approved["approval"]["kind"] == "synthetic" and approved["approval"]["userConfirmed"] is False,
              "no recorded synthetic fixture delivery")
    entry = approved["files"][0]
    original = backup["originalUtf8"].encode("utf-8")
    I.require(entry["path"] == name and entry["before"] == mapping["surfaces"][name]["sha256"] and
              I.sha(original) == entry["before"] and all(backup[k] == v for k,v in entry.items()),
              "fixture rollback manifest mismatch")
    with target_lock(target):
        dest = I.local(target,name)
        checksum = I.sha(dest.read_bytes())
        if checksum == entry["before"]:
            return {"status":"already-rolled-back","writes":0}
        I.require(checksum == entry["after"], "fixture changed; preserving existing edits: "+name)
        I.swap(dest,entry["after"],original)
        return {"status":"rolled-back","path":name,"sha256":I.sha(dest.read_bytes())}
