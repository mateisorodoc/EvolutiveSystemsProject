#!/bin/bash
# Double-click this file in Finder to start the Harmony Search lab (macOS / Linux).
# First run: creates a private Python environment (.venv) and installs the packages
# (a few minutes, needs internet). After that it starts straight away.
cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
    PY=""
    for c in python3.12 python3.11 python3.10 python3; do
        if command -v "$c" >/dev/null 2>&1 && \
           "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
            PY="$c"; break
        fi
    done
    if [ -z "$PY" ]; then
        echo "Python 3.10 or newer is needed. Install it with:  brew install python@3.12"
        read -r -p "Press Enter to close..." _; exit 1
    fi
    echo "Setting up (first run only) with $($PY --version)..."
    "$PY" -m venv .venv || { read -r -p "Press Enter to close..." _; exit 1; }
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt || {
        echo "Install failed. Is git installed? (xcode-select --install)"
        rm -rf .venv; read -r -p "Press Enter to close..." _; exit 1; }
fi

if ! command -v latex >/dev/null 2>&1; then
    echo "Note: LaTeX not found - the intro formula will fail. Press N in the app to skip"
    echo "the intro, or install it:  brew install --cask basictex"
fi

exec .venv/bin/python qt_app.py
