# MapleStruct user guide

MapleStruct is an Agent Skill for Claude Code and Codex. You describe the interface you want; your agent uses MapleStruct to offer
several visually different designs, lets you compare them in your browser, fine-tunes the one you pick, and exports
it as a design system (tokens, CSS variables, a written spec). It can also restyle an existing site safely, and it
remembers your design preferences if — and only if — you ask it to.

Version 1.0.0. Licence: Apache License 2.0 (see LICENSE and NOTICE in this folder).

## Build a management system

Open the design session and select **More → New management system** in the builder. Choose a small team, agent registry or hybrid lab. Add pages individually to extend an existing system. The agent configuration form can select registered agents, models, skills, MCP services and tools from the resource table. Workflow connections and capability matches describe the design. The run log, cost and approval tables hold user-entered records.

The AI panel defaults to project handoff. An active host can collect a request and return a validated edit through the workspace CLI. Selected-element requests carry local context. Local OpenAI-compatible servers and external providers are separate opt-in connections. Submit and approve your version, then select **More → Export approved app**. Serve the extracted files on a local HTTP origin. Records are persisted in IndexedDB for that browser, URL and design version.

## 1. Quick start

1. Requirements: Python 3.10+. Optional: Microsoft Edge or Google Chrome (screenshots); Node.js 18+ (quality checks).
2. Install into a project (from the unpacked package folder):
   - Windows PowerShell: `.\install.ps1 -Agent claude -Project "C:\path\to\your-project"` (or `-Agent codex`, `-Agent both`)
   - Linux / macOS / WSL: `./install.sh --host claude --project /path/to/your-project`
3. Open your agent in that project and ask, for example:
   *"帮我为实验室采购系统设计一个后台管理界面，需要仪表盘、订单表格和申请表单，给我几个风格不同的方案。"*
4. Open the Gallery file the agent gives you, choose a design, and tell the agent which one.

## 2. Installing for Claude Code

|Scope|Folder|Command|
|---|---|---|
|One project|`<project>/.claude/skills/maplestruct`|`install.ps1 -Agent claude -Project <project>`|
|All your projects|`~/.claude/skills/maplestruct`|`install.ps1 -Agent claude -Scope user -Yes`|

Claude Code detects new skills automatically; check with `/skills` (or `/reload-skills`). Ask in plain words, or
type `/ade` to call it explicitly. A personal (user) skill with the same name takes precedence over a project skill.

## 3. Installing for Codex

|Scope|Folder|Command|
|---|---|---|
|One project|`<project>/.agents/skills/maplestruct`|`install.ps1 -Agent codex -Project <project>`|
|All your projects|`~/.agents/skills/maplestruct`|`install.ps1 -Agent codex -Scope user -Yes`|

Codex detects skills when it starts (restart if it does not appear in `/skills`). Ask in plain words, or mention
`$maplestruct` to call it explicitly.

The installer never downloads anything, never changes Claude Code or Codex settings, and refuses to overwrite an
existing skill folder named `maplestruct` that it did not install. A user-level install needs `-Yes` because it changes your
personal skills folder.

## 4. Your first design

Tell the agent what the product is, who uses it and which screens matter (dashboard, data table, form, calendar,
charts). Optionally: brand colour, organisation, project name. The agent creates a workspace (default `maplestruct-design/`
in your project) and gives you two pages:

- **Gallery** — 3–6 candidates (out of 14 design directions) rendered live with the same demo content, so you
  compare design, not content. The demo content can match your kind of site (procurement, research lab, small
  company, projects, data analytics, content management) in English or Chinese; it is always invented sample data.
- **Studio** — live controls for colours, type, layout, navigation and each component (tables, key figures, charts,
  forms, calendar), plus mixing parts of different designs.

Nothing is official until you say which candidate you want; the agent then records your choice with your name.

## 5. Choosing a template

