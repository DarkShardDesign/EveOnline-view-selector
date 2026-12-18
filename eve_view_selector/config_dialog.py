"""Pre-preview configuration window."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk

from .config import Settings
from .kwin import EveWindow, list_eve_windows, sync_keep_above_setting
from .layer_shell_util import apply_app_keep_above


class ConfigDialog(Gtk.ApplicationWindow):
    def __init__(
        self,
        app: Gtk.Application,
        settings: Settings,
        *,
        on_confirm: Callable[[Settings, list[EveWindow]], None],
        on_cancel: Callable[[], None],
    ) -> None:
        super().__init__(application=app)
        self._settings = settings
        self._on_confirm = on_confirm
        self._on_cancel = on_cancel
        self._clients: list[EveWindow] = []
        self._checks: dict[str, Gtk.CheckButton] = {}
        self._executor = ThreadPoolExecutor(max_workers=1)

        self.set_title("EVE View Selector — Setup")
        self.set_default_size(480, 520)
        self.set_resizable(True)
        self.set_size_request(400, 400)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_margin_top(16)
        outer.set_margin_bottom(16)
        outer.set_margin_start(16)
        outer.set_margin_end(16)
        self.set_child(outer)

        intro = Gtk.Label(
            label=(
                "Pick EVE clients and options. This window stays open — minimize it and use "
                "Ctrl+, or right‑click a preview to bring it back."
            ),
            wrap=True,
            xalign=0,
        )
        outer.append(intro)

        client_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        client_header.append(Gtk.Label(label="Clients", xalign=0, hexpand=True))
        refresh_btn = Gtk.Button(label="Refresh list")
        refresh_btn.connect("clicked", lambda *_: self._refresh_clients())
        client_header.append(refresh_btn)
        outer.append(client_header)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.set_min_content_height(120)
        self._client_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.set_child(self._client_list)
        outer.append(scroll)

        self._client_status = Gtk.Label(label="Loading clients…", xalign=0, wrap=True)
        outer.append(self._client_status)

        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        outer.append(grid)

        self._width = Gtk.SpinButton.new_with_range(100, 640, 10)
        self._width.set_value(settings.thumbnail_width)
        self._height = Gtk.SpinButton.new_with_range(80, 400, 10)
        self._height.set_value(settings.thumbnail_height)
        self._fps = Gtk.SpinButton.new_with_range(1, 30, 1)
        self._fps.set_value(settings.preview_fps)
        self._fps.set_digits(0)

        grid.attach(Gtk.Label(label="Preview width (px)", xalign=0), 0, 0, 1, 1)
        grid.attach(self._width, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label="Preview height (px)", xalign=0), 0, 1, 1, 1)
        grid.attach(self._height, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label="Preview refresh (FPS)", xalign=0), 0, 2, 1, 1)
        grid.attach(self._fps, 1, 2, 1, 1)

        self._always_on_top = Gtk.CheckButton(label="Always on top")
        self._always_on_top.set_active(settings.always_on_top)
        self._always_on_top.connect("toggled", self._on_always_on_top_toggled)
        grid.attach(self._always_on_top, 0, 3, 2, 1)

        self._show_title_bar = Gtk.CheckButton(label="Show preview window title bar (drag here)")
        self._show_title_bar.set_active(settings.show_title_bar)
        grid.attach(self._show_title_bar, 0, 4, 2, 1)

        self._show_config_on_launch = Gtk.CheckButton(
            label="Show this setup window when the app starts"
        )
        self._show_config_on_launch.set_active(settings.show_config_on_launch)
        grid.attach(self._show_config_on_launch, 0, 5, 2, 1)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, halign=Gtk.Align.END)
        self._cancel_btn = Gtk.Button(label="Quit")
        self._cancel_btn.connect("clicked", lambda *_: self._cancel())
        buttons.append(self._cancel_btn)
        self._confirm_btn = Gtk.Button(label="Start previews")
        self._confirm_btn.add_css_class("suggested-action")
        self._confirm_btn.connect("clicked", lambda *_: self._confirm())
        buttons.append(self._confirm_btn)
        outer.append(buttons)

        self.connect("close-request", self._on_close_request)
        self.connect("realize", self._on_realize_keep_above)
        self.connect("notify::mapped", self._on_realize_keep_above)
        apply_app_keep_above(self, enabled=settings.always_on_top)
        self._refresh_clients()

    def apply_keep_above(self, enabled: bool) -> None:
        self._settings.always_on_top = enabled
        apply_app_keep_above(self, enabled=enabled)

    def _on_always_on_top_toggled(self, _check) -> None:
        enabled = self._always_on_top.get_active()
        apply_app_keep_above(self, enabled=enabled)
        try:
            sync_keep_above_setting(enabled, preview_titles=None)
        except Exception:
            pass

    def _on_realize_keep_above(self, *_args) -> None:
        apply_app_keep_above(self, enabled=self._settings.always_on_top)

    def sync_from_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._width.set_value(settings.thumbnail_width)
        self._height.set_value(settings.thumbnail_height)
        self._fps.set_value(settings.preview_fps)
        self._always_on_top.set_active(settings.always_on_top)
        self._show_title_bar.set_active(settings.show_title_bar)
        self._show_config_on_launch.set_active(settings.show_config_on_launch)

    def set_mode(self, *, editing: bool) -> None:
        self._confirm_btn.set_label("Apply changes" if editing else "Start previews")
        self._cancel_btn.set_label("Quit")

    def _on_close_request(self, _window) -> bool:
        self._cancel()
        return True

    def shutdown_executor(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _cancel(self) -> None:
        self._on_cancel()

    def _refresh_clients(self) -> None:
        self._client_status.set_label("Scanning for EVE clients…")

        future = self._executor.submit(list_eve_windows)

        def done(fut) -> None:
            try:
                clients = fut.result()
            except Exception:
                clients = []
            GLib.idle_add(lambda c=clients: (self._show_clients(c), False)[1])

        future.add_done_callback(done)

    def _show_clients(self, clients: list[EveWindow]) -> None:
        self._clients = clients
        for child in list(self._client_list):
            self._client_list.remove(child)
        self._checks.clear()

        if not clients:
            self._client_status.set_label(
                'No clients found. Log in with a window titled "EVE - …" and click Refresh.'
            )
            return

        selected = set(self._settings.selected_client_ids)
        default_all = not selected

        for client in sorted(clients, key=lambda c: c.caption.lower()):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            check = Gtk.CheckButton()
            check.set_active(client.id in selected if not default_all else True)
            label = Gtk.Label(label=client.short_name, xalign=0, hexpand=True)
            row.append(check)
            row.append(label)
            self._client_list.append(row)
            self._checks[client.id] = check

        self._client_status.set_label(f"Found {len(clients)} client(s). Select at least one.")

    def _confirm(self) -> None:
        selected_ids = [wid for wid, chk in self._checks.items() if chk.get_active()]
        if not selected_ids:
            self._client_status.set_label("Select at least one client before starting.")
            return

        self._settings.thumbnail_width = int(self._width.get_value())
        self._settings.thumbnail_height = int(self._height.get_value())
        self._settings.preview_fps = float(self._fps.get_value())
        self._settings.always_on_top = self._always_on_top.get_active()
        self._settings.show_title_bar = self._show_title_bar.get_active()
        self._settings.show_config_on_launch = self._show_config_on_launch.get_active()
        self._settings.selected_client_ids = selected_ids
        self._settings.clamp_thumbnail_size()
        self._settings.clamp_preview_fps()
        self._settings.setup_complete = True
        self._settings.save()

        selected_clients = [c for c in self._clients if c.id in selected_ids]
        self._on_confirm(self._settings, selected_clients)
        self.set_mode(editing=True)