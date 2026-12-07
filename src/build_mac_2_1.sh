#!/bin/bash
################################################################################
# OpenStrand Studio - One-command macOS build (v2.1, smallest app)
#
# Does EVERYTHING in a single run:
#   1. Makes a fresh virtual environment (build_env_mac_2_1) and installs ONLY
#      what the app needs: PyQt5, numpy, the agent's packages and PyInstaller
#      (requirements_build_2_1.txt). Nothing else on the Mac ends up inside the
#      app, so it stays as small as it can be.
#   2. Builds dist/OpenStrandStudio.app with PyInstaller (OpenStrandStudio_mac.spec)
#   3. Packages the .pkg installer (build_installer_2_1.sh)
#
# Why a virtual environment on a Mac:
#   - Homebrew's and python.org's newer Pythons refuse a plain `pip3 install`
#     ("externally-managed-environment"); a venv installs freely.
#   - PyQt5 5.15.4 (the version in ../requirements.txt) has no Apple Silicon
#     wheel; the venv gets PyQt5 5.15.10+, which has one.
#   - Packages installed for other work stay out of the app.
#
# Usage (from the repository root or anywhere):
#   bash src/build_mac_2_1.sh
#
# Optional:
#   PYTHON=python3.12 bash src/build_mac_2_1.sh   # choose the interpreter
#
# The app is built for the Mac's own processor: on Apple Silicon an arm64 app
# (macOS 11+), on an Intel Mac an x86_64 app. Build once on each for both.
################################################################################

set -euo pipefail

# Always run from this script's own directory (the src folder), so the
# relative spec path and the dist/ output line up regardless of where it's
# invoked from.
cd "$(dirname "$0")"

VERSION="2.1"
VENV="build_env_mac_2_1"

# --- Pick a Python: $PYTHON, else the newest supported one on the PATH --------
supported() {
    "$1" -c 'import sys; sys.exit(0 if (3, 9) <= sys.version_info[:2] < (3, 14) else 1)' >/dev/null 2>&1
}
PY=""
if [ -n "${PYTHON:-}" ]; then
    PY="$PYTHON"
else
    for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
        if command -v "$candidate" >/dev/null 2>&1 && supported "$candidate"; then
            PY="$candidate"
            break
        fi
    done
fi
if [ -z "$PY" ] || ! supported "$PY"; then
    echo "ERROR: no supported Python found. OpenStrand Studio builds with Python 3.9 - 3.13" >&2
    echo "       (PyQt5 does not work with 3.14). Install one, e.g.:  brew install python@3.13" >&2
    echo "       or point PYTHON at one:  PYTHON=/path/to/python3.13 bash src/build_mac_2_1.sh" >&2
    exit 1
fi

echo "=================================================="
echo " OpenStrand Studio - macOS build  (v${VERSION})"
echo " Interpreter: $("$PY" --version 2>&1)  ($(command -v "$PY" || echo "$PY"))"
echo " Processor:   $(uname -m)"
echo "=================================================="

# --- Step 1: a clean virtual environment with only what the app needs ---------
echo ""
echo "[1/3] Creating a clean virtual environment ($VENV)..."
"$PY" -m venv --clear "$VENV"
VPY="$PWD/$VENV/bin/python"
"$VPY" -m pip install --upgrade pip --quiet
"$VPY" -m pip install -r requirements_build_2_1.txt

# --- Step 2: build the .app bundle --------------------------------------------
echo ""
echo "[2/3] Building app bundle with PyInstaller (clean)..."
rm -rf build "dist/OpenStrandStudio" "dist/OpenStrandStudio.app"
"$VPY" -m PyInstaller OpenStrandStudio_mac.spec --noconfirm --clean

if [ ! -d "dist/OpenStrandStudio.app" ]; then
    echo "ERROR: dist/OpenStrandStudio.app was not produced. Aborting." >&2
    exit 1
fi
if [ ! -f "dist/OpenStrandStudio.app/Contents/Resources/agent_data/craft_library/catalog.json" ] &&
   [ ! -f "dist/OpenStrandStudio.app/Contents/Frameworks/agent_data/craft_library/catalog.json" ]; then
    echo "ERROR: the agent's data (agent_data) is not in the app. Aborting." >&2
    exit 1
fi
# The folder COLLECT leaves next to the .app is the same files again: not shipped.
rm -rf "dist/OpenStrandStudio"
echo " dist/OpenStrandStudio.app: $(du -sh dist/OpenStrandStudio.app | cut -f1)"

# --- Step 3: package the installer --------------------------------------------
echo ""
echo "[3/3] Packaging installer..."
bash ./build_installer_2_1.sh

echo ""
echo "=================================================="
echo " Done. Output is in: $PWD/installer_output/"
ls -lh installer_output/OpenStrandStudio_2_1.pkg 2>/dev/null || true
echo "=================================================="
