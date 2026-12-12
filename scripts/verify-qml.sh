#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/lib/qt6/bin:$PATH"
shopt -s globstar
log=$(mktemp)
trap 'rm -f "$log"' EXIT
# Quickshell injects types at runtime. Keep import warnings non-fatal.
qmllint -W -1 --syntax error --syntax.duplicate-ids error shell/**/*.qml >"$log" 2>&1 || {
    cat "$log" >&2
    exit 1
}
QT_QPA_PLATFORM=offscreen qmltestrunner -input tests/qml
