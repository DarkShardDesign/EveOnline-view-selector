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
sudo pacman -S python-gobject gtk4 python-dbus python-pillow kde-cli-tools
```

Preview **always on top** on Plasma Wayland uses the **KWin bridge** (`keepAbove` on app windows). Each preview uses its own Wayland app id so Plasma does not tab them into one strip. After updates, rebuild (`./scripts/make-dist.sh`), run `./install.sh`, and `./scripts/install-kwin-bridge.sh` if the bridge changed.

EVE clients must use windowed mode (`EVE - Character Name` titles).

## Config

`~/.config/eve-view-selector/config.json`

Preview layout positions are saved under `preview_layout` (keyed by character short name).

## Start menu / desktop (CachyOS / KDE)

### Installed copy (recommended)

Build a distribution folder (or tarball), then one-command install:

```bash
./scripts/make-dist.sh
cd dist/eve-view-selector
./install.sh              # app + menu + KWin bridge + ~/.local/bin link
./install.sh --desktop    # also ~/Desktop shortcut
```

Copy to another PC — **either** copy the folder **or** the tarball:

```bash
# Folder (from repo): already at dist/eve-view-selector — just run ./install.sh there.

# Tarball (file is dist/eve-view-selector.tar.gz, one level above the folder):
cd dist
tar -xzf eve-view-selector.tar.gz
cd eve-view-selector
./install.sh
```

Do not run `tar` from inside `dist/eve-view-selector/`; the `.tar.gz` is in `dist/`.

Uninstall from the installed copy: `./uninstall.sh` (or remove `~/.local/share/eve-view-selector` manually).

### Run from git checkout (dev)

```bash
./scripts/install-desktop-entry.sh
./scripts/install-desktop-entry.sh --desktop
```

Uses the repo path directly; re-run if you move the checkout.

On Plasma, a new desktop icon may need **Right click → Allow Launching** once.

## License

Released under the [MIT License](LICENSE). Free to use, modify, and distribute.

**Use at your own risk.** This project is not affiliated with or endorsed by CCP Games. You are responsible for compliance with EVE Online’s terms of service and any applicable laws.