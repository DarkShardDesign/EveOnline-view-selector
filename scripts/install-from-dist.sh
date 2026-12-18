#!/usr/bin/env bash
# Install EVE View Selector from a distribution folder to ~/.local (or $PREFIX).
# Run from the extracted eve-view-selector/ folder (./install.sh), not from the .tar.gz alone.
set -euo pipefail

SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ "$(basename "${SOURCE}")" == "dist" && -d "${SOURCE}/eve-view-selector" ]]; then
  echo "Run install from inside the package folder:" >&2
  echo "  cd ${SOURCE}/eve-view-selector && ./install.sh" >&2
  exit 1
fi
INSTALL_ROOT="${INSTALL_ROOT:-${HOME}/.local/share/eve-view-selector}"
APPS_DIR="${HOME}/.local/share/applications"
BIN_LINK="${HOME}/.local/bin/eve-view-selector"
DESKTOP_NAME="com.darksharddesign.eve-view-selector.desktop"

install_desktop=false
link_bin=true
install_kwin_bridge=true
check_deps=true

usage() {
  cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Installs this folder to: ${INSTALL_ROOT} (override with INSTALL_ROOT=...)

Options:
  --desktop         Also copy launcher to ~/Desktop
  --no-bin-link     Skip ~/.local/bin/eve-view-selector symlink
  --no-kwin-bridge  Skip KWin script install (previews / keep-above need it on Plasma Wayland)
  --skip-deps-check Do not warn about missing packages
  -h, --help        Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --desktop) install_desktop=true ;;
    --no-bin-link) link_bin=false ;;
    --no-kwin-bridge) install_kwin_bridge=false ;;
    --skip-deps-check) check_deps=false ;;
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

check_dependencies() {
  local missing=()
  command -v python3 >/dev/null 2>&1 || missing+=(python3)
  python3 -c "import gi; gi.require_version('Gtk','4.0'); from gi.repository import Gtk" 2>/dev/null \
    || missing+=(python-gobject gtk4)
  python3 -c "import dbus" 2>/dev/null || missing+=(python-dbus)
  python3 -c "import PIL" 2>/dev/null || missing+=(python-pillow)
  if [[ ${#missing[@]} -gt 0 ]]; then
    echo "Warning: missing dependencies (Arch/CachyOS example):" >&2
    echo "  sudo pacman -S python-gobject gtk4 python-dbus python-pillow kde-cli-tools" >&2
  fi
}

if "${check_deps}"; then
  check_dependencies
fi

mkdir -p "${INSTALL_ROOT}/bin" "${INSTALL_ROOT}/eve_view_selector" "${INSTALL_ROOT}/share"
cp -a "${SOURCE}/bin/"* "${INSTALL_ROOT}/bin/"
cp -a "${SOURCE}/eve_view_selector/." "${INSTALL_ROOT}/eve_view_selector/"
cp -a "${SOURCE}/share/." "${INSTALL_ROOT}/share/"

if [[ -d "${SOURCE}/kwin-bridge" ]]; then
  cp -a "${SOURCE}/kwin-bridge" "${INSTALL_ROOT}/kwin-bridge"
fi
if [[ -d "${SOURCE}/scripts" ]]; then
  mkdir -p "${INSTALL_ROOT}/scripts"
  cp -a "${SOURCE}/scripts/." "${INSTALL_ROOT}/scripts/"
  chmod +x "${INSTALL_ROOT}/scripts/"*.sh 2>/dev/null || true
fi
if [[ -f "${SOURCE}/VERSION" ]]; then
  cp "${SOURCE}/VERSION" "${INSTALL_ROOT}/VERSION"
fi
if [[ -f "${SOURCE}/README.txt" ]]; then
  cp "${SOURCE}/README.txt" "${INSTALL_ROOT}/README.txt"
fi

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

if "${install_kwin_bridge}" && [[ -x "${INSTALL_ROOT}/scripts/install-kwin-bridge.sh" ]]; then
  echo "Installing KWin bridge (window list, swap, keep-above)…"
  if ! "${INSTALL_ROOT}/scripts/install-kwin-bridge.sh"; then
    echo "KWin bridge install failed — install kde-cli-tools and run:" >&2
    echo "  ${INSTALL_ROOT}/scripts/install-kwin-bridge.sh" >&2
  fi
fi

echo ""
echo "Installed to: ${INSTALL_ROOT}"
echo "Menu entry:   ${APPS_DIR}/${DESKTOP_NAME}"
if "${link_bin}"; then
  echo "Command:      ${BIN_LINK}  (ensure ~/.local/bin is on PATH)"
fi
echo "Launch from the app menu: EVE View Selector"