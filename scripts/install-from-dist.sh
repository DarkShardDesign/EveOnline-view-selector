#!/usr/bin/env bash
# Install EVE View Selector from a distribution folder to ~/.local (or $PREFIX).
set -euo pipefail

SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_ROOT="${INSTALL_ROOT:-${HOME}/.local/share/eve-view-selector}"
APPS_DIR="${HOME}/.local/share/applications"
BIN_LINK="${HOME}/.local/bin/eve-view-selector"
DESKTOP_NAME="com.darksharddesign.eve-view-selector.desktop"

install_desktop=false
link_bin=true

usage() {
  cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Installs this folder to: ${INSTALL_ROOT} (override with INSTALL_ROOT=...)

Options:
  --desktop     Also copy launcher to ~/Desktop
  --no-bin-link Skip ~/.local/bin/eve-view-selector symlink
  -h, --help    Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --desktop) install_desktop=true ;;
    --no-bin-link) link_bin=false ;;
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

for req in bin/eve-view-selector eve_view_selector/__main__.py share/"${DESKTOP_NAME}"; do
  if [[ ! -e "${SOURCE}/${req}" ]]; then
    echo "Missing ${SOURCE}/${req} — run this script from the distribution folder." >&2
    exit 1
  fi
done

mkdir -p "${INSTALL_ROOT}/bin" "${INSTALL_ROOT}/eve_view_selector" "${INSTALL_ROOT}/share"
cp -a "${SOURCE}/bin/"* "${INSTALL_ROOT}/bin/"
cp -a "${SOURCE}/eve_view_selector/." "${INSTALL_ROOT}/eve_view_selector/"
cp -a "${SOURCE}/share/." "${INSTALL_ROOT}/share/"

mkdir -p "${APPS_DIR}"
sed "s|@INSTALL_ROOT@|${INSTALL_ROOT}|g" \
  "${SOURCE}/share/${DESKTOP_NAME}" > "${APPS_DIR}/${DESKTOP_NAME}"
chmod 644 "${APPS_DIR}/${DESKTOP_NAME}"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${APPS_DIR}" 2>/dev/null || true
fi

if "${link_bin}"; then
  mkdir -p "$(dirname "${BIN_LINK}")"
  ln -sf "${INSTALL_ROOT}/bin/eve-view-selector" "${BIN_LINK}"
fi

if "${install_desktop}"; then
  for desk in "${HOME}/Desktop" "${HOME}/desktop"; do
    if [[ -d "${desk}" ]]; then
      cp "${APPS_DIR}/${DESKTOP_NAME}" "${desk}/"
      chmod +x "${desk}/${DESKTOP_NAME}"
      echo "Desktop: ${desk}/${DESKTOP_NAME}"
      break
    fi
  done
fi

echo "Installed to: ${INSTALL_ROOT}"
echo "Menu entry:   ${APPS_DIR}/${DESKTOP_NAME}"
if "${link_bin}"; then
  echo "Command:      ${BIN_LINK}  (ensure ~/.local/bin is on PATH)"
fi
echo "Launch from the app menu: EVE View Selector"