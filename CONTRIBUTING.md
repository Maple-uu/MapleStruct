# Contributing to MapleStruct

Thank you for helping. Issues and pull requests are welcome once the repository is public.

## Licence of contributions

MapleStruct is licensed under the Apache License 2.0. Unless you state otherwise, any contribution you intentionally
submit is licensed under the same terms (Apache-2.0, section 5). Only submit work you have the right to contribute.
Do not add third-party code, fonts, icons or images without recording their source and licence in
`THIRD_PARTY_NOTICES.md`; only licences compatible with Apache-2.0 distribution can be accepted.

## Set up

- Python 3.10 or newer. The program uses the standard library only; please keep it that way.
- For browser checks: Node.js 18+, Microsoft Edge or Google Chrome, and `npm ci --ignore-scripts` in `tools/js`
  (read `tools/js/package.json` first).

## Test

```
python -m unittest discover -s tests
python checks/builder_e2e.py        # real browser; AI steps use local stand-ins (no network, no cost)
python checks/workspace_e2e.py
python checks/management_e2e.py
```

Tests must not touch your real settings: point `MAPLESTRUCT_CONFIG_HOME` and `MAPLESTRUCT_DATA_DIR` at temporary
folders when you run anything by hand. Browser checks work on copies under `.sandbox/` and write results to
`checks/results/` (both git-ignored).

## Ground rules

- **Text is data.** Everything a user or an AI writes is rendered as plain text; links stay limited to in-site,
  http(s) and mailto. Keep new components inside the document validator (`src/maplestruct/site.py`).
- **No credentials in designs, front-end code, exports or logs.** Keys belong in the encrypted user configuration.
- **Honest status.** A component that needs a connection or code must say so through the functional component contract
  (`src/maplestruct/deployment/contract.py`); simulated data must stay labelled as simulated.
- **Users approve designs.** Code and tests never approve a version on the user's behalf outside a sandbox copy.
- **Generated files are regenerated, not edited** (`design-system/`, previews, Gallery, Studio state).
- Keep changes focused, add tests for behaviour changes, and describe what you verified (unit tests, browser checks,
  screenshots) in the pull request.

## Reporting security problems

Please do not open a public issue; see [SECURITY.md](SECURITY.md).
