"""Wallpaper color extraction and accessible desktop palette generation."""

from __future__ import annotations

import colorsys
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from . import paths


class PaletteError(RuntimeError):
    pass


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return tuple(round(x * (1 - amount) + y * amount) for x, y in zip(a, b, strict=True))


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{max(0, min(255, c)):02x}" for c in rgb)


def _luminance(rgb: tuple[int, int, int]) -> float:
    def linear(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = map(linear, rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    x, y = sorted((_luminance(a), _luminance(b)))
    return (y + 0.05) / (x + 0.05)


def _readable(
    color: tuple[int, int, int], background: tuple[int, int, int], dark: bool
) -> tuple[int, int, int]:
    target = (255, 255, 255) if dark else (0, 0, 0)
    if contrast(color, background) >= 4.5:
        return color
    low, high = 0.0, 1.0
    for _ in range(12):
        middle = (low + high) / 2
        if contrast(_mix(color, target, middle), background) >= 4.5:
            high = middle
        else:
            low = middle
    return _mix(color, target, high)


# Most transparent the bar gets; the blur behind it carries the rest.
BAR_OPACITY_MIN = 0.2


def _histogram(data: bytes) -> Counter:
    # Quantization keeps small antialiasing differences from dominating the histogram.
    return Counter(
        tuple(min(255, (v // 16) * 16 + 8) for v in data[i : i + 3]) for i in range(0, len(data), 3)
    )


def _bar_opacity(
    histogram: Counter,
    background: tuple[int, int, int],
    foreground: tuple[int, int, int],
    dark: bool,
) -> float:
    # Protect text against the brightest (or darkest for a light theme) 5% of
    # the pixels behind the bar, while allowing dark wallpapers to retain transparency.
    ranked = sorted(histogram, key=_luminance, reverse=dark)
    threshold = max(1, math.ceil(sum(histogram.values()) * 0.05))
    count = 0
    behind = ranked[0]
    for color in ranked:
        count += histogram[color]
        behind = color
        if count >= threshold:
            break
    low, high = BAR_OPACITY_MIN, 0.85
    if contrast(foreground, _mix(behind, background, low)) >= 4.5:
        return low
    for _ in range(12):
        middle = (low + high) / 2
        if contrast(foreground, _mix(behind, background, middle)) >= 4.5:
            high = middle
        else:
            low = middle
    return min(0.85, math.ceil(high * 100) / 100)


def from_pixels(data: bytes, dark: bool = True, opacity: float = 0.78,
                bar_data: bytes | None = None, *, preferences=None) -> dict[str, Any]:
    """bar_data: the pixels the bar sits on (defaults to the whole image)."""
    if not data or len(data) % 3:
        raise PaletteError("image produced no valid RGB pixels")
    histogram = _histogram(data)
    bar_histogram = _histogram(bar_data) if bar_data and not len(bar_data) % 3 else histogram
    dominant = histogram.most_common(1)[0][0]
    prefs = preferences or {}
    mode = prefs.get("mode")
    if mode == "auto":
        dark = sum(_luminance(c) * n for c, n in histogram.items()) / histogram.total() < 0.4
    elif mode in ("light", "dark"):
        dark = mode == "dark"
    candidates = []
    for rgb, count in histogram.items():
        hue, saturation, value = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
        if saturation >= 0.15 and value >= 0.12:
            candidates.append((math.sqrt(count) * saturation * (0.5 + value / 2), hue, rgb))
    candidates.sort(reverse=True)
    seed = candidates[0][2] if candidates else dominant
    hue = candidates[0][1] if candidates else 0.0
    alt = next(
        (rgb for _, h, rgb in candidates if min(abs(h - hue), 1 - abs(h - hue)) >= 0.12), seed
    )

    def adjust(rgb):
        h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in rgb))
        s = min(1, s * prefs.get("saturation", 100) / 100)
        return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s, v))

    dominant, seed, alt = map(adjust, (dominant, seed, alt))
    choice = prefs.get("accent", "auto")
    if choice == "alternate":
        seed, alt = alt, seed
    elif choice != "auto":
        seed = tuple(bytes.fromhex(choice[1:]))
    bg = _mix(dominant, (0, 0, 0) if dark else (255, 255, 255), 0.87 if dark else 0.91)
    surface = _mix(bg, (255, 255, 255) if dark else (0, 0, 0), 0.09 if dark else 0.06)
    boost = (prefs.get("contrast", 100) - 100) / 60
    fg = _readable(
        _mix(bg, (255, 255, 255) if dark else (0, 0, 0), 0.9 + 0.1 * boost), surface, dark
    )
    muted = _readable(_mix(bg, fg, 0.62 + 0.2 * boost), surface, dark)
    accent = _readable(seed, surface, dark)
    accent_alt = _readable(alt, surface, dark)
    return {
        "bg": _hex(bg), "surface": _hex(surface), "fg": _hex(fg), "muted": _hex(muted),
        "accent": _hex(accent), "accent_alt": _hex(accent_alt),
        "urgent": _hex(_readable((225, 67, 76), surface, dark)),
        "border_active": _hex(accent), "border_inactive": _hex(_mix(bg, fg, 0.25)),
        "opacity": opacity, "bar_opacity": _bar_opacity(bar_histogram, bg, fg, dark),
    }


SAMPLE_SIZE = 64 * 64 * 4
CACHE_LIMIT = 32


def _sample_path(image: Path) -> Path | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        return None
    try:
        folder = Path(runtime) / "ohmyhypr-samples-v1"
        folder.mkdir(mode=0o700, exist_ok=True)
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            return None
        st = image.stat()
        version = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        key = hashlib.blake2s(repr(version).encode()).hexdigest()
        return folder / (key + ".rgba")
    except OSError:
        return None


def _remember(path: Path, sample: bytes) -> None:
    # Temporary files and completed samples stay in the private runtime directory.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(sample)
            tmp.flush()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    files = sorted(path.parent.glob("*.rgba"), key=lambda p: p.stat().st_mtime_ns)
    for old in files[:-CACHE_LIMIT]:
        old.unlink(missing_ok=True)


def _sample(image: Path) -> bytes:
    if not image.is_file():
        raise PaletteError(f"wallpaper not found: {image}")
    path = _sample_path(image)
    if path is not None:
        try:
            with path.open("rb") as stream:
                sample = stream.read(SAMPLE_SIZE + 1)
            if len(sample) == SAMPLE_SIZE:
                return sample
        except OSError:
            pass
    command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(image), "-frames:v", "1",
               "-vf", "scale=64:64,format=rgba", "-f", "rawvideo", "pipe:1"]
    try:
        proc = subprocess.run(command, capture_output=True, timeout=20, check=False)
    except FileNotFoundError as e:
        raise PaletteError("ffmpeg is required for wallpaper color extraction") from e
    except subprocess.TimeoutExpired as e:
        raise PaletteError("wallpaper color extraction timed out") from e
    if proc.returncode or len(proc.stdout) != SAMPLE_SIZE:
        raise PaletteError("could not decode wallpaper as an image")
    if path and _sample_path(image) == path:
        try:
            _remember(path, proc.stdout)
        except OSError:
            pass  # An unavailable or full cache must not prevent the preview.
    return proc.stdout


