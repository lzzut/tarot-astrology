#!/bin/sh
# One-shot dependency install for tarot-astrology (macOS / Linux).
#
#   sh ./install-deps.sh
#
# Installs the optional ephemeris packages into .deps/ next to this repo, so it
# never touches your system Python. Delete the folder to undo. The skill works
# without this script; it only sharpens the numbers.

set -e
root=$(cd "$(dirname "$0")" && pwd)
deps="$root/.deps"
chart="$root/scripts/chart.py"

PY=""
for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done

if [ -z "$PY" ]; then
    echo "python not found. Install Python 3.8+ and run this again."
    exit 1
fi
echo "python: $("$PY" --version 2>&1)"

echo
echo "baseline, no extras installed:"
if ! "$PY" "$chart" --selftest; then
    echo
    echo "the builtin selftest failed, so stop here and fix that first."
    exit 1
fi

echo
echo "installing optional packages into $deps"
mkdir -p "$deps"
if "$PY" -m pip install --target "$deps" --upgrade pymeeus; then
    echo
    echo "selftest again, now that a sharper backend is available:"
    "$PY" "$chart" --selftest
else
    echo
    echo "pip failed. Nothing is broken: the skill still runs on the builtin backend."
    echo "If it was a permissions problem, try:  $PY -m pip install --user pymeeus"
fi

echo
echo "pyswisseph (Swiss Ephemeris, the sharpest option) needs Python 3.13 or older,"
echo "or a C compiler. With an older interpreter:"
echo "    pip install --target .deps pyswisseph"
