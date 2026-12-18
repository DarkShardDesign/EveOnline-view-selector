"""Keep-above helpers (KWin handles Plasma Wayland; GTK call is best-effort only)."""

from __future__ import annotations

from gi.repository import Gtk


def apply_app_keep_above(window: Gtk.Window, *, enabled: bool) -> None:
    if hasattr(window, "set_keep_above"):
        window.set_keep_above(enabled)