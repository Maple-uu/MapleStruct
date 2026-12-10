#!/usr/bin/env python3
"""MapleStruct launcher. Run with an ordinary command — no environment variables required:

  python scripts/maplestruct.py design build examples/admin-demo/design examples/admin-demo/design-system
  python scripts/maplestruct.py business check <contract> <seed> <app.py>   (optional business-validation module)

It resolves the bundled `src/` (or a sibling `ade_core/` in copied workspaces) relative to this file,
which replaces the earlier `PYTHONPATH=...` instruction that Claude Code's permission system blocks (Phase 01.1, D-018).
"""
import pathlib
import sys

sys.dont_write_bytecode = True   # never write __pycache__ into an installed skill folder (keeps it verifiable)
HERE = pathlib.Path(__file__).resolve().parent
for cand in (HERE.parent / "src", HERE / "ade_core", HERE.parent / "ade_core"):
    if (cand / "ade").is_dir() or (cand / "maplestruct").is_dir():
        sys.path.insert(0, str(cand))
        break

USAGE = "usage: maplestruct.py design <cmd> ... | maplestruct.py business <cmd> ..."

if __name__ == "__main__":
    # The file contract and JSON CLI both use UTF-8, including redirected Windows output.
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] not in ("design", "business"):
        sys.exit(USAGE)
    if sys.argv[1] == "design":
        from maplestruct.cli import main
    else:
        try:
            from ade.cli import main
        except ImportError:
            sys.exit("the optional business-validation module is not part of this installation")
    sys.exit(main(sys.argv[2:]))
