# Third-party notices

MapleStruct itself is licensed under the Apache License 2.0 (see `LICENSE` and `NOTICE`). This file lists everything
from third parties that MapleStruct uses, ships, or can fetch on request, and how each is licensed.

## Shipped in this release

**Nothing from third parties is bundled.** The program runs on the Python standard library. All code, templates,
design styles, the preview app, the icon set (`site/icons.js`, original path data), the MapleStruct logo and the demo
data (fictional) were written for this project.

Reference metadata: `research/sources.json`, `research/asset-sources.json` and
`examples/admin-demo/design/references.json` list public design documentation (title, URL, the licence it states)
with observations written in MapleStruct's own words. No third-party text, code, images or fonts are copied; the
referenced sites keep their own terms.

Fonts: the design styles name system font stacks only; no font files are shipped.

## Optional tools, not bundled

Installed only when you run `npm ci --ignore-scripts` in `tools/js` (versions and integrity hashes are pinned in
`tools/js/package-lock.json`). They are used for browser checks, screenshots and accessibility tests, never by the
builder or the exported apps.

| Package | Version | Licence | Use |
|---|---|---|---|
| playwright-core | 1.65.2 | Apache-2.0 (Microsoft Corporation) | drives an already-installed Edge / Chrome in tests |
| axe-core | 4.14.1 | MPL-2.0 (Deque Systems) | accessibility rules in tests |

Their licence texts are installed with them (`tools/js/node_modules/<package>/LICENSE*`). MPL-2.0 is a file-level
licence: it applies to axe-core's own files, which MapleStruct does not modify or redistribute.

`checks/management_e2e.py` uses openpyxl (MIT) if it is installed, only to create Excel test files.

## Optional sources, fetched only on request

These are recorded in `third_party/LOCK.json` (source, version, hash, licence, review) and are downloaded only when you
run the corresponding command. Nothing from them is in this release.

| Source | Licence | Command |
|---|---|---|
| UI UX Pro Max dataset (ui-ux-pro-max-cli 2.15.0) | MIT, as declared in its package metadata | `maplestruct design uupm` (reads a reviewed local copy) |
| OpenDesign file formats (open-design v0.27.3) | Apache-2.0 | `import-opendesign` / `export-opendesign`; only the file contract is implemented, OpenDesign itself is not used |
| Phosphor icons (@phosphor-icons/core 2.1.1) | MIT | `maplestruct design asset-fetch` (the licence file is saved next to each fetched icon) |

The development repository also contains a research-pipeline example that quotes rows of the UI UX Pro Max dataset. It
is not part of this release, because the upstream package ships no MIT notice that could be reproduced with it.

## Exported applications

Applications exported by MapleStruct contain only MapleStruct runtime files (Apache-2.0, with `LICENSES/` in each
app), your design and your data. They contain no third-party code.
