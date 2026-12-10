"""Controlled design iteration (Phase 05, D-061): Evaluate → Diagnose → Propose → Preview → Verify → User review.

The engine never touches the source project. Each round copies the current state, writes the proposed change into
the copy, re-evaluates it, runs the host's regression checks, and keeps the change only when the targeted issues
are resolved without a new blocking issue or a failed check. It stops on explicit conditions and ends with a
proposal for the user; it never approves or applies anything to a real target.

Fixes are deliberately small and deterministic (one CSS rule per issue, values taken from the design tokens in
effect). Anything that needs judgement — a structural change, a new state hook in markup, a protected file, a
locked parameter, or a subjective issue — becomes a task with a reason instead of an automatic change.
"""
from __future__ import annotations

import copy
import difflib
import json
import re
import shutil
import time
from pathlib import Path

from . import integration as I, session, theme, visual_eval as V

STOP_REASONS = ("no-objective-issues", "no-candidates", "max-iterations", "time-budget", "regression", "no-improvement")
DEFAULT_LIMITS = {"maxIterations": 3, "timeBudgetSeconds": 900, "maxFixesPerRound": 4, "maxNoImprovement": 2}
# rule → registry parameter whose visual style the fix would change (Design Lock check); None = accessibility repair only
PARAM = {"C-SPACING-SCALE": "spacing", "C-TYPE-SCALE": "font_size", "A-CONTRAST": "neutral", "A-SMALL-TEXT": "font_size",
         "A-TARGET-SIZE": "density", "T-PAGE-OVERFLOW-X": "layout", "C-STATUS-SEMANTICS": "badge", "A-FOCUS-INVISIBLE": None}
CSS_PROP = {"paddingTop": "padding-top", "paddingRight": "padding-right", "paddingBottom": "padding-bottom",
            "paddingLeft": "padding-left", "rowGap": "row-gap", "columnGap": "column-gap"}
NEEDS = {   # rules with no safe automatic fix: what the coding agent / user has to decide
    "A-OFFCANVAS-FOCUS": ("needs-agent", "Hide the closed panel from focus (visibility:hidden or inert) at exactly the widths where it is "
                          "off-canvas, and restore it in the open state; the open-state selector and breakpoint come from the host CSS."),
    "C-STATUS-SEMANTICS": ("needs-markup-hook", "Distinct state colours need a state hook (class or data-state) on each status element; "
                           "CSS cannot select by text. If the markup is generated in a protected file, stop and report."),
    "A-FOCUS-HIDDEN": ("needs-agent", "Usually a symptom: fix the related root-cause issue first."),
    "T-OVERLAP": ("needs-agent", "Find the positioning/margin that causes the overlap; there is no safe generic rule."),
    "T-CLIPPED": ("needs-agent", "Decide whether truncation is intended (then expose the full text) or remove the fixed size."),
    "T-OBSCURED-CONTROL": ("needs-agent", "Fix stacking or layout of the covering element."),
    "T-HIDDEN-CONTROL": ("needs-agent", "Decide whether the control should be visible or removed from the tab order."),
    "T-MISSING-RESOURCE": ("manual", "Restore the asset or its path."),
    "T-SCRIPT-ERROR": ("needs-protected-change", "Script errors are host code."),
    "C-LOCK": ("user-decision", "Restore the locked value or ask the owner to unlock it."),
    "C-TOKEN-DRIFT": ("user-decision", "Re-export the approved version or record the override as a design change."),
}


def generalize(selector: str) -> str:
    """Evaluator selectors pin positions (:nth-of-type); a fix applies to the element pattern."""
    return re.sub(r":nth-of-type\(\d+\)", "", selector or "").strip()


def _scale(tokens: dict, prefix: str) -> dict:
    out = {}
    for k, v in tokens.items():
        if k.startswith(prefix):
            px = V._px(str(v))
            if px is not None:
                out[k] = px
    return out


def nearest(scale: dict, value: float):
    """Closest token; ties pick the smaller value (keeps density)."""
    return min(scale.items(), key=lambda kv: (abs(kv[1] - value), kv[1]))[0] if scale else None


def scope_tokens(config: dict, scope: str) -> dict:
    return V._resolve({k: str(v) for k, v in theme.css_vars(theme.build(theme.resolve(config, scope))).items()})


