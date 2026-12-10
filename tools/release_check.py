#!/usr/bin/env python3
"""Release-candidate check for the MapleStruct skill package and for shared outputs (Phase 07, D-076).

  python tools/release_check.py dist/maplestruct-skill-<v> [--report OUT_DIR]           full package check
  python tools/release_check.py <folder> --mode share [--report OUT_DIR]          shared Gallery / exported design

Checks (each Passed / Failed, with findings):
  skill-format     SKILL.md front matter per the Agent Skills spec: name (1–64, a-z0-9 and single hyphens, equals the
                   folder name), description (1–1024), compatibility (≤500), license present; body < 500 lines;
                   relative links in SKILL.md resolve inside the skill
  manifest         every file listed in maplestruct/MANIFEST.json exists with the recorded sha256; no unlisted files
  paths            no symlinks, no '..', no absolute or odd names
  file-types       only text/code types the skill needs (.md .py .json .js .mjs .css .html .ps1 .sh .txt, LICENSE, NOTICE)
  forbidden-files  keys/certificates, .env, cookies, databases, node_modules, __pycache__, .git, .ade-data,
                   design sessions, install records
  secrets          private-key blocks, common API-token shapes, bearer headers
  local-paths      absolute paths into a user's home or a non-system drive folder (machine-specific)
  emails           e-mail addresses other than reserved example domains
  personal-data    feedback stores (ade.feedback-store/1), real-class profiles, pages marked ade-personal
  size             package < 5 MB, any file < 1 MB
  notices          THIRD_PARTY_NOTICES.md, LICENSE and NOTICE present (package mode)
This is a pattern scan: it finds known shapes of sensitive data, not every possible leak.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys

TEXT = {".md", ".py", ".json", ".js", ".mjs", ".css", ".html", ".ps1", ".sh", ".txt"}
FORBIDDEN_NAME = re.compile(r"(\.key|\.pem|\.p12|\.pfx|\.crt|\.der|\.sqlite3?|\.db|\.har|\.log)$|^\.env|^id_(rsa|ed25519|ecdsa)|"
                            r"cookie|^session\.json$|^\.maplestruct-install\.json$|credential", re.I)
FORBIDDEN_DIR = {"node_modules", "__pycache__", ".git", ".ade-data", "profiles", ".maplestruct", ".ade"}   # session.json files are caught by name
SECRETS = [("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
           ("openai/anthropic-style key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}")),
           ("github token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
           ("aws access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
           ("slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
           ("bearer header", re.compile(r"Authorization:\s*Bearer\s+[A-Za-z0-9._-]{16,}", re.I))]
LOCAL_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+(?!Program Files|Windows|ProgramData|path[\\/]to[\\/])(?:[\\/]?[^\s\"'<>|*?]+){1,}"
                        r"|/home/[a-z_][a-z0-9_-]*/|/Users/[A-Za-z][^/\s]*/|/mnt/[a-z]/")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
EMAIL_OK = re.compile(r"@(example\.(org|com|net)|[a-z0-9.-]*\.example|[a-z0-9.-]*\.test|localhost)$", re.I)
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def front_matter(text: str):
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return None, text
    end = text.find("\n---", 4)
    if end < 0:
        return None, text
    raw, body = text[4:end], text[end + 4:].lstrip("\r\n")
    data, key = {}, None
    for line in raw.splitlines():
        if not line.strip():
            continue
        if line.startswith((" ", "\t")) and key:
            k, _, v = line.strip().partition(":")
            if not isinstance(data.get(key), dict):
                data[key] = {}
            data[key][k.strip()] = v.strip().strip('"\'')
            continue
        k, _, v = line.partition(":")
        key = k.strip()
        data[key] = v.strip().strip('"\'') if v.strip() else {}
    return data, body


def check(root: pathlib.Path, mode="package") -> dict:
    root = root.resolve()
    files = [p for p in root.rglob("*")]
    res = {}

    def add(name, findings):
        res[name] = {"status": "Passed" if not findings else "Failed", "findings": findings[:50], "count": len(findings)}

    skill = root / "maplestruct" if mode == "package" else None
    if mode == "package":
        f = []
        sm = skill / "SKILL.md"
        if not sm.is_file():
            f.append("maplestruct/SKILL.md missing")
        else:
            text = sm.read_text(encoding="utf-8")
            fm, body = front_matter(text)
            if fm is None:
                f.append("SKILL.md has no YAML front matter starting on line 1")
            else:
                name, desc = fm.get("name", ""), fm.get("description", "")
                if not (isinstance(name, str) and 1 <= len(name) <= 64 and NAME_RE.match(name)):
                    f.append(f"name {name!r} violates the naming rule")
                if name != skill.name:
                    f.append(f"name {name!r} does not match folder {skill.name!r}")
                if not (isinstance(desc, str) and 1 <= len(desc) <= 1024):
                    f.append(f"description length {len(desc) if isinstance(desc, str) else '?'} not in 1..1024")
                if "compatibility" in fm and not (isinstance(fm["compatibility"], str) and 1 <= len(fm["compatibility"]) <= 500):
                    f.append("compatibility must be 1..500 characters")
                if not fm.get("license"):
                    f.append("license field missing")
                if "metadata" in fm and not isinstance(fm["metadata"], dict):
                    f.append("metadata must be a map")
                if len(body.splitlines()) >= 500:
                    f.append(f"SKILL.md body has {len(body.splitlines())} lines (keep < 500)")
                for link in re.findall(r"\]\(([^)#\s]+)\)", body):
                    if "://" in link:
                        continue
                    tgt = (skill / link).resolve()
                    if skill.resolve() not in tgt.parents or not tgt.exists():
                        f.append(f"SKILL.md link {link} does not resolve inside the skill")
        add("skill-format", f)
        f = []
        try:
            man = json.loads((skill / "MANIFEST.json").read_text(encoding="utf-8"))
            listed = man["files"]
            for rel, info in listed.items():
                p = skill / rel
                if not p.is_file():
                    f.append(f"missing {rel}")
                elif hashlib.sha256(p.read_bytes()).hexdigest() != info["sha256"]:
                    f.append(f"hash mismatch {rel}")
            for p in skill.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(skill).as_posix()
                    if rel not in listed and rel != "MANIFEST.json":
                        f.append(f"unlisted file {rel}")
        except (OSError, ValueError, KeyError) as e:
            f.append(f"manifest unreadable: {e}")
        add("manifest", f)
    f = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)()):
            f.append(f"link {rel}")
        if ".." in rel.split("/") or ":" in rel or "\\" in rel:
            f.append(f"odd path {rel}")
    add("paths", f)
    if mode == "package":
        add("file-types", [p.relative_to(root).as_posix() for p in files if p.is_file() and p.suffix.lower() not in TEXT and p.name not in ("LICENSE", "NOTICE")])
    f = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if p.is_dir() and p.name in FORBIDDEN_DIR:
            f.append(f"directory {rel}")
        elif p.is_file() and FORBIDDEN_NAME.search(p.name):
            f.append(f"file {rel}")
    add("forbidden-files", f)
    sec, loc, mails, pers = [], [], [], []
    for p in files:
        if not p.is_file() or p.suffix.lower() not in TEXT:
            continue
        rel = p.relative_to(root).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        for label, rx in SECRETS:
            if rx.search(text):
                sec.append(f"{rel}: {label}")
        for m in LOCAL_PATH.finditer(text):
            loc.append(f"{rel}: {m.group(0)[:80]}")
        for m in EMAIL.finditer(text):
            if not EMAIL_OK.search(m.group(0)):
                mails.append(f"{rel}: {m.group(0)}")
        if p.suffix.lower() == ".html" and 'name="ade-personal"' in text:
            pers.append(f"{rel}: page built with a personal profile")
        if p.suffix.lower() == ".json" and '"ade.feedback-store/1"' in text:
            pers.append(f"{rel}: feedback store")
        if p.suffix.lower() == ".json" and re.search(r'"dataClass"\s*:\s*"real"', text) and '"events"' in text:
            pers.append(f"{rel}: real-class preference data")
        if p.name == "state.js" and re.search(r'"personal":\s*\{', text):
            pers.append(f"{rel}: Studio state with a personal profile")
    add("secrets", sec)
    add("local-paths", loc)
    add("emails", mails)
    add("personal-data", pers)
    total = sum(p.stat().st_size for p in files if p.is_file())
    big = [f"{p.relative_to(root).as_posix()} {p.stat().st_size} B" for p in files if p.is_file() and p.stat().st_size > 1_000_000]
    add("size", big + ([f"total {total} B > 5 MB"] if mode == "package" and total > 5_000_000 else []))
    if mode == "package":
        add("notices", [n for n in ("THIRD_PARTY_NOTICES.md", "LICENSE", "NOTICE") if not (skill / n).is_file()])
    ok = all(v["status"] == "Passed" for v in res.values())
    return {"schema": "ade.release-check/1", "mode": mode, "target": root.name, "files": sum(p.is_file() for p in files),
            "bytes": total, "status": "Passed" if ok else "Failed", "checks": res,
            "limits": "Pattern scan only: it detects known shapes of secrets and personal data, not every possible leak."}


def report_md(r: dict) -> str:
    L = [f"# MapleStruct release check — {r['target']} ({r['mode']})", "", f"Overall: **{r['status']}** · {r['files']} files · {r['bytes']} bytes", "",
         "|Check|Status|Findings|", "|---|---|---|"]
    for k, v in r["checks"].items():
        L.append(f"|{k}|{v['status']}|{v['count']}|")
    for k, v in r["checks"].items():
        if v["findings"]:
            L += ["", f"## {k}", ""] + [f"- {x}" for x in v["findings"]]
    L += ["", r["limits"], ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--mode", choices=["package", "share"], default="package")
    ap.add_argument("--report")
    x = ap.parse_args(argv)
    r = check(pathlib.Path(x.target), x.mode)
    if x.report:
        out = pathlib.Path(x.report)
        out.mkdir(parents=True, exist_ok=True)
        (out / "release-check.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (out / "RELEASE_CHECK.md").write_text(report_md(r), encoding="utf-8")
    print(json.dumps({"status": r["status"], **{k: v["status"] + (f" ({v['count']})" if v["count"] else "") for k, v in r["checks"].items()}}, indent=1))
    return 0 if r["status"] == "Passed" else 1


if __name__ == "__main__":
    sys.exit(main())
