#!/usr/bin/env bash
# Pull the latest code and refresh dependencies through the installer UI.
set -euo pipefail

APP_DIR="${OZVYX_APP_DIR:-$HOME/.local/share/OzvyXCoderTeam}"
SELF="${BASH_SOURCE[0]:-}"
if [ -n "$SELF" ] && [ -f "$SELF" ]; then
  DIR="$(cd "$(dirname "$SELF")" && pwd)"
  if [ -f "$DIR/main.py" ] && [ -f "$DIR/pyproject.toml" ]; then APP_DIR="$DIR"; fi
fi

cd "$APP_DIR"
git pull --rebase

PY="$APP_DIR/.venv/bin/python"
if [ ! -x "$PY" ]; then PY="$(command -v python3)"; fi
"$PY" -m ui.install_view "$@"