def diagnose(report: dict, *, config: dict, page_scopes: dict, scope_ops: dict | None = None, locked: set | frozenset = frozenset(),
             objective_only: bool = False, tried: set | frozenset = frozenset()) -> tuple[list, list]:
    """Turn open issues into (fixes, tasks). A fix carries one CSS rule (or a few) and the scope it belongs to."""
    fixes, tasks = [], []
    scope_ops = scope_ops or {}
    for it in report["issues"]:
        if it["status"] != "open":
            continue
        rule, page = it["rule"], it["page"]
        key = (rule, it["issueId"])
        if key in tried:
            continue
        task = {"issues": [it["issueId"]], "rule": rule, "page": page, "severity": it["severity"], "observed": it["observed"]}
        if it["category"] == "subjective" or it["method"] in ("agent-visual-judgement", "human"):
            tasks.append(task | {"reason": "subjective", "brief": "Subjective findings are proposals for the user, never automatic changes."})
            continue
        if objective_only and it["method"] == "heuristic":
            tasks.append(task | {"reason": "objective-only", "brief": "The design is user-confirmed: heuristic consistency changes need the user's decision."})
            continue
        param = PARAM.get(rule, "?")
        if param and param != "?" and param in locked:
            tasks.append(task | {"reason": "blocked-by-lock", "brief": f"The fix would change the locked parameter '{param}'."})
            continue
        scope = page_scopes.get(page, "global")
        tokens = scope_tokens(session.apply_ops(config, scope_ops.get(scope, [])), scope)
        css = _rule_for(it, tokens)
        if css is not None and scope != "global":
            # inside @scope (main[data-page=…]) selectors are relative to the page root: drop a leading main… segment
            css = re.sub(r"(?m)^main[^\s>{]*\s*>\s*", "", css)
        if css is None:
            reason, brief = NEEDS.get(rule, ("needs-agent", "No deterministic fix; see the issue's suggested fix."))
            tasks.append(task | {"reason": reason, "brief": brief})
            continue
        fixes.append(task | {"scope": scope, "param": None if param == "?" else param, "css": css, "level": "css-rule",
                             "rationale": it["suggestedFix"]["change"]})
    order = {s: i for i, s in enumerate(V.SEVERITIES)}
    merged: dict = {}
    for f in fixes:   # several issues that produce the same rule share one fix
        m = merged.setdefault((f["scope"], f["css"]), f)
        if m is not f:
            m["issues"] = m["issues"] + f["issues"]
            if order[f["severity"]] < order[m["severity"]]:
                m["severity"] = f["severity"]
    fixes = sorted(merged.values(), key=lambda f: (order[f["severity"]], f["scope"] != "global", f["rule"]))
    return fixes, tasks


def _rule_for(it: dict, tokens: dict):
    rule, data = it["rule"], it.get("data") or {}
    if rule == "C-SPACING-SCALE":
        scale = _scale(tokens, "--ade-space-")
        decl: dict[str, dict] = {}
        for v in data.get("values", []):
            prop, _, px = v["value"].partition(":")
            tok = nearest(scale, float(px.rstrip("px")))
            if prop not in CSS_PROP or not tok:
                return None
            for ex in v["examples"]:
                decl.setdefault(generalize(ex), {})[CSS_PROP[prop]] = f"var({tok})"
        return "\n".join(f"{sel} {{ " + " ".join(f"{p}: {val};" for p, val in sorted(d.items())) + " }" for sel, d in decl.items()) or None
    if rule in ("C-TYPE-SCALE", "A-SMALL-TEXT"):
        scale = {k: v for k, v in _scale(tokens, "--ade-text-").items() if v >= (12 if rule == "A-SMALL-TEXT" else 0)}
        rules = []
        for v in data.get("values", []):
            tok = nearest(scale, float(str(v["value"]).rstrip("px")))
            if not tok:
                return None
            rules += [f"{generalize(ex)} {{ font-size: var({tok}); }}" for ex in v["examples"]]
        return "\n".join(dict.fromkeys(rules)) or None
    if rule == "A-CONTRAST" and data.get("token") and it.get("selector"):
        return f"{generalize(it['selector'])} {{ color: var({data['token']}); }}"
    if rule == "A-FOCUS-INVISIBLE" and data.get("selector"):
        return f"{data['selector']}:focus-visible {{ outline: 2px solid var(--ade-color-focus, var(--ade-color-accent)); outline-offset: 2px; }}"
    if rule == "A-TARGET-SIZE" and it.get("selector"):
        return f"{generalize(it['selector'])} {{ min-width: 24px; min-height: 24px; }}"
    return None


# ------------------------------------------------------------------------------------------------ preview + loop
def copy_project(src: Path, dest: Path) -> Path:
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.sqlite", "*.sqlite-journal"))
    return dest


