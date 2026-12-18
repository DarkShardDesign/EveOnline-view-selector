#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLUGIN_ID="eve-view-bridge"

if ! command -v kpackagetool6 >/dev/null 2>&1; then
  echo "kpackagetool6 not found. Install kde-cli-tools (pacman -S kde-cli-tools)." >&2
  exit 1
fi

if kpackagetool6 --type KWin/Script -t "$HOME/.local/share/kwin/scripts" -i "$ROOT/kwin-bridge" 2>/dev/null; then
  :
else
  kpackagetool6 --type KWin/Script -u "$ROOT/kwin-bridge"
fi

kwriteconfig6 --file kwinrc --group Plugins --key "${PLUGIN_ID}Enabled" true
qdbus6 org.kde.KWin /KWin org.kde.KWin.reconfigure >/dev/null 2>&1 || true

echo "Installed and enabled KWin script '${PLUGIN_ID}'."
echo "If keep-above still fails, restart KWin (log out/in) once so the updated script loads."