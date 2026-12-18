"""GTK application: live EVE client previews on KDE Wayland."""

from __future__ import annotations

import os
import signal
import sys
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib, Gtk

from .config import Settings
from .config_dialog import ConfigDialog
from .kwin import (
    EveWindow,
    get_preview_window_positions,
    list_eve_windows,
    move_preview_window,
    preview_layout_key,
    preview_window_caption,
    send_command,
    sync_all_app_windows_keep_above,
    sync_keep_above_setting,
)
from .preview_window import ClientPreviewWindow
from .screenshot import capture_window_thumbnail, pil_to_bytes


class EveViewSelectorApp(Gtk.Application):
    def __init__(self, *, force_config: bool = False, skip_config: bool = False) -> None:
        super().__init__(application_id="com.darksharddesign.eve-view-selector")
        self._force_config = force_config
        self._skip_config = skip_config
        self.settings = Settings.load()
        self._config_dialog: ConfigDialog | None = None
        # Keyed by character layout key (stable); not KWin internal id (changes / glitches on swap).
        self._preview_windows: dict[str, ClientPreviewWindow] = {}
        self._selected_character_keys: set[str] = set()
        self._poll_source: int | None = None
        self._thumb_source: int | None = None
        self._known_windows: list[EveWindow] = []
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._poll_in_flight = False
        self._thumb_busy: set[str] = set()
        self._user_closed_previews: set[str] = set()  # layout keys
        self._sigint_count = 0

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        action = Gio.SimpleAction.new("preferences", None)
        action.connect("activate", lambda *_a, **_k: self._open_config())
        self.add_action(action)
        self.set_accels_for_action("app.preferences", ["<Primary>comma"])

    def do_shutdown(self) -> None:
        self._save_preview_layout()
        if self._config_dialog is not None:
            if hasattr(self._config_dialog, "shutdown_executor"):
                self._config_dialog.shutdown_executor()
            self._config_dialog.destroy()
            self._config_dialog = None
        self._executor.shutdown(wait=False, cancel_futures=True)
        Gtk.Application.do_shutdown(self)

    def do_activate(self) -> None:
        if self._force_config or (
            not self._skip_config and self.settings.show_config_on_launch
        ):
            self._open_config()
            return
        self._start_previews()

    def _open_config(self) -> None:
        editing = bool(self._preview_windows)
        if self._config_dialog is not None:
            self._config_dialog.sync_from_settings(self.settings)
            self._config_dialog.set_mode(editing=editing)
            self._config_dialog._refresh_clients()
            self._config_dialog.present()
            return
        dialog = ConfigDialog(
            self,
            self.settings,
            on_confirm=self._on_config_confirmed,
            on_cancel=self._on_config_cancelled,
        )
        dialog.set_mode(editing=editing)
        self._config_dialog = dialog
        dialog.present()

    def _on_config_cancelled(self) -> None:
        self._force_quit()

    def _force_quit(self) -> None:
        self._stop_timers()
        self._save_preview_layout()
        self._destroy_previews()
        if self._config_dialog is not None:
            if hasattr(self._config_dialog, "shutdown_executor"):
                self._config_dialog.shutdown_executor()
            self._config_dialog.destroy()
            self._config_dialog = None
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.quit()
        GLib.timeout_add(400, lambda: (os._exit(0), False)[1])

    def _exit_application(self) -> None:
        self._force_quit()

    def _stop_timers(self) -> None:
        if self._poll_source is not None:
            GLib.source_remove(self._poll_source)
            self._poll_source = None
        if self._thumb_source is not None:
            GLib.source_remove(self._thumb_source)
            self._thumb_source = None

    def _on_config_confirmed(self, settings: Settings, clients: list[EveWindow]) -> None:
        self.settings = settings
        self._selected_character_keys = {
            preview_layout_key(c.short_name) for c in clients
        }
        self._user_closed_previews.clear()
        self._destroy_previews()
        self._open_previews_now(clients)
        self._apply_settings_to_previews()
        self._ensure_poll()
        self._ensure_thumbnails()
        GLib.idle_add(self._schedule_window_poll)

    def _preview_titles(self) -> list[str]:
        return [
            preview_window_caption(
                p.eve_window.short_name,
                show_title_bar=self.settings.show_title_bar,
            )
            for p in self._preview_windows.values()
        ]

    def _apply_settings_to_previews(self) -> None:
        sync_keep_above_setting(
            self.settings.always_on_top,
            self._preview_titles(),
        )
        if self._config_dialog is not None:
            self._config_dialog.apply_keep_above(self.settings.always_on_top)
        for preview in self._preview_windows.values():
            preview.apply_settings(self.settings)
        self._restart_thumbnail_timer()
        for window in self._known_windows:
            if self.settings.hide_active_preview and window.active:
                continue
            self._schedule_thumbnail(window)

    def _start_previews(self) -> None:
        if not self.settings.selected_client_ids:
            self._open_config()
            return
        self._ensure_poll()
        self._ensure_thumbnails()
        self._schedule_window_poll()

    def _open_previews_now(self, clients: list[EveWindow]) -> None:
        if not clients:
            return
        self._apply_window_list(clients)

    def _destroy_previews(self) -> None:
        for window in list(self._preview_windows.values()):
            window.destroy()
        self._preview_windows.clear()

    def _preview_outer_height(self) -> int:
        chrome = 48 if self.settings.show_title_bar else 0
        return int(self.settings.thumbnail_height) + 12 + chrome

    def _default_preview_xy(self, stack_index: int) -> tuple[int, int]:
        x = int(self.settings.start_x)
        y = int(self.settings.start_y) + stack_index * (
            self._preview_outer_height() + int(self.settings.margin)
        )
        return x, y

    def _layout_xy_for(self, eve_window: EveWindow, stack_index: int) -> tuple[int, int]:
        key = preview_layout_key(eve_window.short_name)
        saved = self.settings.preview_layout.get(key)
        if saved and "x" in saved and "y" in saved:
            return int(saved["x"]), int(saved["y"])
        return self._default_preview_xy(stack_index)

    def _save_preview_layout(self) -> None:
        if not self._preview_windows:
            return
        names = [
            preview_layout_key(p.eve_window.short_name)
            for p in self._preview_windows.values()
        ]
        try:
            positions = get_preview_window_positions(names)
        except Exception:
            return
        if not positions:
            return
        layout = dict(self.settings.preview_layout)
        for name, (x, y) in positions.items():
            layout[name] = {"x": x, "y": y}
        self.settings.preview_layout = layout
        self.settings.save()

    def _restore_preview_position(self, character_name: str, x: int, y: int) -> None:
        def place(*_args) -> bool:
            try:
                move_preview_window(character_name, x, y)
            except Exception:
                pass
            return False

        def re_keep_above(*_args) -> bool:
            if self.settings.always_on_top:
                try:
                    sync_all_app_windows_keep_above(True)
                except Exception:
                    pass
            return False

        for delay_ms in (120, 400, 900):
            GLib.timeout_add(delay_ms, place)
        GLib.timeout_add(1100, re_keep_above)

    def _ensure_poll(self) -> None:
        if self._poll_source is not None:
            return
        self._poll_source = GLib.timeout_add(1200, self._on_poll_timer)

    def _thumbnail_interval_ms(self) -> int:
        self.settings.clamp_preview_fps()
        return max(16, int(1000 / self.settings.preview_fps))

    def _restart_thumbnail_timer(self) -> None:
        if self._thumb_source is not None:
            GLib.source_remove(self._thumb_source)
            self._thumb_source = None
        self._ensure_thumbnails()

    def _ensure_thumbnails(self) -> None:
        if self._thumb_source is not None:
            return
        self._thumb_source = GLib.timeout_add(
            self._thumbnail_interval_ms(),
            self._on_thumbnail_timer,
        )

    def _on_poll_timer(self) -> bool:
        self._schedule_window_poll()
        return True

    def _on_thumbnail_timer(self) -> bool:
        for window in self._known_windows:
            if self.settings.is_client_selected(window.id):
                self._schedule_thumbnail(window)
        return True

    def _schedule_window_poll(self, *_args) -> None:
        if self._poll_in_flight:
            return
        self._poll_in_flight = True

        future = self._executor.submit(list_eve_windows)

        def done(fut) -> None:
            try:
                windows = fut.result()
            except Exception:
                windows = []
            GLib.idle_add(self._apply_window_list, windows)

        future.add_done_callback(done)

    def _refresh_selected_character_keys(self, windows: list[EveWindow]) -> None:
        if self._selected_character_keys:
            return
        by_id = {w.id: preview_layout_key(w.short_name) for w in windows}
        self._selected_character_keys = {
            by_id[wid]
            for wid in self.settings.selected_client_ids
            if wid in by_id
        }

    def _selected_eve_windows(self, windows: list[EveWindow]) -> list[EveWindow]:
        self._refresh_selected_character_keys(windows)
        if self._selected_character_keys:
            return [
                w
                for w in windows
                if preview_layout_key(w.short_name) in self._selected_character_keys
            ]
        return [w for w in windows if self.settings.is_client_selected(w.id)]

    def _apply_window_list(self, windows: list[EveWindow]) -> None:
        self._poll_in_flight = False
        if not windows:
            return

        selected = self._selected_eve_windows(windows)
        self._known_windows = selected
        self.settings.selected_client_ids = [w.id for w in selected]
        by_name = {preview_layout_key(w.short_name): w for w in selected}
        live_keys = set(by_name)

        for key in list(self._preview_windows):
            if key not in live_keys:
                self._preview_windows.pop(key).destroy()

        need_keep_above_sync = False
        for index, eve_window in enumerate(sorted(selected, key=lambda w: w.caption.lower())):
            key = preview_layout_key(eve_window.short_name)
            if key in self._user_closed_previews:
                continue
            if self.settings.hide_active_preview and eve_window.active:
                preview = self._preview_windows.get(key)
                if preview is not None:
                    preview.set_visible(False)
                continue

            preview = self._preview_windows.get(key)
            if preview is None:
                preview = ClientPreviewWindow(
                    self,
                    self.settings,
                    eve_window,
                    stack_index=index,
                    on_click=self._on_preview_clicked,
                    on_closed=self._on_preview_closed,
                    on_open_config=self._open_config,
                )
                self._preview_windows[key] = preview
                need_keep_above_sync = True
                px, py = self._layout_xy_for(eve_window, index)
                preview.present()
                self._restore_preview_position(key, px, py)
            else:
                preview.set_visible(True)
                preview.update_eve_window(eve_window)

            self._schedule_thumbnail(eve_window)

        if need_keep_above_sync:
            sync_keep_above_setting(
                self.settings.always_on_top,
                self._preview_titles(),
            )

    def _schedule_thumbnail(self, window: EveWindow) -> None:
        if window.id in self._thumb_busy:
            return
        self._thumb_busy.add(window.id)
        settings = self.settings

        def work() -> tuple[str, bytes | None]:
            image = capture_window_thumbnail(
                window.id,
                settings.thumbnail_width,
                settings.thumbnail_height,
            )
            if image is None:
                return window.id, None
            return window.id, pil_to_bytes(image)

        future = self._executor.submit(work)

        def done(fut) -> None:
            try:
                window_id, png = fut.result()
            except Exception:
                GLib.idle_add(self._thumb_finished, window.id)
                return
            if png is None:
                GLib.idle_add(self._thumb_finished, window.id)
                return
            GLib.idle_add(self._apply_thumbnail, window_id, png)

        future.add_done_callback(done)

    def _thumb_finished(self, window_id: str) -> bool:
        self._thumb_busy.discard(window_id)
        return False

    def _apply_thumbnail(self, window_id: str, png: bytes) -> bool:
        self._thumb_busy.discard(window_id)
        preview = next(
            (p for p in self._preview_windows.values() if p.client_id == window_id),
            None,
        )
        if preview is None:
            return False
        preview.set_thumbnail_png(png)
        return False

    def _on_preview_clicked(self, window_id: str) -> None:
        action = "swap" if self.settings.swap_geometry_on_click else "activate"

        def work() -> None:
            send_command(action, window_id)

        self._executor.submit(work)
        # Window list is updated on the regular timer; an immediate poll after swap used to
        # briefly miss clients and tear down preview windows (keyed by unstable KWin ids).

    def _on_preview_closed(self, layout_key: str) -> None:
        self._preview_windows.pop(layout_key, None)
        self._user_closed_previews.add(layout_key)
        if not self._preview_windows and self._config_dialog is None:
            self._exit_application()


_APP_FLAGS = frozenset({"--no-config", "--settings", "--setup"})


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv
    force_config = "--settings" in argv or "--setup" in argv
    skip_config = "--no-config" in argv
    gtk_argv = [argv[0], *[a for a in argv[1:] if a not in _APP_FLAGS]]
    app = EveViewSelectorApp(force_config=force_config, skip_config=skip_config)

    def on_sigint(*_args) -> bool:
        app._sigint_count += 1
        GLib.idle_add(lambda: (app._force_quit(), False)[1])
        if app._sigint_count >= 2:
            os._exit(130)
        return True

    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, on_sigint)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, on_sigint)

    try:
        return app.run(gtk_argv)
    except KeyboardInterrupt:
        return 130