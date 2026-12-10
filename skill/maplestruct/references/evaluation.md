# Visual evaluation and controlled iteration

Needs the optional browser tools (Node.js 18+, `tools/js` packages, Edge or Chrome) — `MapleStruct doctor` reports them.
Without them, say the checks were **Skipped**; never claim they passed.

## Run

Job file (pages × viewports, local `file://` or loopback only):

```json
{"origin": "file://", "target": "my app - approved version",
 "pages": [{"name": "orders", "file": "site/index.html", "hash": "#/orders", "waitFor": "#view *"}],
 "viewports": [[1440, 900], [768, 1024], [390, 844]], "keyboardWidths": [1440, 390], "exceptions": []}
```

`MapleStruct evaluate run <job.json> <out-dir>` → `REPORT.md`, `report.json`, screenshots and crops. Read the report and
**look at the screenshots** before acting. Each issue says how it was found: *measured*, *axe-core* or *heuristic*
(may be wrong). Passing these checks is not WCAG conformance.

Exceptions (e.g. a padding that exists for a technical reason) need a `reason`, a `kind` and who approved them.

## Subjective quality

MapleStruct does not score taste. If you look at screenshots, record what you saw as your own judgement:
`MapleStruct evaluate review <report.json> --method agent-visual-judgement --by "<agent>" --page … --dimension … --finding …`.
The user's words: `--method human`. Never invent ratings or user feedback.

## Diagnose and iterate

`MapleStruct evaluate diagnose <report.json> --session <session>` → deterministic token fixes per scope, and tasks with a
reason (`needs-agent`, `needs-markup-hook`, `blocked-by-lock`, `subjective`, …). Locked parameters and user-confirmed
designs are respected. A fix is a *proposal*: preview it (`session propose`), re-evaluate, run the project's
regression tests, keep it only if the issue is resolved without new blocking issues, and let the user accept.
Layout changes in HTML: write the template yourself, check it with
`MapleStruct evaluate contract <before.html> <after.html>`, then use the existing-app flow (existing-app.md).
