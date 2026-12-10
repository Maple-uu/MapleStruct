# Third-party notices

MapleStruct is licensed under the Apache License 2.0 (see `LICENSE` and `NOTICE` in this folder). Nothing from third
parties is bundled in this package.

## Not included in this package (optional, installed only on request)

`tools/js/package.json` and `package-lock.json` pin these packages with integrity hashes. They are **not bundled**.
They are needed only for browser checks, visual evaluation and online capture. Install them with the user's consent:
`npm ci --ignore-scripts` inside `tools/js`.

|Package|Version|Licence|Use|
|---|---|---|---|
|playwright-core|1.65.2|Apache-2.0 (Microsoft Corporation)|drives an already-installed Edge/Chrome|
|axe-core|4.14.1|MPL-2.0 (Deque Systems)|accessibility rules in the evaluation|

Their licence texts are installed with them (`tools/js/node_modules/<package>/LICENSE*`).

Also optional and not bundled, fetched only by the corresponding command: the UI UX Pro Max dataset
(ui-ux-pro-max-cli 2.15.0, MIT as declared in its package metadata; `maplestruct design uupm`), OpenDesign file formats
(open-design v0.27.3, Apache-2.0; `import-opendesign` / `export-opendesign`, file contract only) and Phosphor icons
(MIT; `maplestruct design asset-fetch`, which saves the licence next to each icon). OpenDesign Desktop is not used or
required.

## Included content

- Templates, preview app, Studio, icons and demo data were written for MapleStruct (icons: original path data; demo data:
  fictional).
- `assets/starter/references.json` and `research/*.json` contain **reference metadata** about public design
  documentation (title, URL, observations written in MapleStruct's own words, stated licence). No third-party text, code,
  images or fonts are copied. The referenced sites keep their own terms.
- Fonts: the templates name system font stacks only; no font files are shipped.
