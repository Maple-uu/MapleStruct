# New design workflow — details

`MapleStruct` = `python "<skill-dir>/scripts/maplestruct.py" design`. All output is JSON. Paths may be relative to the current folder.

## 1. Start a workspace

```
MapleStruct start <workspace> --name "<product name>" --modules dashboard,data-table,form
    [--org <org-id>] [--project-id <id>] [--summary "<one sentence>"] [--requirement "<text>" ...]
    [--purpose <tags>] [--audience <tags>] [--brand-color "#2563eb"] [--count 4]
    [--context <kind-of-site>] [--no-profile] [--no-shots]
    [--scenario procurement|lab|company|project|analytics|cms] [--lang en|zh]
```

- `<workspace>` must be new or empty. Default suggestion: `maplestruct-design/` in the user's project.
- `--modules` (screens): `dashboard`, `data-table`, `form`, `calendar`, `data-visualization`.
- `--purpose` (comma-separated): accessibility-first, analytics, brand-forward, client-portal, creative-team,
  daily-use, data-heavy, events, finance, forms, internal-operations, monitoring, occasional-use, procurement,
  public-service, reporting, small-org.
- `--audience`: admins, analysts, clients, daily-use, long-sessions, mixed-skill, occasional-use, power-users, public, staff.
- `--count` 3–6 candidates (default 4). `--context` names the kind of site (e.g. `finance-backend`) so
  context-scoped preferences apply.
- The user's saved preferences are used automatically (if any exist for this profile); `--no-profile` disables that.
- `--scenario`/`--lang`: the synthetic preview content (default: inferred from purpose/context words, e.g.
  research → `lab`; language `en`). Change later without touching the design: `MapleStruct preview-context <workspace>/site
  --scenario cms --lang zh`. The Gallery and Studio can also switch content per view (`?scenario=&lang=`).
- Screenshots need a local Edge/Chrome that the agent's sandbox allows to start; otherwise the step reports
  `Skipped`/`Failed` and the Gallery shows links to the live previews instead of images.

Workspace layout:

|Folder|What|
|---|---|
|`design/`|`brief.json`, `references.json` (reference cards), `preferences.json` (organisation brand locks; empty by default)|
|`templates/`|the template library used for this workspace (a copy; add or remove `*.json` freely)|
|`design-session/`|versions, pending change, locks, history (`session.json`); `preview/*.css`|
|`design-system/`|the exported approved design: `DESIGN.md`, `tokens.json`, `tokens.css`, `contrast.json`, `design-config.json`|
|`site/`|the demo app used for previews (synthetic content: `content.js`, choice in `site-config.js`)|
|`gallery/`, `studio/`|generated pages — open `index.html` in a browser|
|`screenshots/candidates/`|candidate screenshots|

The whole folder can be moved or renamed; it uses relative paths.

## 2. Gallery and Studio

- **Gallery** (`gallery/index.html`): every candidate is a *live* full-page preview rendered by the browser (no fake
  screenshots; if screenshots exist they are only an extra). Toolbar: page (overview, orders, request, schedule,
  analytics, components), device (desktop 1440, tablet 768, phone 390), content scenario and language, filters by
  theme, layout and navigation. Each card: **Full screen** viewer (arrow through candidates and pages), **Compare**
  (2–3 side by side), **Choose this design** (only marks it on the page and gives a sentence to send you — nothing is
  saved), **Customize in Studio**. *More directions* shows the rest of the library ("Add to candidates" gives the
  `session add` command). Below: parameter table (differing rows marked, grouped by layer), *Why recommended*,
  feedback draft panel. URL options: `?page=orders&device=phone&compare=1&view=<id>`.
- **Studio** (`studio/index.html`): controls grouped by layer (visual, layout, components, interaction) on top of the
  approved version or a candidate; scope (whole site, one page, one component); **Mix designs** (take one part from
  any candidate or library direction; locks kept, incompatible combinations flagged); **Before / after** (approved or
  any history version next to the working copy); history list ("Compare", "Start from it"); continue a pending change;
  content/language switch; undo/redo; "Export change" → `session propose --ops <file>`; "Describe a change in words"
  → copies a request for you (you run `session propose --nl` and show the preview). The Studio never saves or accepts.
