#!/bin/sh
# Double-click on macOS (first time: right-click → Open). Linux: sh start.sh
cd "$(dirname "$0")" || exit 1
[ -f devlog.json ] || python3 scripts/devlog.py init || exit 1
exec python3 scripts/devlog.py --open "$@"
