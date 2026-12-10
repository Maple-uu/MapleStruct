"""Controlled defect injection for detector validation (temp copies of the order desk only; never the shipped fixture)."""
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples/order-desk"

# Each entry: id → (expected rule, markup appended to the dashboard, CSS appended to dashboard.css)
DEFECTS = {
    "overflow": ("T-PAGE-OVERFLOW-X", '<p class="inj-wide">Fixed-width strip</p>', ".inj-wide { width: 1700px; }"),
    "overlap": ("T-OVERLAP", '<p class="inj-ov"><span>Alpha overlap text</span><span class="b">Beta overlap text</span></p>',
                ".inj-ov .b { margin-left: -70px; }"),
    "contrast": ("A-CONTRAST", '<p class="inj-low">Low contrast note</p>', ".inj-low { color: #c4c4c4; }"),
    "type-scale": ("C-TYPE-SCALE", '<p class="inj-font">Off-scale size</p>', ".inj-font { font-size: 17px; }"),
    "obscured": ("T-OBSCURED-CONTROL", '<div class="inj-cover-wrap"><button type="button">Covered action</button><div class="inj-cover"></div></div>',
                 ".inj-cover-wrap { position: relative; } .inj-cover { position: absolute; inset: 0; background: #fff; }"),
    "offscreen": ("T-HIDDEN-CONTROL", '<button type="button" class="inj-off">Off-screen action</button>',
                  ".inj-off { position: absolute; left: -9999px; }"),
    "missing": ("T-MISSING-RESOURCE", '<img src="/static/missing.png" alt="Missing logo" width="40" height="40">', ""),
    "target": ("A-TARGET-SIZE", '<p class="inj-tiny"><a href="#t1">1</a><a href="#t2">2</a></p>',
               ".inj-tiny a { display: inline-block; width: 14px; height: 14px; font-size: 12px; line-height: 14px; }"),
    "scroll": ("A-SCROLL-REGION", '<div class="inj-scroll"><p class="inj-scroll-in">Wide content without keyboard access</p></div>',
               ".inj-scroll { overflow-x: auto; width: 160px; } .inj-scroll-in { width: 600px; }"),
    "tabindex": ("A-POSITIVE-TABINDEX", '<span tabindex="3">Positive tabindex</span>', ""),
    "focus": ("A-FOCUS-INVISIBLE", "", ".queue a:focus, .queue a:focus-visible { outline: none !important; box-shadow: none !important; }"),
    "shift": ("T-LAYOUT-SHIFT", "", ".inj-banner { height: 180px; margin: 0; background: #fff3bf; }"),
}
# Script-side injections (desk.js copy): a banner inserted after load pushes the dashboard down
SCRIPTS = {"shift": 'setTimeout(() => { const h = document.querySelector(\'main[data-page="dashboard"] h1\'); if (h) { const b = document.createElement("p"); '
                    'b.className = "inj-banner"; b.textContent = "Late announcement"; h.after(b); } }, 250);'}
# Normal design behaviour that must NOT be reported (negative controls)
CONTROLS = {
    "decorative-overlap": ('<div class="inj-deco-wrap"><h3>Decorated heading</h3><div class="inj-deco" aria-hidden="true">DECOR</div></div>',
                           ".inj-deco-wrap { position: relative; } .inj-deco { position: absolute; top: 0; left: 0; font-size: 40px; color: #5c5c5c; }"),
    "ellipsis": ('<p class="inj-ellipsis"><span>Very long truncated label text that is cut off</span><span>Neighbour</span></p>',
                 ".inj-ellipsis { display: flex; } .inj-ellipsis span:first-child { width: 120px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }"),
    "closed-details": ('<details><summary>Show data</summary><table><tr><td>Hidden cell one</td><td>Hidden cell two</td></tr></table></details>', ""),
}


def copy_fixture(dest) -> pathlib.Path:
    """Copy of the order desk at the Phase 05 baseline (66205e3), which mapping-05 and the detector cases pin."""
    import sys
    sys.path.insert(0, str(ROOT / "evals"))
    import fixture_history
    return fixture_history.order_desk(pathlib.Path(dest), "66205e3")


def inject(dest, defects=tuple(DEFECTS), controls=tuple(CONTROLS)) -> pathlib.Path:
    """Copy the fixture to `dest` and append the chosen defects/controls to the dashboard (and desk.js for script cases)."""
    dest = copy_fixture(dest)
    items = [DEFECTS[d][1:] for d in defects] + [CONTROLS[c] for c in controls]
    js = "".join("\n" + SCRIPTS[d] for d in defects if d in SCRIPTS)
    if js:
        f = dest / "static/desk.js"
        f.write_bytes(f.read_bytes() + js.encode() + b"\n")
    tpl = dest / "templates/dashboard.html"
    tpl.write_bytes(tpl.read_bytes() + ('\n<section class="panel inj" aria-label="Injected test cases">' + "".join(m for m, _ in items) + "</section>\n").encode())
    css = dest / "static/dashboard.css"
    css.write_bytes(css.read_bytes() + ("\n/* injected test cases */\n" + "\n".join(c for _, c in items if c) + "\n").encode())
    return dest
