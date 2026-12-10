"""Runtime configuration and portable paths (Phase 07, D-072).

MapleStruct is a local, single-user skill. Its installation directory holds only code and bundled resources; everything the
user creates lives elsewhere so that updating or uninstalling the skill never touches it:

  user data   dataDir   preference profiles (<dataDir>/profiles/<profile>.json)      default: platform data dir
  cache       cacheDir  downloaded/derived caches                                  default: platform cache dir
  temporary   tempDir   scratch workspaces                                         default: <system temp>/maplestruct
  designs     workspace design workspaces, relative to the project directory     default: maplestruct-design

Precedence (highest first); every effective value records where it came from:
  1. command-line flags           (`--config-set key=value` on any `maplestruct design` command, or a command's own flag)
  2. environment                  MAPLESTRUCT_DATA_DIR, MAPLESTRUCT_CACHE_DIR, MAPLESTRUCT_TEMP_DIR, MAPLESTRUCT_PROFILE, MAPLESTRUCT_PROFILE_DATA_CLASS,
                                  MAPLESTRUCT_NETWORK, MAPLESTRUCT_PREFERENCE_WEIGHT, MAPLESTRUCT_WORKSPACE, MAPLESTRUCT_ORG, MAPLESTRUCT_PROJECT, MAPLESTRUCT_CONTEXT,
                                  MAPLESTRUCT_NODE, MAPLESTRUCT_BROWSER
  3. project config               <project>/.maplestruct/config.json            (UNTRUSTED: may come with a cloned repository)
  4. user config                  <configHome>/config.json              (configHome: MAPLESTRUCT_CONFIG_HOME or platform dir)
  5. built-in defaults

A project config can only set project-level keys (workspace, org, project, context, preferenceWeight). It can never
move user data, choose the profile, enable the network or point at executables; such keys are ignored and reported.
A workspace from the project config must stay inside the project directory. Profile ids are restricted to
[A-Za-z0-9._-] (they become file names). Paths in user config / environment must be absolute (`~` is expanded).

Identity: `profile` is a local label for whose preferences to use, not an authenticated identity.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import tempfile

SCHEMA = "ade.config/1"
PROFILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
ID_RE = PROFILE_RE

# key: (type, allowed in project config, environment variable, help)
KEYS = {
    "dataDir": ("path", False, "MAPLESTRUCT_DATA_DIR", "user data: preference profiles"),
    "cacheDir": ("path", False, "MAPLESTRUCT_CACHE_DIR", "caches"),
    "tempDir": ("path", False, "MAPLESTRUCT_TEMP_DIR", "temporary workspaces"),
    "profile": ("id", False, "MAPLESTRUCT_PROFILE", "local profile id (a label, not an authenticated identity)"),
    "profileDataClass": ("enum:real,synthetic,test", False, "MAPLESTRUCT_PROFILE_DATA_CLASS",
                         "class of the default profile store (real for the user; synthetic/test for demos and tests)"),
    "network": ("enum:off,guarded", False, "MAPLESTRUCT_NETWORK", "online research: off (default) or guarded (local filtering proxy)"),
    "preferenceWeight": ("weight", True, "MAPLESTRUCT_PREFERENCE_WEIGHT", "share of the ranking score given to preferences (0–0.5)"),
    "workspace": ("relpath", True, "MAPLESTRUCT_WORKSPACE", "design workspace, relative to the project directory"),
    "org": ("id", True, "MAPLESTRUCT_ORG", "organisation id for preference scoping"),
    "project": ("id", True, "MAPLESTRUCT_PROJECT", "project id for preference scoping"),
    "context": ("id", True, "MAPLESTRUCT_CONTEXT", "site context, e.g. finance-backend"),
    "node": ("path", False, "MAPLESTRUCT_NODE", "Node.js executable (optional browser checks)"),
    "browser": ("path", False, "MAPLESTRUCT_BROWSER", "Edge/Chrome executable (optional browser checks)"),
}


class ConfigError(ValueError):
    pass


def _legacy(new: pathlib.Path, old: pathlib.Path) -> pathlib.Path:
    """Versions before MapleStruct 1.0 used the folder name ADE (ade): an existing old folder keeps being used until a new
    one exists, so saved settings and connections are not lost by the rename."""
    return old if not new.exists() and old.exists() else new


def _platform_dirs(env):
    home = pathlib.Path(env.get("USERPROFILE") or env.get("HOME") or pathlib.Path.home())
    if sys.platform == "win32":
        local = pathlib.Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        roaming = pathlib.Path(env.get("APPDATA") or home / "AppData" / "Roaming")
        bases = {"config": (roaming, ()), "data": (local, ("data",)), "cache": (local, ("cache",))}
        names = ("MapleStruct", "ADE")
    else:
        bases = {"config": (pathlib.Path(env.get("XDG_CONFIG_HOME") or home / ".config"), ()),
                 "data": (pathlib.Path(env.get("XDG_DATA_HOME") or home / ".local" / "share"), ()),
                 "cache": (pathlib.Path(env.get("XDG_CACHE_HOME") or home / ".cache"), ())}
        names = ("maplestruct", "ade")
    return {k: _legacy(base.joinpath(names[0], *sub), base.joinpath(names[1], *sub)) for k, (base, sub) in bases.items()}


def config_home(env=None) -> pathlib.Path:
    env = os.environ if env is None else env
    v = env.get("MAPLESTRUCT_CONFIG_HOME")
    return pathlib.Path(os.path.expanduser(v)) if v else _platform_dirs(env)["config"]


def defaults(env=None) -> dict:
    env = os.environ if env is None else env
    d = _platform_dirs(env)
    return {"dataDir": str(d["data"]), "cacheDir": str(d["cache"]), "tempDir": str(pathlib.Path(tempfile.gettempdir()) / "maplestruct"),
            "profile": "local", "profileDataClass": "real", "network": "off", "preferenceWeight": 0.20,
            "workspace": "maplestruct-design", "org": None, "project": None, "context": None, "node": None, "browser": None}


def _check(key, value, *, source):
    kind = KEYS[key][0]
    if value is None:
        return None
    if kind == "path":
        p = pathlib.Path(os.path.expanduser(str(value)))
        if not p.is_absolute():
            raise ConfigError(f"{key} must be an absolute path ({source})")
        return str(p)
    if kind == "relpath":
        p = pathlib.PurePath(str(value))
        if p.is_absolute() or ".." in p.parts or str(value).strip() in ("", "."):
            raise ConfigError(f"{key} must be a relative path inside the project, without '..' ({source})")
        return str(value)
    if kind == "id":
        if not isinstance(value, str) or not ID_RE.match(value):
            raise ConfigError(f"{key} must match [A-Za-z0-9][A-Za-z0-9._-]{{0,63}} ({source})")
        return value
    if kind.startswith("enum:"):
        allowed = kind[5:].split(",")
        if value not in allowed:
            raise ConfigError(f"{key} must be one of {allowed} ({source})")
        return value
    if kind == "weight":
        from .templates import check_pref_weight
        if isinstance(value, str):
            try:
                value = float(value)
            except ValueError:
                raise ConfigError(f"{key} must be a number ({source})") from None
        try:
            return check_pref_weight(value)
        except ValueError as e:
            raise ConfigError(f"{e} ({source})") from None
    raise ConfigError(f"unknown type for {key}")


def _read(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise ConfigError(f"cannot read config {path}: {e}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"config {path} must be a JSON object")
    return data


def project_config_path(project_dir) -> pathlib.Path:
    root = pathlib.Path(project_dir)
    return _legacy(root / ".maplestruct" / "config.json", root / ".ade" / "config.json")


def user_config_path(env=None) -> pathlib.Path:
    return config_home(env) / "config.json"


def resolve(project_dir=None, cli: dict | None = None, env=None) -> dict:
    """Effective configuration: {values, sources, ignored, files}. Invalid values raise ConfigError (never silently
    fall back), except keys a project config is not allowed to set, which are ignored and reported."""
    env = os.environ if env is None else env
    values, sources, ignored = defaults(env), {k: "default" for k in KEYS}, []
    files = {"user": str(user_config_path(env)), "project": None}
    layers = []
    u = _read(user_config_path(env))
    if u is not None:
        layers.append(("user-config", u))
    if project_dir is not None:
        pp = project_config_path(project_dir)
        files["project"] = str(pp)
        p = _read(pp)
        if p is not None:
            layers.append(("project-config", p))
    layers.append(("env", {k: env[spec[2]] for k, spec in KEYS.items() if spec[2] in env}))
    layers.append(("cli", dict(cli or {})))
    for name, data in layers:
        for k, v in data.items():
            if k in ("schema", "note"):
                continue
            if k not in KEYS:
                ignored.append({"key": k, "source": name, "reason": "unknown key"})
                continue
            if name == "project-config" and not KEYS[k][1]:
                ignored.append({"key": k, "source": name, "reason": "a project config cannot set user-level keys "
                                "(user data, profile, network, executables): it may come from an untrusted repository"})
                continue
            values[k] = _check(k, v, source=name)
            sources[k] = name + (f":{KEYS[k][2]}" if name == "env" else "")
    if project_dir is not None:
        ws = (pathlib.Path(project_dir) / values["workspace"]).resolve()
        root = pathlib.Path(project_dir).resolve()
        if root != ws and root not in ws.parents:
            raise ConfigError("workspace resolves outside the project directory")
        values["workspaceDir"] = str(ws)
    return {"schema": SCHEMA, "values": values, "sources": sources, "ignored": ignored, "files": files}


def profile_store(cfg: dict, profile: str | None = None) -> pathlib.Path:
    pid = profile or cfg["values"]["profile"]
    if not PROFILE_RE.match(pid):
        raise ConfigError("invalid profile id")
    return pathlib.Path(cfg["values"]["dataDir"]) / "profiles" / f"{pid}.json"


def set_user(key: str, value, env=None) -> pathlib.Path:
    """Write one key to the user config (MapleStruct's own file, never a host agent's configuration)."""
    if key not in KEYS:
        raise ConfigError(f"unknown key {key}")
    v = _check(key, value, source="cli")
    path = user_config_path(env)
    data = _read(path) or {"schema": SCHEMA}
    if v is None:
        data.pop(key, None)
    else:
        data[key] = v
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def parse_sets(items) -> dict:
    out = {}
    for it in items or []:
        k, sep, v = it.partition("=")
        if not sep or k not in KEYS:
            raise ConfigError(f"--config-set expects key=value with a known key, got {it!r}")
        out[k] = v
    return out