def mapping_proposer(mapfile, session_dir, package_dir, scope_ops: dict | None = None):
    """Build each round's change with the Phase 04 planner, so preview bytes equal what `apply` would write."""
    mapfile, scope_ops = Path(mapfile), scope_ops or {}
    m = I.mapping(mapfile)

    def propose(base: Path, fixes: list, work: Path) -> dict:
        scope = fixes[0]["scope"]
        surface = next((n for n, s in m["surfaces"].items() if s["scope"] == scope and s.get("kind", "css") == "css"), None)
        I.require(surface is not None, f"no CSS surface for scope {scope}")
        work.mkdir(parents=True)
        (work / "rules.css").write_bytes(("\n".join(f["css"] for f in fixes) + "\n").encode("utf-8"))
        mm = copy.deepcopy(m)
        mm["surfaces"] = {n: dict(s, sha256=I.sha(I.local(base, n).read_bytes())) for n, s in m["surfaces"].items()
                          if s.get("kind", "css") == "css"}
        mm["cases"] = {"ITER": {"scope": scope, "operations": scope_ops.get(scope, []),
                                "specification": "Automatic iteration fixes: " + "; ".join(f"{f['rule']} ({', '.join(f['issues'])})" for f in fixes),
                                "risks": ["Generated rules apply to the generalized selector pattern."],
                                "acceptance": ["Targeted issues resolved", "No new blocking issue", "Host regression checks pass"],
                                "changes": [{"path": surface, "category": "css-structure", "rules": "rules.css"}]}}
        (work / "mapping.json").write_bytes(I.encoded(mm))
        plan = I.plan(base, work / "mapping.json", session_dir, package_dir, "ITER", work / "plan")
        return {e["path"]: (work / "plan" / "after" / e["path"]).read_bytes() for e in plan["files"]}
    return propose


def _diff(src: Path, dest: Path, names) -> str:
    out = []
    for n in sorted(names):
        a = (src / n).read_text(encoding="utf-8").splitlines(True) if (src / n).exists() else []
        b = (dest / n).read_text(encoding="utf-8").splitlines(True)
        out += difflib.unified_diff(a, b, fromfile="a/" + n, tofile="b/" + n)
    return "".join(out)


def _trial(current, fixes, work, tag, report, evaluate, verify, propose):
    """Preview `fixes` on a fresh copy of `current`; evaluate, run the host checks and compare with `report`."""
    cand = copy_project(current, work / tag)
    writes = propose(current, fixes, work / f"{tag}-plan")
    for name, data in writes.items():
        I.local(cand, name).write_bytes(data)
    after = evaluate(cand, work / f"{tag}-eval")
    return cand, writes, after, verify(cand, work / f"{tag}-verify"), V.compare(report, after)


