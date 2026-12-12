#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'python3 -c "from pathlib import Path; import shutil,sys; root=Path(sys.argv[1]); assert root.is_absolute(); shutil.rmtree(root)" "$scratch"' EXIT
export BACKEND_VENV="$scratch/venv"
sh setup-venv.sh
"$BACKEND_VENV/bin/python" -B -m pytest -p no:cacheprovider "$@"