- Preview URLs without the Gallery: `site/index.html?candidate=<id>`, `?library=<templateId>`, `?preview=pending`,
  `?version=<n>`, plus `&scenario=<id>&lang=<en|zh>`; phone: `site/viewport.html?w=390&h=844&route=dashboard&candidate=<id>`.

## 3. Choosing and accepting

```
MapleStruct session select <session> <candidateId> [--take <otherId>:font,heading_font]
MapleStruct session accept <session> --by "<user's name>"
MapleStruct session reject <session> --by "<user's name>"
MapleStruct session status <session>
```

`select` creates a *pending* change; nothing is official until the user accepts. `--take <id>:<parts>` borrows parts
of another candidate: parameter names (`font,heading_font`), groups (`colors`, `type`, `shape`, `spacing`, `nav`,
`cards`, `buttons`, `table`, `kpi`, `chart`, `form`, `calendar`, `icons`; also `colours`, `fonts`, `navigation`,
`tables`, `charts`) or layers (`layer:visual`, `layer:layout`, `layer:component`, `layer:interaction`). Repeat `--take`
for several sources. A library direction that is not a candidate: `MapleStruct session add <session> <templateId>` first.
Incompatible results (e.g. `layout=stack` with `table_layout=split`, `layout=bento` with `kpi_style=strip`) are refused. Never call `accept` without the user's explicit decision. `status` → `confirmation` shows
whether the head version was confirmed by a user.

More candidates: `MapleStruct session generate <session>`; re-rank after changing templates or preferences:
`MapleStruct session recommend <session> [--count N] [--profile default|--no-profile] [--context <kind>]`.

## 4. Fine-tuning

Parameters and allowed values: `MapleStruct feedback params`. Scopes: `global`, `page:<page>` (dashboard, orders, request,
schedule, analytics, admin), `component:<component>` (table, nav, card, button, badge, form, chart, calendar…).
`layout`, `theme`, `nav`, `nav_style`, `backdrop`, `neutral`, `font`, `heading_font` are global-only.
Component structures can be scoped to a page or their component: `table_layout`
(standard/grid/cards/split/grouped), `kpi_style` (stat/trend/meter/strip), `chart_style` (bars/area/lollipop/bullet),
`form_layout` (split/focused/sectioned/stepper/inline), `calendar_view` (month/agenda/split/timeline).
"Keep X, only change Y" must change only Y: `--nl` reports kept parts in `notes`.

```
MapleStruct session propose <session> --set page:orders.table=zebra --set global.radius=medium
MapleStruct session propose <session> --nl "订单页表格改成斑马纹"           # keyword parser; check `unmatched`
MapleStruct session propose <session> --ops studio-change.json
MapleStruct session diff <session>
MapleStruct session accept|reject <session> --by "<name>"
MapleStruct session log|undo|redo <session>      MapleStruct session rollback <session> v2   (creates a pending change)
```

Page/component changes only affect that page/component. Locks:
`MapleStruct session lock <session> <scope> <param> --reason "<why>" --by "<name>"`; `unlock <id> --confirm` only on the
user's request. `BRAND-*` locks come from organisation rules and cannot be unlocked in a project.

## 5. Export and use

Each accept writes `design-system/`. To implement in code: link `tokens.css` and use `var(--ade-*)` custom properties;
`DESIGN.md` explains the system in words; `design-config.json` records the version, its hash and whether the user
confirmed it. `MapleStruct session export <session>` re-exports on demand.

Share with others (no personal preference data): `MapleStruct session share <session> <new-folder>`; the command refuses if
personal data would leak. A workspace's normal Gallery may contain the user's personal explanations — do not send it
around; use `share`.

## 6. Custom templates

Templates are JSON files in `<workspace>/templates/`. Validate: `MapleStruct templates <workspace>/templates --refs
<workspace>/design/references.json`. Then `MapleStruct session recommend <session>`. Each template needs original values
(no copied brand palettes) and sources for its ideas.
