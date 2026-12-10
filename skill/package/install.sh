#!/bin/sh
# MapleStruct skill installer (Linux / macOS / WSL). No downloads; never changes host settings.
#   ./install.sh --host claude --project /path/to/project            project-level install
#   ./install.sh --host codex --scope user --yes                     personal install (~/.agents/skills/maplestruct)
#   ./install.sh update    --host both --project DIR [--force]
#   ./install.sh uninstall --host claude --project DIR [--purge-data --confirm]
#   ./install.sh verify|status|check|version [...]
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
manager="$here/maplestruct/scripts/skill_manager.py"
[ -f "$manager" ] || { echo "maplestruct/scripts/skill_manager.py not found next to install.sh" >&2; exit 2; }
py=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    py="$c"; break
  fi
done
[ -n "$py" ] || { echo "Python 3.10+ is required" >&2; exit 2; }
action=install
case "${1:-}" in
  install|update|uninstall|verify|status|check|version) action=$1; shift ;;
esac
exec "$py" -B "$manager" "$action" "$@"
