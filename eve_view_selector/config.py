"""User configuration for EVE View Selector."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "eve-view-selector"
CONFIG_PATH = CONFIG_DIR / "config.json"


@dataclass
class Settings:
    thumbnail_width: int = 240
    thumbnail_height: int = 150
    preview_fps: float = 15.0
    margin: int = 12
    start_x: int = 40
    start_y: int = 80
    always_on_top: bool = True
    hide_active_preview: bool = False
    swap_geometry_on_click: bool = True
    inactive_opacity: float = 0.85
    active_border: str = "#f0b429"
    inactive_border: str = "#333333"
    show_title_bar: bool = True
    show_config_on_launch: bool = True
    selected_client_ids: list[str] = field(default_factory=list)
    setup_complete: bool = False
    # Character short name -> last preview window position (pixels, top-left).
    preview_layout: dict[str, dict[str, int]] = field(default_factory=dict)

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(self.__dict__, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls) -> Settings:
        if not CONFIG_PATH.is_file():
            settings = cls()
            settings.save()
            return settings
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        defaults = cls().__dict__
        filtered = {k: raw[k] for k in defaults if k in raw and not k.startswith("_")}
        settings = cls(**filtered)
        if "setup_complete" not in raw:
            settings.setup_complete = True
        if "show_title_bar" not in raw:
            if raw.get("show_character_titles") is False:
                settings.show_title_bar = False
            else:
                settings.show_title_bar = True
        if "selected_client_ids" not in raw:
            settings.selected_client_ids = []
        if "show_config_on_launch" not in raw:
            settings.show_config_on_launch = True
        if "preview_layout" not in raw:
            settings.preview_layout = {}
        return settings

    def clamp_thumbnail_size(self) -> None:
        self.thumbnail_width = max(100, min(640, int(self.thumbnail_width)))
        self.thumbnail_height = max(80, min(400, int(self.thumbnail_height)))

    def clamp_preview_fps(self) -> None:
        self.preview_fps = max(1.0, min(30.0, float(self.preview_fps)))

    def is_client_selected(self, window_id: str) -> bool:
        if not self.selected_client_ids:
            return False
        return window_id in self.selected_client_ids