# Visual workspace — agent reference

User guide (Chinese): [../WORKSPACE_GUIDE.zh.md](../WORKSPACE_GUIDE.zh.md).

## Commands

|Command|Purpose|
|---|---|
|`MapleStruct workspace open <session> [--mode auto\|manual\|headless] [--focus]`|Start or reuse the local server. JSON: `status` (started\|reused), `url` (login link, contains a one-time session token; give it only to the user), `launcher`, `window`.|
|`MapleStruct workspace status <session>` / `stop <session>`|Inspect / stop.|
|`MapleStruct workspace layout <session> show\|default\|css`|Read the approved layout, the default structure, or its CSS.|
|`MapleStruct workspace layout <session> propose <file> [--note …]`|Propose a layout (validated) as a pending change; the user approves.|
|`MapleStruct workspace tasks <session> list\|show\|claim\|complete\|fail\|block`|Agent task queue.|

## State

- The layout is the `layout` key of the session config (`ade.layout/0.1`): per page `root`, `containers`
  (`grid|row|stack`, gap, align, justify) and `items` (`parent`, `order`, `span{desktop,tablet,mobile}` 1–12, `hidden{…}`,
  `minWidth|maxWidth|minHeight`, `align`, `locked`) plus `decorations`. Business components never get coordinates.
- Unsaved GUI edits live in `<session>/workspace/draft.json`. Pending/approved versions follow the normal session flow.
- Exports: `design-system/layout.css` (structure) and `layout.js` (structure + decorations as data).

## Task results (`complete <T-id> --result <file>`)

|kind|shape|
|---|---|
|`svg`|`{"kind":"svg","svg":["<svg …>…</svg>", …≤6],"anchor":"<component id>","box":{"x":%,"y":%,"w":%,"h":%},"summary":"…"}` — sanitised to path data (no script, events, links, external resources, `use`, `style`, `foreignObject`).|
|`decorations`|1–6 decoration objects (as in `layout show`).|
|`layout`|a page layout for the task's page (validated; no component may be removed).|
|`plan`|text: an implementation plan for a new business component (never code written to the site).|

Invalid results are refused and the task stays `processing`. Use `fail` (could not do it) or `block` (needs the user)
with a reason. Never mark a task completed without a real result.

## Applying to a real site

Add a `layout-structure` change to the project's reviewed mapping:
`{"path":"<css file>","category":"layout-structure","layout":{"page":"dashboard","root":".grid-root","map":{"dashboard.chart":".chart", …}}}`.
MapleStruct flattens the approved structure onto the host's grid (class selectors only). It reports, as a risk, whenever the
visual order differs from the DOM order. Then follow references/existing-app.md (plan → preview → approval → apply →
tests → rollback).

## Builder host chat

Use the current host session for a user-requested interactive editing session. Open the project window and run
`MapleStruct workspace host <session> next --wait 45`. While working interactively, repeat after an empty wait.
A request contains the message, stable selection IDs and either selected objects or the current page.
Return a JSON file with reply text and optional structured edits, for example
`{"reply":"Updated the heading","update":[{"id":"b-example","set":{"props":{"title":"Tasks"}}}]}`.
Use `MapleStruct workspace host <session> reply --job <job> --result <file>`. Keep the result in the project's private
workspace directory. Re-read the task after cancellation or a conflict. The GUI handles validation, preview and undo.
Only the user approves a version. Opening the app does not itself launch or subscribe a host.
