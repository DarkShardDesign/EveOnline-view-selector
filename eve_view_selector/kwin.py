"""KDE KWin integration via the eve-view-bridge script or one-shot JS fallback."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

SCRIPT_PLUGIN = "eve-view-bridge"
KWIN_SCRIPT_GROUP = f"Script-{SCRIPT_PLUGIN}"
KWIN_SCRIPT_FILE = "kwinscriptrc"
COMMAND_KEY = "Command"
KEEP_ABOVE_KEY = "KeepPreviewsAbove"
PREVIEW_TITLES_KEY = "PreviewTitles"


@dataclass(frozen=True)
class EveWindow:
    id: str
    caption: str
    active: bool
    minimized: bool
    x: float
    y: float
    w: float
    h: float

    @property
    def short_name(self) -> str:
        if self.caption.startswith("EVE - "):
            return self.caption[6:].strip()
        return self.caption


def _kread(key: str, default: str = "") -> str:
    result = subprocess.run(
        [
            "kreadconfig6",
            "--file",
            KWIN_SCRIPT_FILE,
            "--group",
            KWIN_SCRIPT_GROUP,
            "--key",
            key,
            "--default",
            default,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return (result.stdout or "").strip()


def _kwrite(key: str, value: str) -> None:
    subprocess.run(
        [
            "kwriteconfig6",
            "--file",
            KWIN_SCRIPT_FILE,
            "--group",
            KWIN_SCRIPT_GROUP,
            "--key",
            key,
            value,
        ],
        check=True,
    )


def bridge_script_enabled() -> bool:
    result = subprocess.run(
        [
            "kreadconfig6",
            "--file",
            "kwinrc",
            "--group",
            "Plugins",
            "--key",
            f"{SCRIPT_PLUGIN}Enabled",
            "--default",
            "false",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip().lower() == "true"


PREVIEW_CAPTION_PREFIX = "EVE View · "


def preview_window_caption(short_name: str, *, show_title_bar: bool) -> str:
    if show_title_bar:
        return short_name
    return f"{PREVIEW_CAPTION_PREFIX}{short_name}"


def preview_layout_key(short_name: str) -> str:
    return short_name.strip()


def list_eve_windows() -> list[EveWindow]:
    return _list_eve_windows_oneshot()


def get_preview_window_positions(
    character_names: list[str],
) -> dict[str, tuple[int, int]]:
    if not character_names:
        return {}
    names_json = json.dumps(character_names, ensure_ascii=False)
    prefix = PREVIEW_CAPTION_PREFIX
    js = f"""
var names = {names_json};
var prefix = {json.dumps(prefix)};
var out = {{}};
workspace.windowList().forEach(function(w) {{
    var c = w.caption.toString();
    for (var i = 0; i < names.length; i++) {{
        var n = names[i];
        if (c === n || c === prefix + n) {{
            var g = w.frameGeometry;
            out[n] = {{x: Math.round(g.x), y: Math.round(g.y)}};
        }}
    }}
}});
print("EVEVIEW_LAYOUT:" + JSON.stringify(out));
"""
    payload = _run_kwin_js(js, marker="EVEVIEW_LAYOUT:")
    if not payload:
        return {}
    data = json.loads(payload)
    return {str(k): (int(v["x"]), int(v["y"])) for k, v in data.items()}


def _stored_preview_titles_json() -> str:
    raw = _kread(PREVIEW_TITLES_KEY, "[]")
    try:
        json.loads(raw)
        return raw
    except json.JSONDecodeError:
        return "[]"


def register_preview_titles(titles: list[str]) -> None:
    _kwrite(PREVIEW_TITLES_KEY, json.dumps(titles, ensure_ascii=False))


def _app_window_js_filter(titles_json: str) -> str:
    """Match setup, preview Gtk apps, and bare character window titles."""
    return f"""
var __previewTitles = {titles_json};
function isEveViewAppWindow(w) {{
    var c = w.caption.toString();
    if (c === "EVE View Selector — Setup") return true;
    if (c.indexOf("EVE View · ") === 0) return true;
    if (c.indexOf("EVE - ") === 0) return false;
    for (var i = 0; i < __previewTitles.length; i++) {{
        if (c === __previewTitles[i]) return true;
    }}
    var cls = w.resourceClass.toString().toLowerCase();
    var rname = w.resourceName.toString().toLowerCase();
    var id = cls + " " + rname;
    if (id.indexOf("eve-view-selector") >= 0) return true;
    if (id.indexOf("darksharddesign") >= 0) return true;
    return false;
}}
"""


def sync_keep_above_setting(enabled: bool, preview_titles: list[str] | None = None) -> None:
    """Persist policy for the KWin bridge script and apply to all app windows."""
    if preview_titles is not None:
        register_preview_titles(preview_titles)
    _kwrite(KEEP_ABOVE_KEY, "true" if enabled else "false")
    sync_all_app_windows_keep_above(enabled)
    payload = json.dumps({"action": "sync_keep_above"}, separators=(",", ":"))
    _kwrite(COMMAND_KEY, payload)
    subprocess.run(
        ["qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"],
        check=False,
    )
    time.sleep(0.12)
    _kwrite(COMMAND_KEY, "")


def sync_all_app_windows_keep_above(keep_above: bool) -> None:
    flag = "true" if keep_above else "false"
    js = (
        _app_window_js_filter(_stored_preview_titles_json())
        + f"""
