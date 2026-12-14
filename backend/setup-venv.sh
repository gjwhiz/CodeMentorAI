#!/bin/sh
set -eu

cd "$(dirname "$0")"
venv_path=${BACKEND_VENV:-.venv}
"${BACKEND_PYTHON:-python3}" -m venv "$venv_path"
python="$venv_path/bin/python"
"$python" -c 'import sys; assert sys.prefix != sys.base_prefix; print(sys.executable)'
"$python" -m pip --version
"$python" -m pip install --only-binary=:all: -r "${BACKEND_LOCK:-requirements.lock}"
"$python" -m pip --version
"$python" -m pip install --no-build-isolation --no-deps -e '.[test]'
"$python" -m pip check
