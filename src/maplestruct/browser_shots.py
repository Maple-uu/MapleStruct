"""Candidate screenshots for the Template Gallery (Phase 07): an already-installed Edge/Chrome in headless mode with a
fresh temporary profile, loading only local file:// pages. No download, no network, no new dependency.

Optional: without a browser the Gallery still works (images show their alt text) and the result says why.
"""
from __future__ import annotations

import pathlib
import subprocess
import tempfile

from . import capture

# (route, width, height) — the Gallery shows these four per candidate.
CANDIDATE_SHOTS = [("dashboard", 1440, 900), ("orders", 1440, 900), ("analytics", 1440, 900), ("dashboard", 390, 844)]


def _shoot(exe, url, out: pathlib.Path, width, height, budget_ms=4000, timeout=90) -> bool:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ade-browser-") as prof:
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                "--disable-sync", "--disable-background-networking", "--disable-component-update", "--hide-scrollbars",
                f"--user-data-dir={prof}", f"--window-size={max(width, 520)},{height}", f"--virtual-time-budget={budget_ms}",
                f"--screenshot={out.resolve()}", url]
        try:
            subprocess.run(args, capture_output=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired):
            return False
    return out.exists() and out.stat().st_size > 0


def candidate_shots(site_dir, shots_dir, candidate_ids, routes=None) -> dict:
    """Render every candidate through <site>/viewport.html (exact viewport) into <shots>/<id>-<route>-<w>x<h>.png."""
    exe = capture.find_browser()
    if not exe:
        return {"status": "Skipped", "reason": "no Edge/Chrome found (set MAPLESTRUCT_BROWSER or `maplestruct design config set browser <path>`)",
                "files": []}
    site = pathlib.Path(site_dir)
    if not (site / "viewport.html").exists():
        return {"status": "Skipped", "reason": f"{site}/viewport.html missing (preview site not installed)", "files": []}
    files, failed = [], []
    for cid in candidate_ids:
        for route, w, h in routes or CANDIDATE_SHOTS:
            out = pathlib.Path(shots_dir) / f"{cid}-{route}-{w}x{h}.png"
            url = (site / "viewport.html").resolve().as_uri() + f"?w={w}&h={h}&route={route}&candidate={cid}"
            (files if _shoot(exe, url, out, w, h) else failed).append(out.name)
    return {"status": "Passed" if not failed else "Failed", "files": files, "failed": failed}
