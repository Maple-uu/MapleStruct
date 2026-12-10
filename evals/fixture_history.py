"""Reconstruct earlier states of the shipped examples from their delivery manifests (Phase 06 §2).

The order desk and the admin demo receive user-approved changes over time. Earlier evidence (Phase 04 replay, Phase 05
cases, their unit tests) pins the files as they were at that phase's baseline, so replays work on a copy that is rolled
back to that baseline with the recorded manifests, newest first. A manifest file entry is
{path, before, after, originalUtf8} (Phase 04 format); a file is restored only when it hashes to `after`, and the
restored bytes must hash to `before`. The shipped examples themselves are never written here.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]
ORDER_DESK = ROOT / "examples/order-desk"
ADMIN = ROOT / "examples/admin-demo"
P04 = ROOT / "evals/results/design-to-code/cases"
P05D = ROOT / "evals/results/phase05-decisions"

# chronological; each entry: (label, rollback manifest)
ORDER_DESK_DELIVERIES = [("A", P04 / "A/rollback.json"), ("B", P04 / "B/rollback.json"), ("C", P04 / "C/rollback.json"),
                         ("D1", P05D / "order-desk/D1/rollback.json"), ("D2", P05D / "order-desk/D2/rollback.json")]
ORDER_DESK_BASELINES = {"2407cff": 0, "66205e3": 3, "current": len(ORDER_DESK_DELIVERIES)}   # deliveries included
ADMIN_DELIVERIES = [("offcanvas", P05D / "admin-offcanvas/rollback.json")]
ADMIN_BASELINES = {"phase05": 0, "current": len(ADMIN_DELIVERIES)}
IGNORE = shutil.ignore_patterns("__pycache__", "*.sqlite", "*.pyc")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def undo(dest, deliveries) -> list[str]:
    """Roll `dest` back through `deliveries` (newest first). Missing manifests (not yet delivered) are skipped."""
    dest, undone = pathlib.Path(dest), []
    for label, manifest in reversed(list(deliveries)):
        if not manifest.exists():
            continue
        for e in json.loads(manifest.read_text(encoding="utf-8"))["files"]:
            path = dest / e["path"]
            if path.is_file() and _sha(path.read_bytes()) == e["after"]:
                prior = e["originalUtf8"].encode("utf-8")
                assert _sha(prior) == e["before"], f"{label}: manifest original does not match its hash"
                path.write_bytes(prior)
                undone.append(f"{label}:{e['path']}")
    return undone


def order_desk(dest, baseline: str) -> pathlib.Path:
    """Copy of the order desk as it was at `baseline` (2407cff = Phase 04 original, 66205e3 = Phase 05 baseline)."""
    dest = pathlib.Path(dest)
    shutil.copytree(ORDER_DESK, dest, ignore=IGNORE)
    undo(dest, ORDER_DESK_DELIVERIES[ORDER_DESK_BASELINES[baseline]:])
    return dest


def admin_site(dest, baseline: str) -> pathlib.Path:
    """Copy of examples/admin-demo/{site,design-system} at `baseline` (phase05 = before the Phase 06 §2 fix)."""
    dest = pathlib.Path(dest)
    for part in ("site", "design-system"):
        shutil.copytree(ADMIN / part, dest / part, ignore=IGNORE)
    undo(dest, ADMIN_DELIVERIES[ADMIN_BASELINES[baseline]:])
    return dest
