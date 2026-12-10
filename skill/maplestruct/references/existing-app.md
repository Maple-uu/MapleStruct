# Applying a design to an existing website or app

Goal: change only the visual layer of the user's project, with a reviewable plan, a preview the user approves, their
own regression tests, and a rollback. MapleStruct never edits the target before approval and never touches business logic.

## Preconditions

- An approved, **user-confirmed** design version (`MapleStruct session status <session>` → `confirmation.userConfirmed: true`).
  An imported or demo baseline is refused for real projects.
- The target is under version control and clean (so every change is attributable and reversible).
- You have read the target's code and tests with your own tools.

## 1. Mapping (written by you, reviewed by the user)

A JSON mapping describes what MapleStruct may touch: the target root, surfaces (`kind: css` style files, `kind: html`
templates), the route or component root for each surface, **protected files** (server code, data, scripts), pinned
file hashes, and the acceptance commands (the project's own tests). Record what you detected, what you inferred and
what is unknown. Ask the user about anything that is unknown.

## 2. Plan → preview → review

```
MapleStruct integrate analyze <target> <mapping.json>
MapleStruct integrate plan <target> <mapping.json> <session> <design-system> <case> <work-dir>
MapleStruct integrate preview <work-dir> <new-preview-dir>
MapleStruct integrate review <work-dir> <before.png> <after.png>
```

`<work-dir>` is a new folder **outside** the target. The plan lists every file with hashes, the design version, the
scope and a diff. HTML template changes must keep the business contract (placeholders, forms, fields, links, ids,
labels, ARIA, text) — scripts, inline styles and event handlers are refused. A lock conflict exits 4.
Render the original and the preview with disposable data and compare screenshots before asking the user.

## 3. Approval (the user's)

The user runs `MapleStruct integrate approve <work-dir>` themselves (it shows the review id and target and asks), or
`reject`. Do not approve for them.

## 4. Apply → test → keep or roll back

```
MapleStruct integrate apply <work-dir>
(run the project's own tests: functional, roles, persistence, viewports, keyboard, axe)
MapleStruct integrate record <work-dir> <results.json>      # top-level status: Passed | Failed | Skipped | Blocked
MapleStruct integrate rollback <work-dir>                   # if tests crash or the user wants to undo
```

A non-passing `record` restores the changed files automatically. Rollback refuses if someone edited the files
afterwards (it never overwrites later work). Keep `<work-dir>` until the user closes the review.

## Stop and ask when

- a change needs routes, scripts, data or server code; a protected file would change;
- the target is dirty or its files no longer match the pinned hashes;
- tests fail for reasons you cannot attribute to the visual change.
