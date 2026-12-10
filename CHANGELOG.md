# Changelog

## 1.0.0 (2026-12-09)

First public release under the name **MapleStruct**.

### New

- **New system** dialog (top bar): choose a starting point (small team, office & HR, lab management, agent management, lab + agents, website, or your own module list), a name and account types, then create a complete system in one step.
- **Build with AI**: describe a system in one sentence; the AI returns a plan of modules and roles, and the local module composer builds the pages. The result is validated before it reaches the draft and can be undone in one step. The AI can also add modules to an existing system.
- **Module composer** (`src/maplestruct/compose.py`): records modules (custom table, form, editable list, key figures per status, calendar, status chart), workflow modules, and ready-made recipes for leave, bookings, purchases, inventory and tickets. Forms without a target get their own table and an admin inbox; buttons without a link lead to the next page.
- The module list marks modules that still contain design-only parts, computed from the functional component contract.
- Icon and favicon (`docs/brand/`).
- Licensed under the **Apache License 2.0**: `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md` in the release, the
  Skill package (`license: Apache-2.0`) and every exported application (`LICENSES/`, with a licence note in its
  README.txt).
- README with screenshots of the real interface, CONTRIBUTING, release notes.

### Changed

- Renamed to MapleStruct: Python package `maplestruct`, command `scripts/maplestruct.py`, launcher `Open-MapleStruct.cmd`, Agent Skill `maplestruct`, environment variables `MAPLESTRUCT_*`, user folders `MapleStruct` (Windows) / `maplestruct` (Linux, macOS), project config `.maplestruct/config.json`.
- Settings saved by earlier versions in `ADE` / `ade` / `.ade` folders are still read when no MapleStruct folder exists yet.
- Key-figure notes name the status they count; AI change summaries show page names instead of ids.
- The table property panel explains sample data versus the exported app's database (it referred to an internal phase).
- The Agent Skill's description now covers building management systems.
- The research-pipeline example is no longer part of the release (it quotes a third-party dataset whose upstream
  package ships no licence notice to reproduce).

### Kept for compatibility

- Document and file formats keep their ids (`ade.site/0.1`, `ade.app-spec/1`, …), the design engine keeps its `--ade-*` CSS variables and internal namespaces. Existing designs and exported apps keep working.
