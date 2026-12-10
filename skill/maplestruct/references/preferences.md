# Design preferences — details

Preferences make recommendations fit the user better over time. They are local, explainable and revocable.

## Principles

- Evidence comes only from the **user's own, explicit** statements or choices, recorded with their agreement.
- Not evidence: your (the agent's) suggestions or approvals, tests, demo runs, accessibility or technical fixes,
  unconfirmed or rejected designs, one-off tweaks. Never record them as the user's taste.
- One choice never becomes a strong preference; repeated signals raise confidence. Explicit statements apply at once.
- Brand locks, Design Locks and accessibility minimums always win over preferences.
- Default influence on ranking: 20 % (`preferenceWeight`, allowed 0–0.5). Without preference data the ranking is
  exactly the standard one. One candidate may be an *exploration* pick (deliberately different).

## Scopes

|Scope|Meaning|Needs|
|---|---|---|
|`user`|all the user's projects|—|
|`context`|a kind of site, e.g. `finance-backend`|`--context`|
|`project`|this project|org + project (`--session <session>` supplies both)|
|`page:<page>`|one page of this project|org + project|
|`component:<component>`|one component of this project|org + project|

Narrower scopes win over wider ones. Preferences never cross organisations unless the user turns that on.

## Recording a stated preference (the normal path)

1. Understand the request; map it to a parameter and value (`MapleStruct feedback params`). If unsure, ask.
   Examples: "紧凑的表格" → `density=compact` on `component:table` (only tables, not every row in the product);
   "整体紧凑一些" → `density=compact` on `project`; "不要太圆的角" → `radius=small` (or `--dislike` on `radius=large`);
   "订单页用斑马纹" (lasting) → `table=zebra --scope page:orders`.
2. Decide scope from the words ("当前项目" → project, or a page/component of it; "以后所有项目" → user). Page and
   component scopes always belong to the current project. If unclear, ask.
3. Preview: `MapleStruct feedback note --param density --value compact --scope component:table --session <session> --reason "<their words>"`.
   Nothing is written. Show the `preview` sentence; ask "Save this as a lasting preference?"
4. Only after a clear yes: same command plus `--yes`. Report `summary`, and the `undo` command.

If the user only wants a change now ("this time make it compact"), use `session propose` instead — no preference.

## Feedback from the Gallery / Studio

The pages build a JSON draft and offer "Copy for your agent" / download. When the user pastes it: save it to a temp
file, run `MapleStruct feedback add default <file> --dry-run`, summarise `wouldRecord` for the user, and run without
`--dry-run` only after they agree. You can also pipe it: `... feedback add default - < file`.

## Viewing and controlling

```
MapleStruct profile show [default] [--org O --project P --context C]     what is used, with confidence and evidence; what is not, and why
MapleStruct profile revoke default --event F-00012                         undo one recorded event
MapleStruct profile revoke default --param density --level project --org O --project P
MapleStruct profile correct default --param density --value comfortable --level project --org O --project P
MapleStruct feedback list [default] [--eligible-only]
MapleStruct feedback learning default off|on                               stop / resume learning from choices
MapleStruct feedback delete default F-00012
MapleStruct feedback reset default --confirm                               delete all events (asks for --confirm)
MapleStruct feedback export default <file>
```

`default` = the configured profile store (`<dataDir>/profiles/<profile>.json`; see configuration.md). It is created on
the first saved preference. Use `MapleStruct start ... --no-profile` or `session recommend --no-profile` to see the ranking
without personalisation.

## Identity, honestly

The profile id (default `local`) is a **local label, not a login**. `source: user` means *the agent says the user
said it* — it is not authenticated. A confirmation in the terminal is not authentication. Separate profiles and
org/project scopes keep preferences apart for convenience; they are **not a security boundary** between people who
share an operating-system account. Anyone with access to the data folder can read or change it.