def extract(
    image: Path, dark: bool = True, opacity: float = 0.78, *, preferences=None
) -> dict[str, Any]:
    sample = _sample(image)
    # Transparent pixels are not visible on the desktop and should not bias the palette.
    def rgb(raw: bytes) -> bytes:
        return b"".join(raw[i:i + 3] for i in range(0, len(raw), 4) if raw[i + 3] >= 128)
    # The bar covers ~4% of a screen edge (top or bottom); 3 of 64 rows each side.
    row = 64 * 4
    edges = sample[:3 * row] + sample[-3 * row:]
    return from_pixels(rgb(sample), dark, opacity, rgb(edges), preferences=preferences)


def follow(t: dict, image: Path) -> None:
    """One global palette follows the last wallpaper chosen, including per-output changes."""
    colors = extract(image, t["meta"]["dark"], t["palette"]["opacity"],
                     preferences=t.get("color_preferences"))
    t["palette"] = colors
    t["palette_wallpaper"] = str(image)
    t["palette_source"] = "wallpaper"
    t["meta"]["dark"] = _luminance(tuple(bytes.fromhex(colors["bg"][1:]))) < 0.4


def current() -> dict[str, Any] | None:
    try:
        return json.loads(paths.PALETTE_JSON.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def apply_file(path: Path) -> dict[str, Any]:
    """Apply a palette independently of the wallpaper and the theme's shape."""
    from . import theme

    try:
        raw = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise PaletteError(f"cannot read palette: {e}") from e
    if isinstance(raw, dict) and "colors" in raw:
        raw = raw["colors"]
    keys = (
        "bg",
        "surface",
        "fg",
        "muted",
        "accent",
        "accent_alt",
        "urgent",
        "border_active",
        "border_inactive",
    )
    if not isinstance(raw, dict) or any(
        not isinstance(raw.get(k), str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", raw[k])
        for k in keys
    ):
        raise PaletteError("palette must contain all color fields as #rrggbb values")
    with theme.state_lock():
        t = theme.current() or theme.resolve(theme.DEFAULT_ID)
        opacity = raw.get("opacity", t["palette"]["opacity"])
        if (
            isinstance(opacity, bool)
            or not isinstance(opacity, (int, float))
            or not 0 <= opacity <= 1
        ):
            raise PaletteError("palette opacity must be between 0 and 1")
        t["palette"] = {**{key: raw[key] for key in keys}, "opacity": opacity}
        if "bar_opacity" in raw:
            bar_opacity = raw["bar_opacity"]
            if (
                isinstance(bar_opacity, bool)
                or not isinstance(bar_opacity, (int, float))
                or not 0 <= bar_opacity <= 1
            ):
                raise PaletteError("palette bar_opacity must be between 0 and 1")
            t["palette"]["bar_opacity"] = bar_opacity
        t["palette_source"] = "file"
        return theme.publish(t)
