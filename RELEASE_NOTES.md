# MapleStruct 1.0.0

**Your people. Your agents. Your structure.** The first release of MapleStruct, an AI-native visual builder for
functional management systems — for humans, AI agents, and hybrid teams. Licensed under Apache-2.0.

## Highlights

- **New system in one step**: choose a starting point (small team, office & HR, lab management, agent management,
  lab + agents, website, or your own modules), account types and modules, and get a complete, editable system.
- **Build with AI**: describe a system in one sentence; the AI assembles it from the same working modules. The result
  is validated before it reaches your draft and can be undone in one step.
- **Visual canvas** with grid layout, free-form shapes, roles per element, a workflow designer, 8 design styles and
  desktop / tablet / phone layouts.
- **Exported apps that work**: accounts, server-side permissions, SQLite records, Excel / CSV import, figures and charts
  computed from data, workflows with history, usage and cost records.
- **Human, agent and hybrid management** modules, with honest status labels for everything that still needs a connection
  or code.

## Download and verify

| File | Contents |
|---|---|
| `MapleStruct-1.0.0.zip` | the program, examples, tests, documentation, `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md` |
| `SHA256SUMS.txt` | SHA-256 of the ZIP |

Check the download before unzipping:

```
certutil -hashfile MapleStruct-1.0.0.zip SHA256          # Windows
sha256sum -c SHA256SUMS.txt                              # macOS / Linux
```

## Install

Python 3.10+ and Edge or Chrome; nothing else. Unzip, then double-click `Open-MapleStruct.cmd` (Windows) or run
`python3 scripts/maplestruct.py design workspace open examples/admin-demo/design-session`. Update and uninstall steps
are in the [README](README.md#install-update-and-uninstall).

## Verified for this release

On Windows 11 with Microsoft Edge, from the unzipped release in a clean folder:

| Check | Result |
|---|---|
| Unit tests | 286 passed (14 skipped: optional parts not present, such as a local TLS test key) |
| Builder end-to-end (editing, roles, styles, new system, AI assistant with a local stand-in) | 88 / 88 |
| Workspace end-to-end | 34 / 34 |
| Management acceptance (team, agent and hybrid systems: build, import, approve, export, run, log in as each role, workflows, restart) | 56 / 56 |
| Agent Skill: package, release check, install for Claude Code and Codex, verify, run, update, uninstall (isolated project) | passed |

Not tested: real AI services (local stand-ins only) and a real Claude Code / Codex session loading the Skill.

## Known limitations

- AI connections were tested with local stand-ins only, not against real AI services.
- Agents are recorded, not executed or monitored; usage can be simulated for demos and is always labelled.
- Tested on Windows 11 + Edge only.
- The exported app is a basic framework for small internal teams (no SSO, MFA, audit export or encrypted backups).

See the full list in the [README](README.md#known-limitations) and the changes in the [CHANGELOG](CHANGELOG.md).
