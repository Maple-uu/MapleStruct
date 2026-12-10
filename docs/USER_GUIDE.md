# MapleStruct user guide

中文版（更详细）：[USER_GUIDE.zh.md](USER_GUIDE.zh.md). The interface is available in Chinese and English (**⋯ → Interface language**).

## Open and close

- Windows: double-click `Open-MapleStruct.cmd`. Double-clicking again reuses the open editor.
- Other systems: `python scripts/maplestruct.py design workspace open examples/admin-demo/design-session`
- Stop: `python scripts/maplestruct.py design workspace stop examples/admin-demo/design-session`

The first start turns the demo pages (a research lab, synthetic data) into an editable system. Every change is saved as a **draft** after 0.7 s; drafts never become versions on their own.

## New system

Click **New system** (top left). Two ways:

**Generate with AI.** Describe the system in a sentence, for example *"Equipment repair: staff report faults, managers approve, technicians record the fix and the cost; accounts for admin, manager and technician"*, then click **Build with AI**.
- Uses the connection chosen in the AI assistant panel (your own login or key). If none is enabled yet, the panel opens so you can choose one; nothing is sent automatically.
- The AI picks and configures modules, adds record tables (fields, statuses) and workflows where needed, and sets what each role can see and edit.
- The new system replaces the current draft. The assistant panel lists what changed; **Undo this change** restores the previous draft.

**Choose modules yourself.**
1. **Starting point**: small team, office & HR, lab management, agent management, lab + agents, website, or your own selection. It pre-selects recommended modules and roles.
2. **System name** and **account types** (admin, manager, employee, researcher, agent operator, read-only viewer).
3. **Modules**, grouped as business, people & attendance, AI agents and website. Modules tagged **design** still need some code (for example a static list); all others work in the exported app as they are.
4. **Create.** Every records module gets a header, key figures per status, an editable records table, a form that writes to that table, and a calendar / status chart when the table has a date or status field.

Add, remove and reorder pages at any time, or ask the AI: *"add an inventory page that only managers can edit"*.

## Edit

- **Text**: double-click any text; Enter confirms, Esc cancels.
- **Pages**: left panel → Pages → New page (basic, management, attendance & leave, public pages).
- **Insert**: elements (text, key figure, table, chart, form, button, image …), decorative shapes and section templates; click or drag onto the canvas.
- **Layout**: elements snap to a 24-column grid and never overlap; shapes can be placed freely. Shift-click or drag a box to multi-select; align, distribute and group in the right panel. Ctrl+C / Ctrl+V, Ctrl+Z / Ctrl+Shift+Z.
- **Devices**: desktop, tablet and phone layouts; the latter two are derived automatically and can be adjusted.
- **Themes**: **Design style** shows your page in 8 styles; apply to the whole system or one page.

## Roles

1. Person icon (**Everyone**) → **Set up roles…**: add standard roles or your own, with sample accounts and a start page per role.
2. **Who can see**: pages, sections, elements, table columns, form fields, buttons. None ticked = everyone.
3. **Who can change data**: tables and forms (add, edit, delete records); workflow steps (**who handles this step**).
4. **View as** a role to preview: hidden parts fade in design mode and disappear in **Try** mode.

In the editor this is a preview. The exported app enforces the same rules on the server for every account.

## Try

**Try it** makes the system clickable: navigation, search, filters, paging, form validation and submission (into the page's sample data only), and a simulated workflow run (not saved; no agent is called). Esc returns to editing.

## Data

- **⋯ → Edit data table…**: fields and initial records.
- **⋯ → Import Excel / CSV…**: choose sheet, target table, field mapping and mode (append, update by key, replace). The check runs first and lists problem rows; import only when it is clean. Undoable.
- **Key figures and charts**: choose table, statistic and optional filter. Unknown values show "—", never 0.

## Versions and export

1. **Propose as a version…** creates a pending change; only you can approve it, and it can be rolled back.
2. **⋯ → Export approved app (.zip)**, unzip, run `start.cmd` (or `sh start.sh`). The console shows the address and a one-time setup code for the first administrator (password of 12+ characters).
3. More accounts: `python app.py user NAME --role ROLE_ID` in the app folder.
4. Data lives in `private/application.sqlite3`; back up the `private` folder regularly.
5. `python app.py check` lists what still needs a connection or code; `AI_HANDOFF.md` explains it to a developer or an AI.

The exported app is meant for a single machine or an internal network. For use by several people put it behind an HTTPS reverse proxy. Connecting real agents, models or private databases needs your explicit setup; MapleStruct never connects them for you.

## Component status

**⋯ → Functional status…** lists every component as *implemented*, *needs connection*, *needs code* or *invalid*, and jumps to it. Unfinished buttons show **Not implemented** on the page instead of pretending to work. Details: [FUNCTIONAL_COMPONENTS.zh.md](FUNCTIONAL_COMPONENTS.zh.md).
