<p align="center"><img src="docs/brand/maplestruct.svg" width="104" alt="MapleStruct logo: a maple leaf whose veins form a connected structure"></p>

<h1 align="center">MapleStruct</h1>

<p align="center"><b>Your people. Your agents. Your structure.</b></p>

<p align="center">An AI-native visual builder for functional management systems — for humans, AI agents, and hybrid teams.</p>

<p align="center"><a href="../../archive/refs/heads/main.zip"><b>⬇ Download ZIP</b></a> (no Git needed) · <a href="#quick-start">git clone</a> · <a href="README.zh-CN.md">中文</a> · <a href="docs/USER_GUIDE.md">User guide</a> · <a href="RELEASE_NOTES.md">Release notes</a> · <a href="SECURITY.md">Security</a> · <a href="CONTRIBUTING.md">Contributing</a> · <a href="LICENSE">Apache-2.0</a></p>

---

**Build the management system you need — fast, simple, and with few AI tokens.**

For companies, teams and individuals: describe your system in one sentence or pick modules, adjust it on a canvas, and export a working app with accounts, permissions, a database and workflows. No programming, no cloud account, no server to set up.

- **Fast.** One sentence or a few clicks creates a complete system (pages, record tables, forms, key figures, roles, workflows); one more click exports it.
- **Simple.** Edit everything on a canvas, choose who may see and change each part, and try it as any role before you approve it.
- **Few tokens.** The AI writes a short plan, never code; MapleStruct builds the rest. In the bundled example a plan of about 1,000 characters became a 5-page system and a 23-file app of about 470 KB. Starting points, modules and canvas edits use no AI at all.
- **Really works, honestly labelled.** Forms save records, figures are computed from them, and the server enforces permissions. Anything that still needs a connection or code is labelled as such.
- **Local.** Python 3.10+ and a browser. Nothing goes online unless you connect an AI service yourself.

