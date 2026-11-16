#!/usr/bin/env bash
# Build dist/eve-view-selector/ — a portable folder you can copy and run install.sh from.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST="${ROOT}/dist/eve-view-selector"

rm -rf "${DIST}"
mkdir -p "${DIST}/bin" "${DIST}/eve_view_selector" "${DIST}/share"

cp -a "${ROOT}/eve_view_selector/." "${DIST}/eve_view_selector/"
cp "${ROOT}/bin/eve-view-selector" "${DIST}/bin/"

# Desktop template for installed location (not repo path).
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
chmod +x "${DIST}/install.sh" "${DIST}/bin/eve-view-selector"

cat > "${DIST}/README.txt" <<EOF
EVE View Selector (distribution)

Install (menu + ~/.local/share/eve-view-selector):

  ./install.sh
  ./install.sh --desktop

Requirements: python3, gtk4, PyGObject, python-dbus, python-pillow
(KWin bridge: run scripts/install-kwin-bridge.sh from full repo if needed)

Uninstall: rm -rf ~/.local/share/eve-view-selector
           rm ~/.local/share/applications/com.darksharddesign.eve-view-selector.desktop
           rm ~/.local/bin/eve-view-selector
EOF

echo "Built: ${DIST}"
echo "  cd ${DIST} && ./install.sh"