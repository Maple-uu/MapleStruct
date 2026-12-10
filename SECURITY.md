# Security and privacy

What MapleStruct 1.0.0 actually protects, and where its limits are. 中文：[docs/SECURITY.zh-CN.md](docs/SECURITY.zh-CN.md).

## Reporting a problem

Please report security problems privately to the maintainer (for example through GitHub's private vulnerability reporting on this repository) rather than in a public issue.

## Supported versions

| Version | Security fixes |
| --- | --- |
| 1.0.x | Yes |
| Older development builds | No |

## What a release contains

Each release is checked before it is packed: no keys, tokens, passwords, private keys, databases, logs, design-session
drafts, AI conversations or personal paths. The release tool refuses to build when its privacy scan finds a match and
packs only the files listed in `MANIFEST.json`. `SHA256SUMS.txt` lets you confirm the ZIP you downloaded is the one
that was published. Test fixtures contain only synthetic values (for example a test password and a fake key header).

## Local editor

- Listens on `127.0.0.1` only and checks Host / Origin against DNS rebinding and cross-site requests.
- The start link carries a one-time random token, exchanged for an HttpOnly, SameSite=Strict cookie; every write also needs a CSRF header and accepts JSON only.
- This protects a local session. It is **not multi-user authentication**.
- The API is a fixed list of design operations: no arbitrary commands, no arbitrary paths. Static files are served only from the session's own folder, with path-traversal checks.
- Writes compare versions (ETag), so a stale window cannot overwrite changes made elsewhere.
- Edits are saved as a draft. A version only becomes official when you approve it yourself, and it can be rolled back; neither the AI nor the tests can approve on your behalf.

## System documents (`ade.site/0.1`)

- All text is shown as plain text (`textContent`), never as HTML.
- Links may only point to pages of the site, `http(s)` or `mailto`.
- Images: PNG / JPEG / WebP only, content-checked, stored locally under a hash name.
- Drawn shapes allow a limited set of path commands; theme CSS is filtered.
- In the editor, "who can see / who can edit" is a design and a preview. The real checks happen in the exported app.

## Exported app

- Passwords are salted PBKDF2; sessions are HttpOnly cookies stored in the app database and expire after 8 hours; login and first-time setup are rate-limited per IP.
- On first start only the holder of the one-time setup code shown in the console can create the administrator; the setup entry then closes. Other accounts are created by an administrator on the server.
- The server trims data per account: an account receives only the pages, components, columns and records it may see (including "only my own records"). Every write is checked against `editRoles` and workflow-step roles, and against the data version.
- Writes need a custom header and a matching Origin. The app listens on 127.0.0.1; for use by several people put it behind an HTTPS reverse proxy (`--origin`).
- Uploaded Excel / CSV files are parsed with the standard library: legacy .xls, DTD / entity declarations and zip bombs are rejected, row counts are limited, formulas are read as their saved values and never evaluated.
- Database connections, API keys and other credentials are never written into designs, front-end code, export packages or logs. Binding an external database is done by the deployment administrator on the server, read-only.
- Usage and cost records must state their source and cost type; simulated records are always marked as simulated and cannot pass for real bills or real connections.
- **Limits:** a basic authentication and permission framework for small internal teams. No single sign-on, multi-factor authentication, audit export, encrypted backups or automatic security updates. Have it reviewed before exposing it outside your network.

## AI assistant

- Starts only fixed programs (the official local Claude Code or Codex command) with fixed arguments. A request can only supply message text, model name and connection settings.
- **The AI has no tools.** Claude Code runs with `--tools ""`, `--safe-mode`, `--strict-mcp-config`, `--no-session-persistence`; Codex runs in a read-only sandbox with user configuration, rules, commands, files, browser, web search and plugins disabled. Any tool call stops the run. Both run in an empty temporary folder.
- **Subscription login only.** API-key environment variables are removed from the child process (by name; values are never read). Claude Code stops before the first request if its `apiKeySource` is not `none`; Codex runs only when `codex login status` shows a ChatGPT login. `--bare` (API-key only) is never used.
- **API keys** are write-only, encrypted with Windows DPAPI in the user configuration folder, bound to the address entered with them (changing the address voids the key), sent only over https (or to the local machine), and shown only as their last four characters.
- **Addresses** must be https (http is allowed for this machine and the local network); redirects are not followed.
- **AI answers are data.** They are merged, then validated (plain text, safe links, known elements, unique ids); an invalid answer gets one retry and is otherwise discarded. A valid change is written to the draft only, as one undo step. When the AI generates a whole system it returns a plan of modules and roles; the local module composer builds the pages, and the result passes the same validation.
- **Consent first.** Each new destination needs your consent; the consent card says what is sent (your message and the current draft), where, and who charges for it.

## Network and local data

- Online research, page capture and asset downloads are off by default. When enabled they go through a local filtering proxy and may reach allowed addresses only.
- Drafts, AI conversations and run records, preferences and API keys stay on your machine: in the design session's `workspace/` folder or the user configuration folder, both git-ignored.
- All example data is synthetic.

## Known limits

- Tested on Windows with Microsoft Edge.
- The AI assistant sends your draft to the AI service you choose; the interface says so.
- Claude Code / Codex with a subscription login: if you distribute a product built on this, check the providers' terms on third-party use of subscription logins first.
