# MapleStruct — Adaptive Design Engine skill (release candidate)

An Agent Skill for **Claude Code** and **Codex** that designs and restyles web interfaces: it recommends visually
different templates, lets you compare and fine-tune them in your browser, exports a design system, applies it to an
existing site with preview/approval/rollback, and remembers design preferences only when you ask.

- `maplestruct/` — the skill (one source for both hosts). Start with `maplestruct/USER_GUIDE.md`.
- `install.ps1` (Windows) / `install.sh` (Linux, macOS, WSL) — install, update, verify, uninstall.

```powershell
.\install.ps1 -Agent claude -Project C:\path\to\your-project      # Claude Code, this project only
.\install.ps1 -Agent codex  -Project C:\path\to\your-project      # Codex, this project only
.\install.ps1 -Action status -Project C:\path\to\your-project
```
```sh
./install.sh --host both --project /path/to/your-project
```

Requirements: Python 3.10+. Optional: Edge or Chrome (screenshots); Node.js 18+ and `npm ci --ignore-scripts` in
`maplestruct/tools/js` (browser quality checks, online research). Works offline; online research is opt-in.

Your designs live in your project; your preferences and settings live in your user data folder. Updating or
uninstalling the skill keeps both.

Licence: Apache License 2.0 — see `maplestruct/LICENSE` and `maplestruct/NOTICE`. Third-party notices: `maplestruct/THIRD_PARTY_NOTICES.md`.
Integrity: every file of `maplestruct/` is listed with its SHA-256 in `maplestruct/MANIFEST.json`; the installer verifies it.