**Who it is for:** small and medium-sized companies, departments, labs, studios and individuals who want a system of their own without hiring developers. Read the [known limitations](#known-limitations) before using it for sensitive data or many users.

<p align="center"><img src="docs/screenshots/en/builder.png" alt="The MapleStruct builder: page list, canvas with key figures, a records table, a form and a workflow, and the property panel"></p>

## Features

| | |
|---|---|
| **New system in one step** | Start from a template (small team, office & HR, lab, agent management, lab + agents, website) or choose from 28 modules, 22 of them fully working in the exported app |
| **Build with AI** | Describe it in a sentence; the AI picks and configures modules, tables and workflows, and the result is validated before it reaches your draft |
| **Visual canvas** | 24-column grid: drag, resize, multi-select, align, group, copy, undo/redo, free shapes, double-click to edit text |
| **Roles** | Who sees each page, section, element, column, field and button; who may change each table and form or handle each workflow step; preview as any role |
| **Workflows** | Task, person, agent, approval, condition, parallel and join steps |
| **Data** | Editable tables, Excel/CSV import with a dry run, figures and charts computed from records |
| **Styles** | 8 design styles (2 dark) for the whole system or one page; desktop, tablet and phone layouts |
| **Versions** | Drafts save automatically; only you approve a version; roll back any time |
| **Export** | A folder you start with a double-click: accounts, permissions, SQLite, workflows, import, usage records |

<table>
<tr><td width="50%"><img src="docs/screenshots/en/new-system.png" alt="New system dialog: describe it to the AI, or choose a starting point, account types and modules"></td>
<td width="50%"><img src="docs/screenshots/en/workflow.png" alt="Workflow designer: people and agent steps, a condition and an approval, with roles per step"></td></tr>
<tr><td><sub>New system: describe it, or choose a starting point and modules.</sub></td><td><sub>Workflow designer with roles per step.</sub></td></tr>
<tr><td><img src="docs/screenshots/en/try-it.png" alt="Try mode: the system is clickable; the workflow runs as a labelled simulation"></td>
<td><img src="docs/screenshots/en/styles.png" alt="Design styles: eight previews of the current page"></td></tr>
<tr><td><sub>Try it: navigation, tables, forms and a simulated workflow run.</sub></td><td><sub>Eight design styles, previewed on your own page.</sub></td></tr>
</table>

## Human, agent and hybrid management

- **People:** directory, projects, tasks, attendance, leave, bookings, purchases, inventory and tickets, each with status figures, an editable table, a form and, where useful, a calendar or chart. Tables can show each account only its own records.
- **Agents:** a registry of agents, models, skills, MCP servers and tools with capability matching; configuration, run logs, approvals, knowledge base, and usage and cost records that must state their source. MapleStruct **does not run or connect to agents by itself**: agent steps are recorded by a person, and simulated usage is labelled as simulated.
- **Hybrid:** work assigned to people or agents, and workflows that mix human, agent, approval and condition steps, each restricted to its roles.

## Visual editing

Pages are the navigation tabs. Elements (text, figures, tables, charts, forms, calendars, buttons, images, workflows …) snap to a 24-column grid without overlapping; decorative shapes can be placed freely. Tablet and phone layouts follow the desktop layout and can be adjusted. **Try it** turns the canvas into the working system.

## AI assistant and live preview

Ask in plain words: *"add an equipment booking page"*, *"only managers may edit inventory"*, *"build a complete repair-management system"*. The canvas jumps to the change and highlights it; one click undoes it. Every answer is checked against the format and safety rules before it is written.

**Why few tokens:** the AI returns a plan or small changes, never code or HTML. With elements selected, only those are sent; large systems are sent as an outline. Measured with the bundled stand-in answer for "build a repair-management system": request about 15,000 characters, answer about 1,000. Real models vary, and requests grow with the size of your system.

| Connection (you choose; none is preset) | How it is used |
|---|---|
| Claude Code, Codex (local CLI) | Your own subscription login, never an API key; stops if a request would be billed per API call; the AI gets no tools |
| OpenAI-compatible APIs | DeepSeek, Qwen, Kimi, Zhipu, Gemini, OpenAI, OpenRouter or any compatible address; key encrypted with Windows DPAPI |
| Anthropic API | Your own key, same rules |
| Local models | Ollama, LM Studio, vLLM or a custom local endpoint |
| Agent hosts (Skill) | Claude Code or Codex with the MapleStruct Skill take requests from the builder and return validated edits |

Each new destination asks for your consent and shows what is sent (your message and the draft). Automated tests use local stand-ins only, so your first real request is the first run against that service.

## Real functions and data

In the **exported app**, without writing code:

- forms save records to SQLite; tables search, sort, page, add, edit and delete;
- Excel (.xlsx) / CSV import: sheet and field mapping, append / update by key / replace, problems listed row by row before anything is written;
- figures (count, sum, average, filtered) and charts are recomputed from the records; unknown values show "—", never a made-up 0;
- workflows keep each item's step and history; approvals choose a branch;
- read-only binding to an external SQLite table or view (`python app.py link-sqlite`); usage records fed in as JSON (`python app.py usage-event`).

`python app.py check` and the builder's **Functional status** list anything that still needs a connection or code; `AI_HANDOFF.md` explains it to a developer or an AI.

## Quick start

You need **Python 3.10+** ([python.org](https://www.python.org/downloads/); on Windows tick *Add python.exe to PATH*) and **Microsoft Edge or Google Chrome**. Nothing else to install.

1. **Download:** click [**⬇ Download ZIP**](../../archive/refs/heads/main.zip), or the green **Code** button → **Download ZIP**. With Git:
   ```
   git clone https://github.com/Maple-uu/MapleStruct.git
   ```
   Versioned packages with SHA-256 checksums are on the [Releases](../../releases) page.
2. **Unzip** it anywhere (not needed after `git clone`).
3. **Start:** on Windows, double-click `Open-MapleStruct.cmd` (if Windows warns about a downloaded file, choose *Run*). On macOS / Linux: `python3 scripts/maplestruct.py design workspace open examples/admin-demo/design-session`
4. The builder opens with a demo system (synthetic data). Click **New system** to create your own.
5. **Propose as a version…** → approve it → **⋯ → Export approved app (.zip)**.

## Install, update and uninstall

- **Install:** unzip anywhere. Nothing is written outside the folder except your settings folders (below).
- **Update:** unzip the new version next to the old one, then copy your design session (`examples/admin-demo/design-session`, including `workspace/`) into it. Settings and AI connections are kept.
- **Uninstall:** delete the folder. To remove settings and encrypted keys too, delete `%APPDATA%\MapleStruct` and `%LOCALAPPDATA%\MapleStruct` (Windows) or `~/.config/maplestruct` and `~/.local/share/maplestruct`.

**As an Agent Skill for Claude Code or Codex:**
```
python tools/package_skill.py                     # → dist/maplestruct-skill-1.0.0/
dist/maplestruct-skill-1.0.0/install.ps1 -Agent claude -Project <your project>     # or: install.sh --host codex …
python <skill>/scripts/skill_manager.py update    --host claude --scope project --project <dir>
python <skill>/scripts/skill_manager.py uninstall --host claude --scope project --project <dir>
```
The installer verifies every file hash, never overwrites another skill and never changes host settings. `-Scope user -Yes` installs it for all your projects.

## Exported apps and deployment

1. Unzip the exported app and run `start.cmd` (Windows) or `sh start.sh`.
2. Use the one-time setup code shown in the console to create the administrator (password of 12+ characters).
3. Add accounts with `python app.py user NAME --role ROLE_ID`. Each account sees only what its role may see; the server refuses forbidden writes.
4. Data lives in `private/application.sqlite3`; back up the `private` folder.
5. The app listens on 127.0.0.1. For several users, put it behind an HTTPS reverse proxy and start it with `python app.py serve --origin https://your.host`.

## Known limitations

- Tested on Windows 11 with Microsoft Edge; macOS / Linux and Chrome should work but are not in the automated test runs.
- AI connections are tested only with local stand-ins. Results depend on your model; small local models may fail the format checks (nothing invalid is written).
- MapleStruct records agent steps and usage; it does not run or monitor agents.
- Data: built-in SQLite and read-only binding to an external SQLite table or view. Other databases, APIs and file attachments need code.
- Exported apps have basic accounts and permissions for small internal teams: no SSO, MFA, audit export or encrypted backups. Review before exposing one to the internet.
- The builder is a single-user local tool, not a multi-user web service.
- Internal identifiers keep the historical `ade` prefix (`ade.site/0.1`, `--ade-*`, "Generated by ADE" in generated design files); they do not appear in the interface.

## Roadmap

- Connectors for real agents, models and MCP servers, each authorised separately.
- More data sources (other databases, HTTP APIs) and file attachments.
- SSO, MFA, audit export and encrypted backups for exported apps; data migration between design versions.
- Automated test runs on macOS and Linux.
- Small interface fixes, e.g. long page names next to role badges in the page list.

## License

[Apache License 2.0](LICENSE) (`SPDX-License-Identifier: Apache-2.0`); see also [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Free to use, modify and distribute, including commercially. Exported apps contain MapleStruct runtime files under the same license (with a copy in their `LICENSES/` folder); your designs, data and handler code belong to you.
