#!/usr/bin/env bash
# OzvyXCoderTeam installer: bootstrap python/git/venv/rich, then the full-screen TUI.
set -euo pipefail

REPO_URL="${OZVYX_REPO_URL:-https://github.com/mixailneAI/OzvyXCoderTeam.git}"
APP_DIR="${OZVYX_APP_DIR:-$HOME/.local/share/OzvyXCoderTeam}"

say() { printf '==> %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

TERMUX=0
if [ "${PREFIX:-}" = "/data/data/com.termux/files/usr" ]; then TERMUX=1; fi
OS="$(uname -s)"

SELF="${BASH_SOURCE[0]:-}"
if [ -n "$SELF" ] && [ -f "$SELF" ]; then
  SCRIPT_DIR="$(cd "$(dirname "$SELF")" && pwd)"
  if [ -f "$SCRIPT_DIR/main.py" ] && [ -f "$SCRIPT_DIR/pyproject.toml" ]; then
    APP_DIR="${OZVYX_APP_DIR:-$SCRIPT_DIR}"
  fi
fi

as_root() { if [ "$(id -u)" = 0 ]; then "$@"; else sudo "$@"; fi; }

pkg_install() {
  if [ "$TERMUX" = 1 ]; then pkg install -y "$@"
  elif [ "$OS" = Darwin ]; then
    command -v brew >/dev/null 2>&1 || die "Homebrew is required: https://brew.sh"
    brew install "$@"
  elif command -v apt-get >/dev/null 2>&1; then
    as_root apt-get update -qq; as_root apt-get install -y "$@"
  elif command -v dnf >/dev/null 2>&1; then as_root dnf install -y "$@"
  elif command -v pacman >/dev/null 2>&1; then as_root pacman -S --noconfirm "$@"
  else die "no supported package manager"
  fi
}

python_ok() {
  command -v python3 >/dev/null 2>&1 &&
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'
}

if ! python_ok; then
  say "installing Python 3.11+..."
  pkg_install python3 2>/dev/null || pkg_install python
fi
python_ok || die "Python 3.11+ unavailable"
command -v git >/dev/null 2>&1 || pkg_install git

if [ -f "$APP_DIR/main.py" ] && [ -f "$APP_DIR/pyproject.toml" ]; then
  say "using existing checkout: $APP_DIR"
else
  say "cloning into $APP_DIR..."
  git clone --quiet --depth 1 "$REPO_URL" "$APP_DIR"
fi

if [ ! -f "$APP_DIR/LICENSE" ]; then
  curl -fsSL --max-time 20 https://www.gnu.org/licenses/gpl-3.0.txt -o "$APP_DIR/LICENSE" \
    || say "LICENSE download skipped"
fi

say "preparing environment..."
python3 -m venv "$APP_DIR/.venv"
VENV_PY="$APP_DIR/.venv/bin/python"
"$VENV_PY" -m pip install --quiet --upgrade pip
"$VENV_PY" -m pip install --quiet rich

cd "$APP_DIR"
"$VENV_PY" -m ui.install_view "$@"

if [ -t 0 ]; then exec "$VENV_PY" "$APP_DIR/main.py"
elif [ -e /dev/tty ]; then exec "$VENV_PY" "$APP_DIR/main.py" < /dev/tty
else say "run: ozvyxcoder"
fi
