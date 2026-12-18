#!/usr/bin/env bash
# Build dist/eve-view-selector/ — copy anywhere, run ./install.sh once.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST="${ROOT}/dist/eve-view-selector"
ARCHIVE="${ROOT}/dist/eve-view-selector.tar.gz"

VERSION="$(git -C "${ROOT}" describe --tags --always --dirty 2>/dev/null || date +%Y%m%d)"

rm -rf "${DIST}"
mkdir -p "${DIST}/bin" "${DIST}/eve_view_selector" "${DIST}/share" "${DIST}/scripts"

cp -a "${ROOT}/eve_view_selector/." "${DIST}/eve_view_selector/"
cp "${ROOT}/bin/eve-view-selector" "${DIST}/bin/"
cp -a "${ROOT}/kwin-bridge" "${DIST}/kwin-bridge"
cp "${ROOT}/scripts/install-kwin-bridge.sh" "${DIST}/scripts/"
chmod +x "${DIST}/scripts/install-kwin-bridge.sh" "${DIST}/bin/eve-view-selector"

echo "${VERSION}" > "${DIST}/VERSION"

cat > "${DIST}/share/com.darksharddesign.eve-view-selector.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Version=1.0
Name=EVE View Selector
GenericName=EVE multibox previews
Comment=Live windowed EVE client previews on KDE Wayland
Exec=@INSTALL_ROOT@/bin/eve-view-selector
Path=@INSTALL_ROOT@
Icon=applications-games
Terminal=false
StartupNotify=true
Categories=Game;
Keywords=eve;multibox;preview;kde;
StartupWMClass=com.darksharddesign.eve-view-selector
EOF

cp "${ROOT}/scripts/install-from-dist.sh" "${DIST}/install.sh"
chmod +x "${DIST}/install.sh"

cat > "${DIST}/uninstall.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
INSTALL_ROOT="${INSTALL_ROOT:-${HOME}/.local/share/eve-view-selector}"
DESKTOP_NAME="com.darksharddesign.eve-view-selector.desktop"
rm -f "${HOME}/.local/share/applications/${DESKTOP_NAME}"
rm -f "${HOME}/.local/bin/eve-view-selector"
rm -f "${HOME}/Desktop/${DESKTOP_NAME}" "${HOME}/desktop/${DESKTOP_NAME}" 2>/dev/null || true
rm -rf "${INSTALL_ROOT}"
echo "Removed ${INSTALL_ROOT} and menu/desktop launchers."
echo "KWin script eve-view-bridge was left enabled; disable in System Settings → Window Management if desired."
EOF
chmod +x "${DIST}/uninstall.sh"

cat > "${DIST}/README.txt" <<EOF
EVE View Selector — distribution ${VERSION}
==========================================

You are inside the install folder. Do NOT run tar here.

Quick install (KDE / CachyOS / Arch):

  ./install.sh

Optional:

  ./install.sh --desktop      # shortcut on ~/Desktop too
  ./install.sh --no-kwin-bridge

System packages (once per machine):

  sudo pacman -S python-gobject gtk4 python-dbus python-pillow kde-cli-tools

What install does:

  - Copies app to ~/.local/share/eve-view-selector
  - Adds "EVE View Selector" to the application menu
  - Links ~/.local/bin/eve-view-selector
  - Installs the KWin bridge (previews, click-to-swap, always-on-top on Wayland)

Run:

  eve-view-selector
  # or launch from the app menu

Uninstall:

  ./uninstall.sh

To move to another PC: use the tarball in the parent dist/ folder, not this README path.
After copying eve-view-selector.tar.gz somewhere:

  tar -xzf eve-view-selector.tar.gz
  cd eve-view-selector
  ./install.sh

EOF

mkdir -p "${ROOT}/dist"
tar -C "${ROOT}/dist" -czf "${ARCHIVE}" eve-view-selector

cat > "${ROOT}/dist/INSTALL.txt" <<EOF
EVE View Selector ${VERSION}
============================

Option A — already extracted (git checkout or unzip):

  cd dist/eve-view-selector
  ./install.sh

Option B — from eve-view-selector.tar.gz (this directory):

  tar -xzf eve-view-selector.tar.gz
  cd eve-view-selector
  ./install.sh

The .tar.gz file lives HERE (dist/), not inside eve-view-selector/.

EOF

echo "Built: ${DIST}"
echo "Archive: ${ARCHIVE}"
echo ""
echo "  cd ${DIST} && ./install.sh"
echo "  # tarball: cd ${ROOT}/dist && tar -xzf eve-view-selector.tar.gz && cd eve-view-selector && ./install.sh"