def iterate(source, work, *, evaluate, verify, propose, config: dict, page_scopes: dict, scope_ops: dict | None = None,
            locked=frozenset(), objective_only=False, limits: dict | None = None, clock=time.monotonic) -> dict:
    """Run bounded rounds on copies of `source` inside `work`. evaluate(dir, out) → report; verify(dir, out) → {status, ...};
    propose(base, fixes, workdir) → {relpath: bytes}. Returns the iteration record (also written to work/iteration.json)."""
    source, work = Path(source).resolve(), Path(work).resolve()
    I.separate(source, work)
    lim = dict(DEFAULT_LIMITS, **(limits or {}))
    work.mkdir(parents=True, exist_ok=False)
    started = clock()
    current = copy_project(source, work / "r0")
    report = evaluate(current, work / "r0-eval")
    baseline_report = report
    rounds, tried, changed, kept_fixes = [], set(), set(), []
    stop, no_improvement = None, 0
    for n in range(1, lim["maxIterations"] + 1):
        if clock() - started > lim["timeBudgetSeconds"]:
            stop = "time-budget"
            break
        objective = [i for i in report["issues"] if i["status"] == "open" and i["category"] != "subjective"]
        if not objective:
            stop = "no-objective-issues"
            break
        fixes, tasks = diagnose(report, config=config, page_scopes=page_scopes, scope_ops=scope_ops, locked=locked,
                                objective_only=objective_only, tried=tried)
        if not fixes:
            stop = "no-candidates"
            break
        batch = [f for f in fixes if f["scope"] == fixes[0]["scope"]][:lim["maxFixesPerRound"]]
        tried |= {(f["rule"], i) for f in batch for i in f["issues"]}
        cand, writes, after, check, d = _trial(current, batch, work, f"r{n}", report, evaluate, verify, propose)
        targeted = {i for f in batch for i in f["issues"]}
        resolved = sorted(targeted & set(d["resolved"]))
        if check.get("status") != "Passed" or d["newBlocking"]:
            decision = "rejected-regression"
        elif not resolved:
            decision = "rejected-no-improvement"
        else:
            decision = "kept"
        pruned, preview = [], f"r{n}"
        effective = [f for f in batch if set(f["issues"]) <= set(d["resolved"])]
        if decision == "kept" and len(effective) < len(batch):
            # keep the proposal minimal: rebuild the round without the fixes that did not work, and verify again
            c2, w2, a2, k2, d2 = _trial(current, effective, work, f"r{n}p", report, evaluate, verify, propose)
            if k2.get("status") == "Passed" and not d2["newBlocking"] and {i for f in effective for i in f["issues"]} <= set(d2["resolved"]):
                pruned = [f for f in batch if f not in effective]
                cand, writes, after, check, d, batch, preview = c2, w2, a2, k2, d2, effective, f"r{n}p"
        rounds.append({"round": n, "scope": batch[0]["scope"], "fixes": batch, "files": sorted(writes),
                       "diff": _diff(current, cand, writes), "compare": d, "targetedResolved": resolved,
                       "verification": check, "decision": decision, "prunedIneffective": pruned, "preview": preview, "openBefore": report["summary"]["open"],
                       "openAfter": after["summary"]["open"], "elapsedSeconds": round(clock() - started, 1)})
        if decision == "kept":
            current, report, no_improvement = cand, after, 0
            changed |= set(writes)
            kept_fixes += batch
        elif decision == "rejected-regression":
            stop = "regression"
            break
        else:
            no_improvement += 1
            if no_improvement >= lim["maxNoImprovement"]:
                stop = "no-improvement"
                break
    else:
        stop = "max-iterations"
    still, remaining_tasks = diagnose(report, config=config, page_scopes=page_scopes, scope_ops=scope_ops, locked=locked,
                                      objective_only=objective_only)
    # automatic fixes that were tried without resolving their issue are escalated, never silently dropped
    remaining_tasks += [{k: f[k] for k in ("issues", "rule", "page", "severity", "observed")} | {
        "reason": "fix-attempted-not-resolved", "brief": f"Tried `{f['css'].splitlines()[0]}`; the issue persisted (e.g. an overriding "
                                                         "rule or !important in the host CSS). Needs the coding agent."} for f in still
                        if any((f["rule"], i) in tried for i in f["issues"])]
    remaining_tasks += [{k: f[k] for k in ("issues", "rule", "page", "severity", "observed")} | {
        "reason": "pending-candidate", "brief": f"Not attempted before the stop ({stop}): `{f['css'].splitlines()[0]}`."}
                        for f in still if not any((f["rule"], i) in tried for i in f["issues"])]
    record = {"schema": "ade.iteration/1", "source": str(source), "limits": lim, "policy": {
                  "lockedParams": sorted(locked), "objectiveOnly": objective_only,
                  "neverAutomatic": ["subjective findings", "locked parameters", "protected files", "markup/structure changes"]},
              "baseline": baseline_report["summary"], "final": report["summary"], "stopReason": stop, "rounds": rounds,
              "keptFixes": kept_fixes, "changedFiles": sorted(changed), "proposalDiff": _diff(source, current, changed),
              "finalCopy": str(current), "openTasks": remaining_tasks, "status": "awaiting-user-review", "userDecision": None,
              "elapsedSeconds": round(clock() - started, 1)}
    (work / "iteration.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (work / "proposal.diff").write_text(record["proposalDiff"], encoding="utf-8", newline="\n")
    (work / "PROPOSAL.md").write_text(proposal_markdown(record), encoding="utf-8", newline="\n")
    return record


def proposal_markdown(rec: dict) -> str:
    L = ["# Design iteration proposal", "", f"Status: **{rec['status']}** — the user decides; nothing was applied to the source.", "",
         f"Stop reason: `{rec['stopReason']}` after {len(rec['rounds'])} round(s), {rec['elapsedSeconds']} s. "
         f"Open issues {rec['baseline']['open']} → {rec['final']['open']} (objective blocking {rec['baseline']['objectiveBlocking']} → "
         f"{rec['final']['objectiveBlocking']}).", "", "## Rounds", ""]
    for r in rec["rounds"]:
        L.append(f"- Round {r['round']} ({r['scope']}): {r['decision']}; resolved {r['targetedResolved'] or '—'}; "
                 f"new {r['compare']['new'] or '—'}; checks {r['verification'].get('status')}; files {', '.join(r['files'])}")
        for f in r["fixes"]:
            L.append(f"  - {f['rule']} {f['issues']}: `{f['css'].splitlines()[0]}`" + (" …" if len(f["css"].splitlines()) > 1 else ""))
    L += ["", "## Not automatic (needs the coding agent or the user)", ""]
    L += [f"- {t['rule']} {t['issues']} — **{t['reason']}**: {t['brief']}" for t in rec["openTasks"]] or ["- none"]
    L += ["", "## Proposed diff", "", "```diff", rec["proposalDiff"].rstrip(), "```", ""]
    return "\n".join(L)
