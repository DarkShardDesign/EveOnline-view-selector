"""Capture EVE window thumbnails via KWin ScreenShot2 D-Bus."""

from __future__ import annotations

import os
from io import BytesIO

import dbus
from PIL import Image


def capture_window_thumbnail(
    window_id: str,
    width: int,
    height: int,
    *,
    super_sample: int = 2,
) -> Image.Image | None:
    bus = dbus.SessionBus()
    shot = bus.get_object("org.kde.KWin", "/org/kde/KWin/ScreenShot2")
    iface = dbus.Interface(shot, "org.kde.KWin.ScreenShot2")

    read_fd, write_fd = os.pipe()
    fd = dbus.types.UnixFd(write_fd)
    options = dbus.Dictionary({"include-decoration": False}, signature="sv")

    try:
        result = iface.CaptureWindow(window_id, options, fd)
    except dbus.DBusException:
        os.close(read_fd)
        os.close(write_fd)
        return None
    finally:
        os.close(write_fd)

    meta = {str(key): value for key, value in result.items()}
    if meta.get("type") != "raw":
        os.close(read_fd)
        return None

    target_w = int(width)
    target_h = int(height)
    capture_w = int(meta["width"])
    capture_h = int(meta["height"])
    stride = int(meta["stride"])
    need = stride * capture_h

    buf = bytearray()
    while len(buf) < need:
        chunk = os.read(read_fd, need - len(buf))
        if not chunk:
            break
        buf.extend(chunk)
    os.close(read_fd)

    if len(buf) < stride * capture_h:
        return None

    img = Image.frombytes("RGBA", (capture_w, capture_h), bytes(buf), "raw", "BGRA", stride)
    img = img.convert("RGB")
    sample_w = max(target_w * super_sample, target_w)
    sample_h = max(target_h * super_sample, target_h)
    img.thumbnail((sample_w, sample_h), Image.Resampling.BILINEAR)
    return fit_image_to_box(img, target_w, target_h)


def fit_image_to_box(img: Image.Image, box_width: int, box_height: int) -> Image.Image:
    """Scale to fit inside the box, then pad to exact preview dimensions."""
    fitted = img.copy()
    fitted.thumbnail((box_width, box_height), Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", (box_width, box_height), (12, 14, 18))
    offset_x = (box_width - fitted.width) // 2
    offset_y = (box_height - fitted.height) // 2
    canvas.paste(fitted, (offset_x, offset_y))
    return canvas


def pil_to_bytes(img: Image.Image) -> bytes:
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()