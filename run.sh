#!/usr/bin/env bash
# Run LiderClip from the source folder.
# Uses the project virtual environment when it exists, otherwise system python3.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

if [ -x ".venv/bin/python" ] && .venv/bin/python -c "import PySide6" >/dev/null 2>&1; then
    exec .venv/bin/python main.py "$@"
elif [ -x "$HOME/.local/share/liderclip/venv/bin/python" ] && \
     "$HOME/.local/share/liderclip/venv/bin/python" -c "import PySide6" >/dev/null 2>&1; then
    exec "$HOME/.local/share/liderclip/venv/bin/python" main.py "$@"
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "LiderClip: python3 was not found. Install Python 3.12 or newer." >&2
    exit 1
fi
if ! python3 -c "import PySide6" >/dev/null 2>&1; then
    echo "LiderClip: PySide6 is missing." >&2
    echo "Install it with:  python3 -m pip install -r requirements.txt" >&2
    echo "or run:           ./install.sh" >&2
    exit 1
fi
exec python3 main.py "$@"
