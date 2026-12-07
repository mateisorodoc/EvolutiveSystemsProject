#!/bin/bash
# Builds "Harmony Search Lab.app" (run this ON the Mac; PyInstaller cannot cross-compile).
#   bash build_mac_app.sh        ->  dist/Harmony Search Lab.app
# Needs the .venv made by HarmonySearchLab.command (run that once first).
# The app still needs LaTeX installed on the Mac for the intro formula (N skips the intro).
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || { echo "Run HarmonySearchLab.command once first."; exit 1; }

.venv/bin/python -m pip install pyinstaller
.venv/bin/python -m PyInstaller --noconfirm --clean --windowed \
    --name "Harmony Search Lab" \
    --collect-all manimlib --collect-all wgpu --collect-all manimpango \
    qt_app.py

echo
echo "Done: dist/Harmony Search Lab.app"
echo "First launch: right-click the app -> Open (it is not signed by Apple)."
