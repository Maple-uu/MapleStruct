"""Run the three product scenarios against isolated synthetic design sessions."""
import functools
import http.server
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from maplestruct import capture, workspace

if __name__ == "__main__":
    # Windows keeps a killed app server's SQLite file open for a moment; a leftover temp folder is not a test failure.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        tmp = Path(folder)
        os.environ.update(MAPLESTRUCT_CONFIG_HOME=str(tmp / "cfg"), MAPLESTRUCT_DATA_DIR=str(tmp / "data"),
                          MAPLESTRUCT_AI_CLI=str(ROOT / "tests/fixtures/fake_claude_cli.py"),
                          MAPLESTRUCT_CODEX_CLI=str(ROOT / "tests/fixtures/fake_codex_cli.py"))
        shutil.copytree(ROOT / "examples/admin-demo", tmp / "examples/admin-demo", ignore=shutil.ignore_patterns("workspace"))
        shutil.copytree(ROOT / "templates", tmp / "templates")
        output = tmp / "apps"
        output.mkdir()
        session = tmp / "examples/admin-demo/design-session"
        from openpyxl import Workbook
        import sqlite3
        for name, keys, rows in [
            ("resources",["name","kind","offers","needs","protocol"],
             [["Fixture "+kind,kind,"search" if kind=="tool" else "","search" if kind=="agent" else "","MCP"]
              for kind in ("agent","tool","model","skill","mcp")]),
            ("attendance",["person","hours"],[["Fixture employee",8]])]:
            book=Workbook()
            book.active.append(keys)
            for row in rows:
                book.active.append(row)
            book.save(output/(name+".xlsx"))
        with sqlite3.connect(output/"attendance.db") as db:
            db.execute("CREATE TABLE hours(date TEXT, person TEXT, dept TEXT, clockIn TEXT, clockOut TEXT, hours REAL, status TEXT)")
            db.execute("INSERT INTO hours(person,hours) VALUES('Fixture employee',12)")
        url = workspace.ensure(session, mode="headless")["url"]
        try:
            run = subprocess.run([capture.find_node(), "tools/js/management_e2e.mjs", capture.find_browser(), url, str(session),
                                  str(output), sys.executable], cwd=ROOT)
        finally:
            workspace.stop(session)
            # the Passed / Failed / Blocked list outlives the temporary folder (checks/results/ is git-ignored)
            keep = Path(os.environ.get("MAPLESTRUCT_E2E_RESULTS") or ROOT / "checks/results/management-e2e/results.json")
            if (output / "results.json").exists():
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(output / "results.json", keep)
        sys.exit(run.returncode)
