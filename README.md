# EVE View Selector

Linux alternative to **EVE-O Preview** for multiboxing on **KDE Plasma (Wayland)** — including CachyOS.

## Flow

1. Run `./bin/eve-view-selector`
2. **Setup window**: pick EVE clients, preview size, always-on-top, title bar on/off
3. **Start previews** → one **separate window per client**
4. Drag previews by the **normal window title bar** (when enabled)
5. Click a preview to focus that client and swap geometry with the active one

Use **Refresh list** in setup if clients were not logged in yet.

Skip setup on launch: uncheck *Show this setup window when the app starts*, or run with `--no-config`.

Reopen setup while previews are running:

- **Ctrl+,**
- **Right‑click** a preview (optional shortcut)

Close the **setup window** (X or **Quit**) to quit the app entirely. Closing a preview keeps it closed until you **Apply changes** again.

## Requirements

```bash
sudo pacman -S python-gobject gtk4 python-dbus python-pillow
```

EVE clients must use windowed mode (`EVE - Character Name` titles).

## Config

`~/.config/eve-view-selector/config.json`

Preview layout positions are saved under `preview_layout` (keyed by character short name).

## Start menu / desktop (CachyOS / KDE)

### Installed copy (recommended)

Build a small distribution folder, then install to `~/.local/share/eve-view-selector`:

```bash
./scripts/make-dist.sh
cd dist/eve-view-selector
./install.sh              # application menu + ~/.local/bin link
./install.sh --desktop    # also ~/Desktop shortcut
```

You can copy `dist/eve-view-selector` to another machine or USB and run `install.sh` there.

### Run from git checkout (dev)

```bash
./scripts/install-desktop-entry.sh
./scripts/install-desktop-entry.sh --desktop
```

Uses the repo path directly; re-run if you move the checkout.

On Plasma, a new desktop icon may need **Right click → Allow Launching** once.