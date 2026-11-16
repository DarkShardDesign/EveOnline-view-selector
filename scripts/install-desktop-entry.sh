#!/usr/bin/env bash
# Install app menu + optional desktop shortcut for EVE View Selector.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMPLATE="${ROOT}/share/com.darksharddesign.eve-view-selector.desktop"
APPS_DIR="${HOME}/.local/share/applications"
DESKTOP_FILE="${APPS_DIR}/com.darksharddesign.eve-view-selector.desktop"

install_menu=true
install_desktop=false

usage() {
  cat <<EOF
Usage: $0 [--desktop] [--menu-only] [--desktop-only]

  (default)  Install KDE/application menu entry only
  --desktop  Also place a shortcut on ~/Desktop (if that folder exists)
  --menu-only / --desktop-only  as named
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --desktop)
      install_menu=true
      install_desktop=true
      ;;
    --menu-only)
      install_menu=true
      install_desktop=false
      ;;
    --desktop-only)
      install_menu=false
      install_desktop=true
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
  shift
done

mkdir -p "${APPS_DIR}"
sed "s|@REPO_ROOT@|${ROOT}|g" "${TEMPLATE}" > "${DESKTOP_FILE}"
chmod 644 "${DESKTOP_FILE}"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${APPS_DIR}" 2>/dev/null || true
fi

if "${install_desktop}"; then
  for desk in "${HOME}/Desktop" "${HOME}/desktop"; do
    if [[ -d "${desk}" ]]; then
      cp "${DESKTOP_FILE}" "${desk}/"
      chmod +x "${desk}/com.darksharddesign.eve-view-selector.desktop"
      echo "Desktop shortcut: ${desk}/com.darksharddesign.eve-view-selector.desktop"
      break
    fi
  done
fi

if "${install_menu}"; then
  echo "Application menu entry: ${DESKTOP_FILE}"
  echo "Search the app launcher for \"EVE View Selector\"."
fi

echo "Repo path in Exec: ${ROOT}"
echo "If you move the repo, re-run this script."