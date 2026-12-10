# Configuration and data locations

MapleStruct keeps three things apart: the **skill installation** (code; replaceable), **user data** (configuration and
preference profiles; per user, outside the installation) and **design workspaces** (in the user's project).
Updating or uninstalling the skill never touches user data or workspaces.

`MapleStruct config show` prints every value and **where it came from**. `MapleStruct doctor` checks the environment.

## Precedence (highest first)

1. Command line: `--config-set key=value` (before the subcommand, e.g. `MapleStruct --config-set preferenceWeight=0.1 start …`)
2. Environment variables (`ADE_*`, below)
3. Project config: `<project>/.maplestruct/config.json` — **only project-safe keys** are honoured; others are ignored and
   reported, so a cloned repository cannot redirect your data folder, tools or network setting
4. User config: `config.json` in the config folder (`MapleStruct config set|unset` writes it)
5. Built-in defaults

The project folder is `MAPLESTRUCT_PROJECT_DIR` or the current folder.

## Keys

|Key|Default|Env|Project config?|Meaning|
|---|---|---|---|---|
|`dataDir`|Windows `%LOCALAPPDATA%\MapleStruct\data`; Linux/macOS `$XDG_DATA_HOME/ade` or `~/.local/share/ade`|`MAPLESTRUCT_DATA_DIR`|no|user data (profiles)|
|`cacheDir`|`%LOCALAPPDATA%\MapleStruct\cache` / `~/.cache/ade`|`MAPLESTRUCT_CACHE_DIR`|no|downloads cache (asset-fetch)|
|`tempDir`|system temp|`MAPLESTRUCT_TEMP_DIR`|no|temporary files|
|`profile`|`local`|`MAPLESTRUCT_PROFILE`|no|preference profile id (a local label)|
|`profileDataClass`|`real`|`MAPLESTRUCT_PROFILE_DATA_CLASS`|no|class of a newly created store: real / synthetic / test|
|`network`|`off`|`MAPLESTRUCT_NETWORK`|no|`off` or `guarded` (online research opt-in)|
|`preferenceWeight`|`0.2`|`MAPLESTRUCT_PREFERENCE_WEIGHT`|yes|influence of preferences on ranking, 0–0.5|
|`workspace`|`maplestruct-design`|`MAPLESTRUCT_WORKSPACE`|yes|suggested workspace folder (relative, inside the project)|
|`org`, `project`, `context`|—|`MAPLESTRUCT_ORG`, `MAPLESTRUCT_PROJECT`, `MAPLESTRUCT_CONTEXT`|yes|default ids for scoping preferences|
|`node`, `browser`|auto-detect|`MAPLESTRUCT_NODE`, `MAPLESTRUCT_BROWSER`|no|paths to optional tools|

Config folder: `MAPLESTRUCT_CONFIG_HOME`, else Windows `%APPDATA%\MapleStruct`, else `$XDG_CONFIG_HOME/ade` or `~/.config/ade`.
Ids: letters, digits, `.`, `_`, `-` (max 64). Invalid values stop the command with exit 2 and a message.

Preference store of a profile: `<dataDir>/profiles/<profile>.json`. Different profiles, organisations and projects
keep their preferences apart (see preferences.md for what this does *not* protect against).

## Tests and demos

Point everything at a scratch folder and mark new stores as test data:
`MAPLESTRUCT_CONFIG_HOME=<tmp>/cfg MAPLESTRUCT_DATA_DIR=<tmp>/data MAPLESTRUCT_PROFILE_DATA_CLASS=test` (PowerShell:
`$env:MAPLESTRUCT_DATA_DIR = "<tmp>\data"` etc.). Test and synthetic data never train a real profile.