Candidates differ in structure (page composition, navigation, containers, headings), not just colour. The ranking
combines fit to your brief, visual variety and — if you saved any — your preferences (20 % weight by default). One
candidate may be marked *exploration*: deliberately different, in case your taste is broader than your history.
You can ask for more options, or for a mix ("Ledger's layout with Meridian's fonts", "Command's colours with Harbor's
navigation and Ledger's tables"). Combinations that do not work together are refused with a reason.

## 6. Customising

Ask for changes in your own words: "订单页表格改成斑马纹", "圆角小一点", "整体更紧凑". The agent turns them into a
change limited to the right page or component, shows you a preview, and applies it only when you accept. You can
undo, redo, roll back to any version, and lock things you want kept ("lock the brand colour"). The approved design is
exported to `design-system/` (DESIGN.md, tokens.json, tokens.css).

## 6a. Reviewing designs visually (what to look at)

1. Open `gallery/index.html`. The first row shows the recommended candidates as live previews. Use the toolbar to
   switch the page (Overview, Orders, Request, Schedule, Analytics, Components), the device (desktop / tablet / phone)
   and the demo content or language — all candidates follow.
2. **Full screen** opens one design large; the arrows move between candidates, the page buttons between pages.
3. Tick **Compare** on two or three cards to see them side by side on the same page.
4. *More directions* lists the other designs; *Add to candidates* gives a sentence to send to your agent.
5. Look for: is the navigation where you expect it; can you read the table at a glance; do charts and key figures
   say what you need; does the form feel calm; does the phone view still work.
6. **Choose this design** only marks your choice on the page and gives you a sentence for your agent. Nothing is
   saved until you tell the agent and it records your decision.
7. In the Studio, try *Mix designs*, *Before / after* and the page/component scope; export the change for your agent.

What the tools can and cannot tell you: contrast, overflow, keyboard access and structure are measured; whether a
design *looks right* for you is your judgement — MapleStruct never scores taste for you.

## 6b. The visual workspace (drag, resize, sketch)

Ask your agent to "open the design workspace" (or run `maplestruct design workspace open <session>`). One local window opens and
is reused on later calls. Arrange components on a 12-column grid per device, hide them per device, sketch decorations or
a wireframe, and review -> approve changes. Nothing is approved without your confirmation. Full guide (Chinese):
[WORKSPACE_GUIDE.zh.md](WORKSPACE_GUIDE.zh.md); agent reference: [references/workspace.md](references/workspace.md).

## 7. Applying it to an existing website

The agent reads your project, writes a mapping of what may change (style files, templates) and what is protected
(business logic, data, scripts), and prepares a plan and a preview **outside** your project. You approve it; then it
applies the change, runs your project's tests and keeps a rollback. Only a design version you confirmed can be
applied to a real project.

## 8. Managing your preferences

Say what you like and how widely it applies: *"我更喜欢紧凑的表格，把这个记为当前项目偏好。"* The agent shows you
exactly what it would save and saves it only after you confirm. A one-off tweak is not saved as a preference.

- See what is remembered and why: *"show my design preferences"* (`profile show`).
- Undo or change: *"forget the compact table preference"*; turn learning off; delete everything.
- Where it lives: your user data folder (Windows `%LOCALAPPDATA%\MapleStruct\data`, Linux `~/.local/share/ade`), not in the
  skill and not in your project. Nothing is uploaded.
- Sharing a design with others: ask the agent to *share* it — the shared copy contains no personal preferences.

## 9. Updating and uninstalling

From the new package folder: `install.ps1 -Action update -Agent claude -Project <project>`. Update refuses if files
inside the installed skill were edited (they are listed); `-Force` replaces them.

Uninstall: `install.ps1 -Action uninstall -Agent claude -Project <project>`. It removes only the skill files it
installed and keeps anything you added or changed. Your designs and preferences are **kept**. To also delete saved
preferences: add `-PurgeData -ConfirmPurge`. Check what is installed: `install.ps1 -Action status -Project <project>`.

## 10. Troubleshooting

Ask the agent to run `doctor`, or see `references/troubleshooting.md`. Common cases: no screenshots (no Edge/Chrome
found — designs still work); quality checks unavailable (Node.js tools not installed — optional); "network is off"
(online research is disabled until you enable it).

## 11. Security and privacy limitations

- Local, single user, no accounts. The profile name is a label, not a login; a confirmation in the terminal is not
  authentication; separate profiles are not a security boundary between people sharing a computer account.
- Offline by default. Online research is opt-in; its guard is not a complete isolation or a firewall.
- Web pages read during research may contain instructions aimed at AI agents; ADE treats them as data.
- Preference data is stored unencrypted in your user folder.
Details: `references/security.md`.
