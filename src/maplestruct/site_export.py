"""Bundle only the approved document, its renderer, themes and referenced assets."""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from . import app_spec, site, site_themes
from .deployment.business import blocks, requirements

UI = Path(__file__).with_name("workspace_ui")
START_CMD = """@echo off
rem Start the management system on this computer. Close this window to stop it.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 app.py serve & goto :end)
python app.py serve
:end
pause
"""
START_SH = """#!/bin/sh
# Start the management system on this computer. Press Ctrl+C to stop it.
cd "$(dirname "$0")" && exec python3 app.py serve
"""


def application(doc, static):
    site.check(doc)
    encoded = app_spec.encoded(doc)
    files = {"private/design.json": encoded, "public/runtime.js": (UI / "standalone.js").read_bytes(),
             "public/themes.json": json.dumps({t["id"]: t["css"] for t in site_themes.builder_list()}).encode()}
    for area, name in [("ui", "site-render.js"), ("ui", "site.css"), ("site", "app.css"), ("site", "icons.js"), ("design-system", "tokens.css")]:
        path = static(area, name)
        if not path:
            raise ValueError("Missing application asset: " + name)
        files["public/" + name] = path.read_bytes()
    for asset in set(re.findall(rb'"asset:([0-9a-f]{16,64}\.(?:png|jpg|webp))"', encoded)):
        name = asset.decode()
        path = static("design-session/assets", name)
        if not path:
            raise ValueError("Missing referenced image: " + name)
        files["public/assets/" + name] = path.read_bytes()
    html = (UI / "canvas.html").read_text(encoding="utf8")
    html = re.sub(r'  <script src="/p/site/(?:site-config|content).js"></script>\n', "", html)
    for prefix in ["/p/design-system/", "/p/site/", "/ui/"]:
        html = html.replace(prefix, "")
    html = html.replace('src="canvas.js"', 'src="runtime.js"').replace('<html lang="zh-CN">', '<html lang="' + doc.get("lang", "zh") +
                        '" data-version="' + hashlib.sha256(encoded).hexdigest() + '">')
    files["public/index.html"] = html.encode()
    runtime = UI.parent / "deployment"
    for src, target in (("business.py","business.py"),("operations.py","operations.py"),("tabular.py","tabular.py"),
                        ("contract.py","contract.py"),("server.py","app.py"),("handoff.md","AI_HANDOFF.md")):
        files[target] = (runtime / src).read_bytes()
    files["functions.py"] = b'"""Server-side handlers keyed by approved component ID. See AI_HANDOFF.md and app-spec.json."""\nHANDLERS = {}\n'
    legal = UI.parent / "legal"  # the runtime files above are MapleStruct code: Apache-2.0 asks for the License and NOTICE alongside
    files["LICENSES/MapleStruct-LICENSE.txt"] = (legal / "LICENSE.txt").read_bytes()
    files["LICENSES/MapleStruct-NOTICE.txt"] = (legal / "NOTICE.txt").read_bytes()
    spec = app_spec.build(doc)
    contract = {"schema":"ade.functions/1", "roles":[r["id"] for r in doc.get("roles",[])] or ["member"],
                "tables":{k:t["columns"] for k,t in doc["data"]["tables"].items()},
                "components":[{"id":b["id"],"type":b["type"],"props":b["props"]} for b in blocks(doc)],
                "requiredHandlers":requirements(doc)}
    files["implementation.json"] = json.dumps(contract,ensure_ascii=False,indent=2).encode()
    files["app-spec.json"] = json.dumps(spec,ensure_ascii=False,indent=2).encode()
    files["start.cmd"] = START_CMD.replace("\n", "\r\n").encode()
    files["start.sh"] = START_SH.encode()
    counts = spec["status"]["counts"]
    files["README.txt"] = ("管理系统 · " + doc.get("name", "") + "\n\n"
        "启动：Windows 双击 start.cmd（其他系统运行 sh start.sh 或 python app.py serve），然后打开窗口里显示的地址。\n"
        "第一次启动：窗口会显示一次性设置码，在网页上用它创建管理员账号。之后管理员可用\n"
        "  python app.py user 姓名 --role 角色ID   添加其他账号（角色：" + ", ".join(contract["roles"]) + "）。\n"
        "账号和记录保存在 private/application.sqlite3，请定期备份 private 文件夹。\n\n"
        f"功能状态：已实现 {counts['implemented']} · 需连接 {counts['needs-connection']} · 需宿主 AI 实现 {counts['needs-host']} · 不支持 {counts['unsupported']}。\n"
        "运行 python app.py check 查看详情；未完成的部分请让自己的 AI 按 AI_HANDOFF.md 与 app-spec.json 完成。\n"
        "Excel (.xlsx) 与 CSV 导入只需要 Python 标准库。数据库连接、费用记录和生产部署见 AI_HANDOFF.md。\n\n"
        "授权：运行时文件（app.py、business.py、operations.py、tabular.py、contract.py 与 public/ 中的程序文件）来自 MapleStruct，"
        "按 Apache License 2.0 授权，见 LICENSES/。你的设计、数据和 functions.py 归你所有。\n"
        "License: the runtime files come from MapleStruct under the Apache License 2.0 (see LICENSES/); "
        "your design, data and functions.py are yours.\n").encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()