var keep = {flag};
var n = 0;
workspace.windowList().forEach(function(w) {{
    if (!isEveViewAppWindow(w)) return;
    w.keepAbove = keep;
    n++;
}});
print("EVEVIEW_KEEP_ABOVE:" + n);
"""
    )
    _run_kwin_js(js, marker="EVEVIEW_KEEP_ABOVE:")


def sync_all_previews_keep_above(keep_above: bool) -> None:
    """Alias for preview_window retries."""
    sync_all_app_windows_keep_above(keep_above)


def move_preview_window(character_name: str, x: int, y: int) -> None:
    name = character_name.replace("\\", "\\\\").replace('"', '\\"')
    prefix = PREVIEW_CAPTION_PREFIX.replace("\\", "\\\\").replace('"', '\\"')
    keep = _kread(KEEP_ABOVE_KEY, "true") == "true"
    keep_js = "true" if keep else "false"
    js = f"""
var name = "{name}";
var prefix = "{prefix}";
var target = null;
workspace.windowList().forEach(function(w) {{
    var c = w.caption.toString();
    if (c === name || c === prefix + name) target = w;
}});
if (!target) {{
    print("EVEVIEW_LAYOUT_MOVE:missing");
}} else {{
    var g = target.frameGeometry;
    target.frameGeometry = {{
        x: {int(x)},
        y: {int(y)},
        width: g.width,
        height: g.height
    }};
    target.keepAbove = {keep_js};
    print("EVEVIEW_LAYOUT_MOVE:ok");
}}
"""
    _run_kwin_js(js, marker="EVEVIEW_LAYOUT_MOVE:")


def send_command(action: str, window_id: str) -> None:
    _run_command_oneshot(action, window_id)


def send_command_via_config(action: str, window_id: str) -> None:
    """Optional path if a KWin script watches Command in kwinscriptrc (manual reload)."""
    payload = json.dumps({"action": action, "id": window_id}, separators=(",", ":"))
    _kwrite(COMMAND_KEY, payload)
    subprocess.run(
        ["qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"],
        check=False,
    )
    time.sleep(0.15)
    _kwrite(COMMAND_KEY, "")


def _parse_state_json(raw: str) -> list[EveWindow]:
    data = json.loads(raw)
    windows: list[EveWindow] = []
    for item in data:
        windows.append(
            EveWindow(
                id=str(item["id"]),
                caption=str(item.get("caption", "")),
                active=bool(item.get("active")),
                minimized=bool(item.get("minimized")),
                x=float(item.get("x", 0)),
                y=float(item.get("y", 0)),
                w=float(item.get("w", 0)),
                h=float(item.get("h", 0)),
            )
        )
    return windows


def _run_kwin_js(source: str, marker: str | None = None) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as handle:
        handle.write(source)
        path = handle.name

    tag = f"eve-view-oneshot-{int(time.time() * 1000)}"
    since = datetime.now().strftime("%H:%M:%S")
    try:
        sid = subprocess.check_output(
            [
                "qdbus6",
                "org.kde.KWin",
                "/Scripting",
                "org.kde.kwin.Scripting.loadScript",
                path,
                tag,
            ],
            text=True,
        ).strip()
        subprocess.run(
            ["qdbus6", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.start"],
            check=False,
            capture_output=True,
        )
        subprocess.run(
            ["qdbus6", "org.kde.KWin", f"/Scripting/Script{sid}", "org.kde.kwin.Script.run"],
            check=True,
            capture_output=True,
        )
        time.sleep(0.2)
        if marker:
            log = subprocess.check_output(
                [
                    "journalctl",
                    "--user",
                    "-u",
                    "plasma-kwin_wayland.service",
                    "--since",
                    since,
                    "-n",
                    "80",
                    "--output",
                    "cat",
                ],
                text=True,
            )
            for line in reversed(log.splitlines()):
                if marker in line:
                    idx = line.index(marker)
                    return line[idx + len(marker) :]
        return ""
    finally:
        Path(path).unlink(missing_ok=True)
        subprocess.run(
            ["qdbus6", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", tag],
            check=False,
            capture_output=True,
        )


def _list_eve_windows_oneshot() -> list[EveWindow]:
    js = r"""
function isEve(w) {
    var c = w.caption.toString();
    if (c.indexOf("EVE - ") === 0) return true;
    return false;
}
var out = [];
workspace.windowList().forEach(function(w) {
    if (!isEve(w)) return;
    var g = w.frameGeometry;
    out.push({
        id: w.internalId.toString(),
        caption: w.caption.toString(),
        active: w.active,
        minimized: w.minimized,
        x: g.x, y: g.y, w: g.width, h: g.height
    });
});
print("EVEVIEW_STATE:" + JSON.stringify(out));
"""
    payload = _run_kwin_js(js, marker="EVEVIEW_STATE:")
    if not payload:
        return []
    data = json.loads(payload)
    return _parse_state_json(json.dumps(data))


def _run_command_oneshot(action: str, window_id: str) -> None:
    wid = re.sub(r"[^0-9a-fA-F{}-]", "", window_id)
    js = f"""
function isEve(w) {{
    var c = w.caption.toString();
    return c.indexOf("EVE - ") === 0;
}}
var target = null;
workspace.windowList().forEach(function(w) {{
    if (w.internalId.toString() === "{wid}") target = w;
}});
if (!target) {{ print("EVEVIEW_DONE:missing"); }}
else {{
    if (target.minimized) target.minimized = false;
    if ("{action}" === "swap") {{
        var active = null;
        workspace.windowList().forEach(function(win) {{
            if (isEve(win) && win.active) active = win;
        }});
        if (active && active.internalId.toString() !== "{wid}") {{
            var g1 = active.frameGeometry;
            var g2 = target.frameGeometry;
            active.frameGeometry = g2;
            target.frameGeometry = g1;
        }}
    }}
    target.desktop = workspace.currentDesktop;
    workspace.activeWindow = target;
    print("EVEVIEW_DONE:ok");
}}
"""
    _run_kwin_js(js)