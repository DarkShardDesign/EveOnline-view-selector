"""One independent preview window per selected EVE client."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk

from .config import Settings
from .kwin import EveWindow, preview_window_caption

_CSS_APPLIED = False


def _apply_global_css(settings: Settings) -> None:
    global _CSS_APPLIED
    if _CSS_APPLIED:
        return
    css = f"""
    .eve-client-preview {{
        background-color: #0c0e12;
    }}
    .eve-preview-frame-active {{
        border: 3px solid {settings.active_border};
        border-radius: 4px;
    }}
    .eve-preview-frame-inactive {{
        border: 2px solid {settings.inactive_border};
        border-radius: 4px;
    }}
    .eve-preview-placeholder {{
        color: #a0a0a0;
        padding: 24px;
    }}
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )
    _CSS_APPLIED = True


class ClientPreviewWindow(Gtk.ApplicationWindow):
    """Separate draggable preview; native title bar when enabled (KDE drag)."""

    def __init__(
        self,
        app: Gtk.Application,
        settings: Settings,
        eve_window: EveWindow,
        *,
        stack_index: int,
        on_click: Callable[[str], None],
        on_closed: Callable[[str], None],
        on_open_config: Callable[[], None],
    ) -> None:
        super().__init__(application=app)
        self.settings = settings
        self.eve_window = eve_window
        self._on_click = on_click
        self._on_closed = on_closed
        self._on_open_config = on_open_config
        self._title_mode: bool | None = None

        self.add_css_class("eve-client-preview")
        self.set_resizable(False)
        self._apply_title_bar(settings, eve_window)

        self._frame = Gtk.Frame()
        self._frame.add_css_class("eve-preview-frame-inactive")

        self._media = Gtk.Box()
        self._picture = Gtk.Picture()
        self._picture.set_content_fit(Gtk.ContentFit.FILL)
        self._picture.set_can_shrink(False)
        self._media.append(self._picture)

        self._placeholder = Gtk.Label(label="Loading preview…", xalign=0.5, yalign=0.5)
        self._placeholder.add_css_class("eve-preview-placeholder")

        self._stack = Gtk.Stack()
        self._stack.add_named(self._placeholder, "placeholder")
        self._stack.add_named(self._media, "image")
        self._stack.set_visible_child_name("placeholder")
        self._frame.set_child(self._stack)

        self._pad = Gtk.Box()
        self._pad.set_margin_top(6)
        self._pad.set_margin_bottom(6)
        self._pad.set_margin_start(6)
        self._pad.set_margin_end(6)
        self._pad.append(self._frame)
        self.set_child(self._pad)
        self._sync_preview_dimensions(settings)

        click = Gtk.GestureClick()
        click.connect("released", self._on_preview_clicked)
        self.add_controller(click)

        menu_click = Gtk.GestureClick()
        menu_click.set_button(3)
        menu_click.connect("released", self._on_secondary_click)
        self.add_controller(menu_click)

        self.connect("close-request", self._on_close)
        self.connect("realize", self._on_realize)
        self.connect("notify::mapped", self._on_mapped)
        _apply_global_css(settings)
        self._apply_active_style(eve_window.active)

    @property
    def client_id(self) -> str:
        return self.eve_window.id

    def _apply_title_bar(self, settings: Settings, eve_window: EveWindow) -> None:
        want = settings.show_title_bar
        title = preview_window_caption(eve_window.short_name, show_title_bar=want)
        if self._title_mode == want and want:
            self.set_title(title)
            return
        self._title_mode = want
        self.set_titlebar(None)
        if want:
            self.set_decorated(True)
            self.set_title(title)
        else:
            self.set_decorated(False)
            self.set_title(title)

    def _on_realize(self, *_args) -> None:
        self._apply_keep_above()

    def _on_mapped(self, *_args) -> None:
        self._apply_keep_above()
        self.set_title(
            preview_window_caption(
                self.eve_window.short_name,
                show_title_bar=self.settings.show_title_bar,
            )
        )

    def _apply_keep_above(self) -> None:
        if not hasattr(self, "set_keep_above"):
            return
        self.set_keep_above(self.settings.always_on_top)

    def update_eve_window(self, eve_window: EveWindow) -> None:
        self.eve_window = eve_window
        self.set_title(
            preview_window_caption(
                eve_window.short_name,
                show_title_bar=self.settings.show_title_bar,
            )
        )
        self._apply_active_style(eve_window.active)

    def _chrome_height(self, settings: Settings) -> int:
        return 48 if settings.show_title_bar else 0

    def _sync_preview_dimensions(self, settings: Settings) -> None:
        tw = int(settings.thumbnail_width)
        th = int(settings.thumbnail_height)
        self._media.set_size_request(tw, th)
        self._picture.set_size_request(tw, th)
        self._stack.set_size_request(tw, th)
        pad = 12
        outer_w = tw + pad
        outer_h = th + pad + self._chrome_height(settings)
        self.set_default_size(outer_w, outer_h)
        self.set_size_request(outer_w, outer_h)

    def apply_settings(self, settings: Settings) -> None:
        prev_title = self.settings.show_title_bar
        self.settings = settings
        if prev_title != settings.show_title_bar:
            self._apply_title_bar(settings, self.eve_window)
        else:
            self.set_title(
                preview_window_caption(
                    self.eve_window.short_name,
                    show_title_bar=settings.show_title_bar,
                )
            )
        self._sync_preview_dimensions(settings)
        self._apply_keep_above()

    def _on_secondary_click(self, _gesture, _n_press, _x, _y) -> None:
        self._on_open_config()

    def set_thumbnail_png(self, data: bytes) -> None:
        try:
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
        except GLib.GError:
            return
        self._picture.set_paintable(texture)
        self._stack.set_visible_child_name("image")

    def _on_preview_clicked(self, _gesture, _n_press, _x, _y) -> None:
        self._on_click(self.client_id)

    def _on_close(self, _window) -> bool:
        self._on_closed(self.client_id)
        return False

    def _apply_active_style(self, active: bool) -> None:
        opacity = 1.0 if active else self.settings.inactive_opacity
        self.set_opacity(opacity)
        self._frame.remove_css_class("eve-preview-frame-active")
        self._frame.remove_css_class("eve-preview-frame-inactive")
        self._frame.add_css_class(
            "eve-preview-frame-active" if active else "eve-preview-frame-inactive"
        )