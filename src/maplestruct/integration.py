"""Design-to-code file contract. The coding agent supplies a reviewed target-specific CSS mapping."""
from __future__ import annotations

import difflib
import hashlib
import json
import ntpath
import os
import re
import tempfile
from pathlib import Path

from . import htmlcontract, layout as LY, params, session, theme

CATEGORIES = ("token-only", "css-structure", "html-structure", "interaction", "business-logic")
# layout-structure (Phase 08.1): CSS generated from the approved head's structured layout through a host adapter in the mapping.
STYLE_CATEGORIES = ("token-only", "css-structure", "layout-structure")
PACKAGE_FILES = ("DESIGN.md", "tokens.json", "tokens.css", "design-config.json", "asset-manifest.json", "manifest.json")
ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples/order-desk"


class Refused(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def read(path):
    return json.loads(path.read_bytes())


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            file.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if path.exists():
            os.chmod(temp, path.stat().st_mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def swap(path, expected, data, *, _after_aside=None):
    """Compare-and-swap replace (Phase 05, D-063): write `data` only if `path` still hashes to `expected`.

    The current file is renamed aside first (atomic), its hash is checked AFTER it left the path, and the new content
    is hard-linked in, which fails if anyone re-created the path meanwhile. On any mismatch the original is put back
    (or, if the path was re-created, both versions are kept) and nothing is overwritten. Remaining window: a program
    that keeps the file open and writes into it in place after the check; the path is briefly absent during the swap.
    `_after_aside` is a test seam that runs between the rename and the check."""
    path = Path(path)
    aside = path.with_name(f".{path.name}.ade-{os.getpid()}-{os.urandom(4).hex()}.old")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, prefix=f".{path.name}.", suffix=".new") as file:
        temp = Path(file.name)
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    try:
        os.chmod(temp, path.stat().st_mode)
        os.replace(path, aside)
        if _after_aside:
            _after_aside()
        if sha(aside.read_bytes()) != expected:
            try:
                os.link(aside, path)
            except FileExistsError:
                raise Refused(f"concurrent edit of {path.name}; both versions kept (previous: {aside.name})") from None
            aside.unlink()
            raise Refused(f"{path.name} changed since it was checked; nothing written, existing edits kept")
        try:
            os.link(temp, path)
        except FileExistsError:
            raise Refused(f"{path.name} was re-created during the swap; kept it, previous version at {aside.name}") from None
        aside.unlink()
    finally:
        temp.unlink(missing_ok=True)


def local(root, name):
    """Only portable names; reject directory links/junctions and non-regular files."""
    parts = name.split("/")
    require(all(re.fullmatch(r"[a-zA-Z0-9][\w.-]*", p) and not p.endswith(".") and
                not ntpath.isreserved(p) for p in parts), f"invalid path: {name}")
    path = root
    for part in parts:
        path = path / part
        require(not path.is_symlink() and not path.is_junction(), f"linked path: {name}")
    require(path.resolve().is_relative_to(root.resolve()), f"path escapes root: {name}")
    require(not path.exists() or path.is_file(), f"not a regular file: {name}")
    return path


def separate(a, b):
    a, b = a.resolve(), b.resolve()
    require(not a.is_relative_to(b) and not b.is_relative_to(a), "review, preview and target must be disjoint")


def mapping(path):
    m = read(path)
    require(m["schema"] == "ade.target-mapping/1", "unsupported mapping")
    return m


def analyze(target, mapfile):
    m = mapping(mapfile)
    facts, unknown = [], list(m["unknown"])
    files = {}
    for item in m["evidence"]:
        name = item["file"]
        path = local(target, name)
        lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        hits = [next((i for i, line in enumerate(lines, 1) if s in line), None) for s in item["needles"]]
        if hits and all(hits):
            facts.append({k:item[k] for k in ("topic","finding")} | {"file":name, "lines":hits})
        else:
            unknown.append(f"{item['topic']}: expected source evidence missing ({name})")
    css_tokens = {}
    for name in sorted(set(m["previewFiles"]) | {e["file"] for e in m["evidence"]}):
        path = local(target, name)
        if path.is_file():
            files[name] = sha(path.read_bytes())
            if name.endswith(".css"):
                css_tokens[name] = sorted(set(re.findall(r"(--[\w-]+)\s*:", path.read_text(encoding="utf-8"))))
    return {"schema":"ade.project-profile/1", "project":m["project"], "baseline":m["baseline"],
            "detected":facts, "inferred":m["inferred"], "unknown":unknown, "files":files,
            "existingTokens":css_tokens, "protected":m["protected"], "defaultPolicy":"deny unlisted writes"}


def design(sdir, package, case):
    st = session.load(sdir)
    cfg = read(package / "design-config.json")
    require(not session.verify(st) and st["head"] == cfg["versionId"] and
            session.head_config(st) == cfg["config"] and session.version(st, st["head"])["sha256"] == cfg["sha256"],
            "design export does not match the current session head")
    manifest = read(package / "manifest.json")
    hashes = {f["path"]: f["sha256"] for f in manifest["files"]}
    sources = {name:sha((package/name).read_bytes()) for name in PACKAGE_FILES}
    require(all(sources[n] == hashes.get(n) for n in PACKAGE_FILES[:4]), "design package checksum mismatch")
    require((package/"tokens.css").read_text(encoding="utf-8") == theme.compile(cfg["config"])["css"],
            "exported tokens differ from the registry/compiler")
    for op in case["operations"]:
        require(op.get("scope") == case["scope"], "parameter outside requested scope")
    proposed = session.apply_ops(cfg["config"], case["operations"])
    conflicts = session.check_locks(st, proposed)
    # A free-form CSS rule cannot certify that a locked visual property is preserved.
    if any(c["category"] != "token-only" for c in case["changes"]):
        for lk in st["locks"] + st.get("brandLocks", []):
            scope = case["scope"]
            if scope == "global" or lk["scope"] == "global" or scope == lk["scope"] or scope.split(":")[0] != lk["scope"].split(":")[0]:
                conflicts.append({"lockId":lk["lockId"],"scope":lk["scope"],"param":lk["param"],
                                  "locked":lk["value"],"proposed":"CSS structure requires review"})
    if conflicts:
        raise session.LockConflict(conflicts)
    compiled = theme.compile(proposed)
    prefs = (sdir / st["paths"]["design"] / "preferences.json").resolve()
    sources["preferences.json"] = sha(prefs.read_bytes())
    sources["registry"] = sha(encoded(params.current()))
    sources["session.json"] = sha((sdir/"session.json").read_bytes())
    return ({"versionId":cfg["versionId"], "userConfirmed":session.confirmation(st, st["head"])["userConfirmed"],
             "config":proposed, "designDiff":session.diff(cfg["config"], proposed), "sources":sources}, compiled)


def style(case, change, surface, compiled, directory, before=b""):
    name = change["path"]
    require(change["category"] in STYLE_CATEGORIES, f"{change['category']}: requires separate host review; blocked")
    require(name.endswith(".css") and surface["scope"] == case["scope"], f"unmapped CSS scope: {name}")
    rules = ""
    if change["category"] in ("css-structure", "layout-structure"):
        if change["category"] == "css-structure":
            rules = local(directory, change["rules"]).read_text(encoding="utf-8")
        else:
            try:
                rules = LY.host_css(case["_config"].get("layout"), change["layout"])
            except LY.LayoutError as e:
                raise Refused(f"layout-structure: {e}") from None
        # Adapter inputs are reviewed project assets. This is a conservative resource veto, not a CSS sanitizer.
        require(not re.search(r"url\s*\(|@import|@font-face|@namespace|image-set\s*\(|/\*|\\|--ade-[\w-]+\s*:", rules, re.I),
                "external resources, token overrides and escaped rules require manual review")
        # Keep an input fragment inside its wrapper. Only media groups are required by this adapter.
        depth = 0
        for token in re.findall(r'''"[^"\n]*"|'[^'\n]*'|@[\w-]+|[{}"']''', rules):
            if token == "{":
                depth += 1
            elif token == "}":
                depth -= 1
            require(depth >= 0 and token not in ('"', "'") and
                    (not token.startswith("@") or token.lower() == "@media"), "invalid CSS fragment or at-rule")
        require(depth == 0, "unbalanced CSS fragment")
    if case["scope"] == "global":
        # A surface that already carries exactly this compiled token block (an earlier delivery) gets only the new rules.
        return ("" if compiled["css"] in before.decode("utf-8") else compiled["css"] + "\n") + rules
    selector = surface["selector"]
    require(re.fullmatch(r'(?:\.[a-z][\w-]*|main\[data-page="[\w-]+"\])', selector), "unsupported scope root")
    values = theme.css_vars(theme.build(theme.resolve(case["_config"], case["scope"])))
    # Scoped copies resolve tokens independently of the target's global state.
    variables = set(re.findall(r"var\((--ade-[\w-]+)", rules))
    variables.update(compiled["scoped"].get(case["scope"], {}))
    while True:
        deps = {s for k in variables for s in re.findall(r"var\((--ade-[\w-]+)", str(values[k]))}
        if deps <= variables:
            break
        variables |= deps
    declarations = "\n".join(f"  {k}: {values[k]};" for k in sorted(variables))
    return f"{selector} {{\n{declarations}\n}}\n@scope ({selector}) {{\n{rules}\n}}\n"


def template(case, change, surface, before, directory):
    """html-structure (Phase 05): a reviewed replacement template that keeps the business contract (htmlcontract)."""
    name = change["path"]
    require(surface.get("kind") == "html" and name.endswith(".html") and surface["scope"] == case["scope"],
            f"html-structure needs a mapped HTML surface in the case scope; blocked: {name}")
    after = local(directory, change["template"]).read_bytes()
    result = htmlcontract.check(before.decode("utf-8"), after.decode("utf-8"))
    require(result["ok"], f"template changes the business contract ({name}): " + "; ".join(result["violations"]))
    return after, result


def plan(target, mapfile, sdir, package, case_id, work):
    target, mapfile, sdir, package, work = [Path(p).resolve() for p in (target,mapfile,sdir,package,work)]
    for source in (target, sdir, package):
        separate(source, work)
    m = mapping(mapfile)
    case = m["cases"][case_id]
    require(not params.check_scope(case["scope"]), "unknown design scope")
    cfg, compiled = design(sdir, package, case)
    profile = analyze(target, mapfile)
    files, buffers, diff = [], {}, []
    for change in case["changes"]:
        name = change["path"]
        require(name in m["surfaces"] and name not in buffers and not any(
            name == p or name.startswith(p + "/") for p in m["protected"]), f"protected/unmapped file: {name}")
        surface = m["surfaces"][name]
        before = local(target, name).read_bytes()
        require(sha(before) == surface["sha256"], f"baseline differs, keep existing edits: {name}")
        entry = {"path":name, "category":change["category"]}
        if change["category"] == "html-structure":
            after, entry["contract"] = template(case, change, surface, before, mapfile.parent)
        else:
            css = style(dict(case, _config=cfg["config"]), change, surface, compiled, mapfile.parent, before)
            after = before + b"\n" + css.encode("utf-8")
        buffers[name] = (before, after)
        files.append(entry | {"before":sha(before), "after":sha(after)})
        diff.extend(difflib.unified_diff(before.decode().splitlines(True), after.decode().splitlines(True),
                                         fromfile="a/"+name,tofile="b/"+name))
    require(files, "empty change plan")
    proposal = {"schema":"ade.change-plan/1", "project":m["project"], "baseline":m["baseline"], "case":case_id,
                "scope":case["scope"], "specification":case["specification"], "acceptance":case["acceptance"],
                "risks":case["risks"], "testPlan":m["testPlan"], "files":files, "protected":m["protected"],
                "design":cfg,"mappingSha256":sha(mapfile.read_bytes()),"profileSha256":sha(encoded(profile))}
    work.mkdir(parents=True, exist_ok=False)
    for name, pair in buffers.items():
        for label, data in zip(("before","after"),pair):
            dest = local(work/label, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    (work/"project-profile.json").write_bytes(encoded(profile))
    (work/"plan.json").write_bytes(encoded(proposal))
    (work/"code.diff").write_bytes("".join(diff).encode())
    state = {"target":str(target),"mapfile":str(mapfile),"session":str(sdir),"package":str(package),
             "plan":sha(encoded(proposal)),"diff":sha((work/"code.diff").read_bytes()),"status":"planned"}
    atomic(work/"state.json", encoded(state))
    return proposal
