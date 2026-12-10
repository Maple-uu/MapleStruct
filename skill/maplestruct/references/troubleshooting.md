# Troubleshooting

Run `MapleStruct doctor` first; it lists what is available and what is optional.

|Symptom|Cause|What to do|
|---|---|---|
|`python` not found|Python missing or not on PATH|Install Python 3.10+ (user's decision). On Windows try `py -3`.|
|`start` refuses: folder not empty|protects existing files|choose a new folder or ask the user|
|Screenshots `Skipped`|no Edge/Chrome found|fine for a first pass; the Gallery links live previews instead of images. Set `MapleStruct config set browser <path>` if installed elsewhere.|
|Screenshots `Failed`|the agent's command sandbox does not allow starting a browser (seen with Codex `workspace-write`)|the Gallery links live previews; the user can run `MapleStruct session shots <session>` in their own terminal. Do not edit the Gallery by hand.|
|`evaluate` / `capture` exit 3|Node.js or `tools/js` packages missing|optional. With the user's consent: install Node.js 18+, then in `<skill-dir>/tools/js` run `npm ci --ignore-scripts` (pinned versions in `package-lock.json`).|
|exit 5 "network is off"|online research not enabled|offer offline work; enable only if the user agrees (`MapleStruct config set network guarded`).|
|exit 4|Design Lock or brand lock conflict|nothing changed; report the lock and ask|
|exit 2 + `error`|invalid input or config|read the message; `MapleStruct config show` shows where a bad value came from|
|config key "ignored" in `config show`|a project config tried to set a user-level key|expected protection; set it at user level if the user wants|
|Gallery shows old candidates|page generated before a change|`MapleStruct session recommend <session>` rebuilds it|
|Preference not used|wrong scope/org/project, learning off, not eligible (test/synthetic data), or overridden by a lock|`MapleStruct profile show default --org … --project …` explains each item|
|Skill not listed by the host|installed in the wrong folder or host not reloaded|Claude Code: `/skills`, `/reload-skills`; Codex: `/skills`, restart. Check with `skill_manager.py status --project <dir>`.|
|`skill_manager` refuses update|files inside the skill were edited|move your edits out of the skill folder, or `update --force`|

Report what failed and what you did instead; never present a skipped check as passed.
