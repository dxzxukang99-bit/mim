#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PYTHONUTF8=1

if [[ -n "${PYTHON_BIN:-}" ]]; then
    python_bin="$PYTHON_BIN"
elif command -v python3.12 >/dev/null; then
    python_bin="python3.12"
elif command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'; then
    python_bin="python3"
elif command -v uv >/dev/null; then
    uv python install 3.12
    python_bin="$(uv python find --managed-python 3.12)"
else
    echo 'CPython 3.12 is required. Set PYTHON_BIN to its executable.' >&2
    exit 1
fi

"$python_bin" - <<'PY'
import sys

if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
    sys.exit("CPython 3.12 is required. Set PYTHON_BIN to its executable.")
PY
"$python_bin" -m venv .venv
venv_python=.venv/bin/python
if [[ ! -x "$venv_python" ]]; then
    venv_python=.venv/Scripts/python.exe
fi
"$venv_python" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
"$venv_python" -m pip check
"$venv_python" verify_environment.py
