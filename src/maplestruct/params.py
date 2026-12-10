"""Design parameter registry: the adjustable surface of a MapleStruct design (templates, customization, preferences).

Phase 03.2 (D-051): the parameters are declared in ONE versioned data file, `registry/design-params.json`
(schema `ade.param-registry`). This module loads and validates it and exposes the views the rest of MapleStruct uses:

  SPEC[id]      full declaration (type, values/range, default, scopes, css mapping, control, validation, compat,
                lockable, a11y note, renderer adapter, visual weight)
  REGISTRY[id]  compatibility view (allowed values or "hex", default, scopable beyond global, label)
  DEFAULTS, ORDER, VISUAL_WEIGHT, STRUCTURAL, LEGACY, PAGES, COMPONENTS

Every parameter compiles to design tokens (theme.py), so tweaking never regenerates the site. Scopes: "global" |
"page:<id>" | "component:<id>"; a parameter lists the scope kinds it may be set at. `activate()` swaps the registry in
place (used for extensions and tests); `upgrade()` applies declared migrations to configs written for older registry
versions at READ time — stored versions are never rewritten, so their hashes stay valid.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import re

from .color import hex_to_rgb

REGISTRY_FILE = pathlib.Path(__file__).with_name("registry") / "design-params.json"
SCHEMA = "ade.param-registry"
TYPES = {"enum", "color", "integer"}
CONTROLS = {"enum": {"select", "segmented"}, "color": {"color"}, "integer": {"select", "range"}}
CSS_MODES = {"engine", "map", "value"}
SCOPE_KINDS = ("global", "page", "component")

META: dict = {}
SPEC: dict[str, dict] = {}
REGISTRY: dict[str, tuple] = {}
DEFAULTS: dict = {}
ORDER: list[str] = []
VISUAL_WEIGHT: dict[str, float] = {}
STRUCTURAL: list[str] = []
LEGACY: dict[str, str] = {}
LEGACY_MAPS: dict[str, dict] = {}
PAGES: list[str] = []
COMPONENTS: list[str] = []
_listeners = []


def _values(spec: dict) -> tuple | str:
    if spec["type"] == "color":
        return "hex"
    if spec["type"] == "integer":
        return tuple(range(spec["min"], spec["max"] + 1, spec.get("step", 1)))
    return tuple(spec["values"])


def validate_registry(reg: dict) -> list[str]:
    """Structural validation of a registry document (core or extended). Returns problems ([] = valid)."""
    p = []
    if reg.get("schema") != SCHEMA:
        p.append(f"schema must be {SCHEMA}")
    if not isinstance(reg.get("schemaVersion"), int) or not isinstance(reg.get("registryVersion"), int):
        p.append("schemaVersion and registryVersion must be integers")
    seen = set()
    ids = {e.get("id") for e in reg.get("params", [])}
    for e in reg.get("params", []):
        pid = e.get("id", "?")
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,31}", str(pid)):
            p.append(f"{pid}: id must be snake_case")
        if pid in seen:
            p.append(f"{pid}: duplicate id")
        seen.add(pid)
        t = e.get("type")
        if t not in TYPES:
            p.append(f"{pid}: type {t!r} not in {sorted(TYPES)}")
            continue
        if t == "enum" and (not isinstance(e.get("values"), list) or len(e["values"]) < 2 or len(set(map(str, e["values"]))) != len(e["values"])):
            p.append(f"{pid}: enum needs ≥2 distinct values")
        if t == "integer":
            if not all(isinstance(e.get(k), int) for k in ("min", "max")) or e["min"] >= e["max"] or e.get("step", 1) <= 0:
                p.append(f"{pid}: integer needs int min < max and a positive step")
                continue
        if (err := _check_value_spec(e, e.get("default"))):
            p.append(f"{pid}: default invalid ({err})")
        sc = e.get("scopes")
        if not sc or "global" not in sc or any(s not in SCOPE_KINDS for s in sc):
            p.append(f"{pid}: scopes must include 'global' and only use {SCOPE_KINDS}")
        if e.get("control") not in CONTROLS[t]:
            p.append(f"{pid}: control {e.get('control')!r} not valid for {t} ({sorted(CONTROLS[t])})")
        if not isinstance(e.get("visualWeight"), (int, float)) or e["visualWeight"] < 0:
            p.append(f"{pid}: visualWeight must be ≥ 0")
        css = e.get("css", {})
        if css.get("mode") not in CSS_MODES:
            p.append(f"{pid}: css.mode must be one of {sorted(CSS_MODES)}")
        elif css["mode"] == "map":
            if not css.get("vars"):
                p.append(f"{pid}: css map needs vars")
            for var, table in css.get("vars", {}).items():
                if not re.fullmatch(r"[a-z][a-z0-9-]*", var):
                    p.append(f"{pid}: css var name {var!r} invalid (no --ade- prefix, lowercase)")
                missing = [v for v in _values(e) if str(v) not in table]
                if missing:
                    p.append(f"{pid}: css map for {var} misses values {missing}")
        elif css["mode"] == "value":
            for var, fmt in css.get("vars", {}).items():
                if "{value}" not in str(fmt):
                    p.append(f"{pid}: css value template for {var} needs '{{value}}'")
        elif css["mode"] == "engine" and pid not in ENGINE_PARAMS:
            p.append(f"{pid}: css.mode 'engine' is reserved for parameters the theme engine computes; use map/value")
        for c in e.get("compat", []):
            if c.get("when", {}).keys() - ids or c.get("forbid", {}).keys() - ids:
                p.append(f"{pid}: compat rule refers to unknown parameters")
        if not isinstance(css.get("emitDefault", True), bool):
            p.append(f"{pid}: css.emitDefault must be boolean")
        if not isinstance(e.get("lockable", True), bool):
            p.append(f"{pid}: lockable must be boolean")
    for m in reg.get("migrations", []):
        if not isinstance(m.get("to"), int) or m["to"] > reg.get("registryVersion", 0):
            p.append(f"migration to {m.get('to')!r} is beyond registryVersion")
    return p


# Parameters whose tokens the theme engine derives in code (theme.py + engine.js). New parameters use map/value.
ENGINE_PARAMS = frozenset({"theme", "accent", "neutral", "font", "heading_font", "font_size", "spacing", "radius", "shadow", "density",
                           "nav", "card", "table", "chart", "icon", "motion", "layout", "nav_style", "heading", "button", "badge",
                           "backdrop"})


def _check_value_spec(spec: dict, value) -> str | None:
    t = spec["type"]
    if t == "color":
        try:
            hex_to_rgb(str(value))
        except ValueError:
            return f"{value!r} is not a hex colour"
        return None
    if t == "integer":
        if not isinstance(value, int) or isinstance(value, bool) or not spec["min"] <= value <= spec["max"] \
                or (value - spec["min"]) % spec.get("step", 1):
            return f"{value!r} not an integer in [{spec['min']}, {spec['max']}] step {spec.get('step', 1)}"
        return None
    if value not in spec["values"]:
        return f"{value!r} not in {list(spec['values'])}"
    vmin = spec.get("validation", {}).get("min")
    if vmin is not None and value < vmin:
        return f"{value!r} below minimum {vmin}"
    return None


def load(path=None, extensions=()) -> dict:
    """Read the core registry (+ optional extension documents that append parameters). Raises on invalid input."""
    reg = json.loads(pathlib.Path(path or REGISTRY_FILE).read_text(encoding="utf-8"))
    for ext in extensions:
        ext = json.loads(pathlib.Path(ext).read_text(encoding="utf-8")) if not isinstance(ext, dict) else ext
        reg = extend(reg, ext["params"])
    if (probs := validate_registry(reg)):
        raise ValueError("invalid parameter registry: " + "; ".join(probs))
    return reg


def extend(reg: dict, new_params: list[dict]) -> dict:
    out = copy.deepcopy(reg)
    out["params"] += copy.deepcopy(new_params)
    return out


def activate(reg: dict) -> None:
    """Make `reg` the live registry. Mutates the module views in place so every importer sees the change."""
    if (probs := validate_registry(reg)):
        raise ValueError("invalid parameter registry: " + "; ".join(probs))
    META.clear()
    META.update({k: v for k, v in reg.items() if k != "params"})
    SPEC.clear()
    SPEC.update({e["id"]: e for e in reg["params"]})
    ORDER[:] = [e["id"] for e in reg["params"]]
    REGISTRY.clear()
    REGISTRY.update({k: (_values(s), s["default"], s["scopes"] != ["global"], s["label"]) for k, s in SPEC.items()})
    DEFAULTS.clear()
    DEFAULTS.update({k: s["default"] for k, s in SPEC.items()})
    VISUAL_WEIGHT.clear()
    VISUAL_WEIGHT.update({k: s["visualWeight"] for k, s in SPEC.items()})
    STRUCTURAL[:] = [k for k, s in SPEC.items() if s.get("structural")]
    LEGACY.clear()
    LEGACY.update({k: v["param"] for k, v in reg.get("legacyKeys", {}).items()})
    LEGACY_MAPS.clear()
    LEGACY_MAPS.update({k: v["map"] for k, v in reg.get("legacyKeys", {}).items() if "map" in v})
    PAGES[:] = reg["scopes"]["page"]
    COMPONENTS[:] = reg["scopes"]["component"]
    for fn in _listeners:
        fn()


def on_change(fn) -> None:
    """Register a cache-clearing callback (theme.py uses it)."""
    _listeners.append(fn)


def current() -> dict:
    return {**copy.deepcopy(META), "params": [copy.deepcopy(SPEC[k]) for k in ORDER]}


def table(param: str):
    """Engine lookup table declared for a parameter (registry css.table)."""
    return SPEC[param]["css"]["table"]


def check_scope(scope: str) -> str | None:
    if scope == "global":
        return None
    kind, _, name = scope.partition(":")
    if kind == "page" and name in PAGES:
        return None
    if kind == "component" and name in COMPONENTS:
        return None
    return f"unknown scope {scope!r} (global | page:{'|'.join(PAGES)} | component:{'|'.join(COMPONENTS)})"


def check_value(param: str, value) -> str | None:
    if param not in SPEC:
        return f"unknown parameter {param!r}"
    err = _check_value_spec(SPEC[param], value)
    return f"{param}: {err}" if err else None


def scope_allowed(param: str, scope: str) -> bool:
    return scope.partition(":")[0] in SPEC[param]["scopes"]


def check_op(op: dict) -> list[str]:
    """op = {scope, param, value}; value None removes an override (not allowed at global scope)."""
    p = []
    scope, param, value = op.get("scope", "global"), op.get("param"), op.get("value")
    if (e := check_scope(scope)):
        p.append(e)
    if param not in SPEC:
        return p + [f"unknown parameter {param!r}"]
    if scope != "global" and not scope_allowed(param, scope):
        p.append(f"{param} is global-only (cannot be set at {scope})" if SPEC[param]["scopes"] == ["global"]
                 else f"{param} cannot be set at {scope} (allowed: {', '.join(SPEC[param]['scopes'])})")
    if value is None:
        if scope == "global":
            p.append(f"cannot remove global {param}")
    elif (e := check_value(param, value)):
        p.append(e)
    return p


def check_compat(params: dict) -> list[str]:
    """Declared cross-parameter constraints: {"when": {p: [values]}, "forbid": {q: [values]}, "reason": ...}."""
    out = []
    for pid in ORDER:
        for c in SPEC[pid].get("compat", []):
            if all(params.get(k) in v for k, v in c["when"].items()) and any(params.get(k) in v for k, v in c["forbid"].items()):
                out.append(f"incompatible: {c['when']} with {c['forbid']} — {c.get('reason', '')}")
    return out


def normalize(params: dict) -> dict:
    """Fill defaults, map legacy keys, normalise hex case. Raises ValueError on invalid values."""
    out = dict(DEFAULTS)
    for k, v in params.items():
        if k in LEGACY:
            k, v = LEGACY[k], LEGACY_MAPS[k].get(str(v).lower(), v) if k in LEGACY_MAPS else v
        if k not in SPEC:
            continue
        if (e := check_value(k, v)):
            raise ValueError(e)
        out[k] = v.lower() if SPEC[k]["type"] == "color" else v
    return out


def upgrade(config: dict) -> dict:
    """Return a copy of a design config migrated to the live registry version (read-time; never written back).
    Migration steps: {"to": n, "renameParam": {old: new}, "renameValue": {param: {old: new}}, "dropParam": [..]}."""
    have = config.get("registryVersion", 1)
    steps = [m for m in META.get("migrations", []) if m["to"] > have]
    if not steps:
        return config
    cfg = copy.deepcopy(config)
    buckets = [cfg.get("global", {})] + list(cfg.get("pages", {}).values()) + list(cfg.get("components", {}).values())
    for m in sorted(steps, key=lambda s: s["to"]):
        for b in buckets:
            for old, new in m.get("renameParam", {}).items():
                if old in b:
                    b[new] = b.pop(old)
            for prm, ren in m.get("renameValue", {}).items():
                if prm in b and str(b[prm]) in ren:
                    b[prm] = ren[str(b[prm])]
            for prm in m.get("dropParam", []):
                b.pop(prm, None)
    cfg["registryVersion"] = META["registryVersion"]
    return cfg


def distance(a: dict, b: dict) -> float:
    """Visually weighted share of parameters that differ (VISUAL_WEIGHT). Used for diversity: two templates that
    differ only in colour and type size end up close together; a different page composition counts the most."""
    a, b = normalize(a), normalize(b)
    return round(sum(VISUAL_WEIGHT[k] for k in REGISTRY if a[k] != b[k]) / sum(VISUAL_WEIGHT.values()), 4)


def structural_differences(a: dict, b: dict) -> list[str]:
    a, b = normalize(a), normalize(b)
    return [k for k in STRUCTURAL if a[k] != b[k]]


# Phase 08: named groups for mixing designs ("A's colours + B's navigation + C's tables"). Layer names come from each
# parameter's registry `layer` field, so extension parameters join their layer automatically; the component groups
# below bundle a component's look with its structure. Unknown names are an error, never silently ignored.
COMPONENT_GROUPS = {
    "colors": ["theme", "accent", "neutral", "backdrop"], "type": ["font", "heading_font", "font_size", "heading"],
    "shape": ["radius", "shadow"], "spacing": ["spacing", "density"], "nav": ["nav", "nav_style"], "cards": ["card"],
    "buttons": ["button", "badge"], "table": ["table", "table_layout"], "kpi": ["kpi_style"], "chart": ["chart", "chart_style"],
    "form": ["form_layout"], "calendar": ["calendar_view"], "icons": ["icon"],
}
GROUP_ALIASES = {"colours": "colors", "color": "colors", "colour": "colors", "fonts": "type", "typography": "type",
                 "navigation": "group:nav", "tables": "group:table", "charts": "group:chart", "forms": "form", "kpis": "kpi",
                 "figures": "kpi", "style": "visual", "components": "component"}


def layers() -> dict:
    """{layer: [param, ...]} in registry order (visual / layout / component / interaction)."""
    out = {}
    for k in ORDER:
        out.setdefault(SPEC[k].get("layer", "component"), []).append(k)
    return out


def groups() -> dict:
    """Every name `expand` accepts besides single parameter ids."""
    return {**layers(), **{g: [k for k in ks if k in SPEC] for g, ks in COMPONENT_GROUPS.items()}}


def expand(names) -> list[str]:
    """Parameter ids for a list of parameter ids, layer names or component-group names (order kept, no duplicates).
    A bare name that is also a parameter id ("nav", "table", "layout", "chart") means that one parameter (Phase 03
    behaviour); prefix "group:" / "layer:" for the bundle, e.g. "group:nav" = nav + nav_style, "layer:layout"."""
    g, out = groups(), []
    for n in names:
        n = GROUP_ALIASES.get(n, n)
        if n.startswith(("group:", "layer:")) and n.split(":", 1)[1] in g:
            ks = g[n.split(":", 1)[1]]
        elif n in SPEC:
            ks = [n]
        elif n in g:
            ks = g[n]
        else:
            raise ValueError(f"unknown parameter or group {n!r}; groups: {sorted(g)}")
        out += [k for k in ks if k not in out]
    return out


def registry_json() -> dict:
    """What the Studio / JS engine receive: per parameter its values, default, scopes, control, label and css spec."""
    out = {}
    for k in ORDER:
        s = SPEC[k]
        e = {"values": REGISTRY[k][0] if s["type"] != "color" else "hex", "default": s["default"], "scopable": REGISTRY[k][2],
             "label": s["label"]}
        e.update({"type": s["type"], "scopes": s["scopes"], "control": s["control"], "group": s["group"], "css": s["css"]})
        e["layer"] = s.get("layer", "component")
        if s.get("compat"):
            e["compat"] = s["compat"]
        if s["type"] == "integer":
            e.update({"min": s["min"], "max": s["max"], "step": s.get("step", 1)})
        if not s.get("lockable", True):
            e["lockable"] = False
        out[k] = e
    return out


# Optional extension registries (os.pathsep-separated JSON files that append parameters) — e.g. a project's own
# parameters, without editing the core file. Invalid extensions make the import fail loudly (no silent fallback).
activate(load(extensions=[e for e in os.environ.get("ADE_PARAM_EXTENSIONS", "").split(os.pathsep) if e]))
