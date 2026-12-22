#!/usr/bin/env bash
# Remove the launcher and PATH entry. Config and projects are kept unless --purge.
set -euo pipefail

APP_DIR="${OZVYX_APP_DIR:-$HOME/.local/share/OzvyXCoderTeam}"
BIN_DIR="$HOME/.local/bin"
if [ "${PREFIX:-}" = "/data/data/com.termux/files/usr" ]; then BIN_DIR="$PREFIX/bin"; fi

say() { printf '==> %s\n' "$*"; }

if [ -f "$BIN_DIR/ozvyxcoder" ]; then
  rm -f "$BIN_DIR/ozvyxcoder"
  say "removed $BIN_DIR/ozvyxcoder"
else
  say "launcher not found in $BIN_DIR"
fi

for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  if [ -f "$rc" ] && grep -q '# ozvyxcoder PATH' "$rc"; then
    grep -v '# ozvyxcoder PATH' "$rc" > "$rc.ozvyx.tmp"
    mv "$rc.ozvyx.tmp" "$rc"
    say "cleaned PATH line from $rc"
  fi
done

say "kept: ~/.ozvyx (config, keys) and ~/ozvyx-workspace (projects)"

if [ "${1:-}" = "--purge" ]; then
  if [ -d "$APP_DIR" ]; then
    rm -rf "$APP_DIR"
    say "removed application directory $APP_DIR"
  fi
else
  say "application directory kept: $APP_DIR (use --purge to delete)"
fi
