"""Styles preserve the active wallpaper and colors unless a full preset is requested.

themes/<id>/theme.toml (repo) or ~/.config/ohmyhypr/themes/<id>/theme.toml (user)
  → `omh theme apply <id>` resolves it over DEFAULTS and writes
     $XDG_STATE_HOME/ohmyhypr/theme.json   read live by Quickshell
     $XDG_STATE_HOME/ohmyhypr/theme.lua    read by hypr/lua/omh/settings.lua
  → reloads Hyprland (only inside an ohmyhypr session) and runs [hooks].
"""

from __future__ import annotations

import copy
import fcntl
import json
import os
import re
import shutil
import subprocess
import time
import tomllib
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import palette, paths

DEFAULTS: dict[str, Any] = {
    "meta": {"name": "", "description": "", "dark": True},
    "wallpaper": {"path": "", "fit": "cover"},
    "palette": {
        "bg": "#181926",
        "surface": "#24273a",
        "fg": "#cad3f5",
        "muted": "#6e738d",
        "accent": "#8aadf4",
        "accent_alt": "#c6a0f6",
        "urgent": "#ed8796",
        "border_active": "accent",
        "border_inactive": "#494d64",
        "opacity": 0.78,
    },
    "shape": {
        "radius": 12,
        "border": 2,
        "gaps_in": 5,
        "gaps_out": 10,
        "bar": "floating",  # floating | docked
        "bar_position": "top",  # top | bottom
        "bar_height": 34,
        "widget": "pill",  # pill | rounded | square
    },
    "font": {"ui": "Inter", "mono": "JetBrainsMono Nerd Font", "size": 13},
    "effects": {"blur": True, "shadow": True, "dim_inactive": False, "animation": "smooth",
                "active_opacity": 1.0, "inactive_opacity": 1.0},
    "spacing": {"panel": 18, "section": 12, "item": 8},
    "motion": {"percent": 100},
    "controls": {"height": 30, "padding": 10, "radius": 7, "duration_ms": 150},
    "hooks": {"apply": []},
}

# Applied when no theme has been chosen yet (keep in sync with hypr settings.lua).
DEFAULT_ID = "moonlantern"

HEX = re.compile(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


class ThemeError(RuntimeError):
    pass


def _merge(dst: dict[str, Any], src: dict[str, Any]) -> dict[str, Any]:
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            _merge(dst[k], v)
        else:
            dst[k] = v
    return dst


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def find(theme_id: str) -> Path:
    path = paths.search("themes", theme_id, "theme.toml")
    if path is None:
        raise ThemeError(f"theme not found: {theme_id} (available: {', '.join(available())})")
    return path


def available() -> list[str]:
    return paths.available("themes", "theme.toml")


def resolve(theme_id: str) -> dict[str, Any]:
    path = find(theme_id)
    with path.open("rb") as f:
        raw = tomllib.load(f)
    t = _merge(copy.deepcopy(DEFAULTS), raw)
    t["id"] = theme_id
    t["meta"]["name"] = t["meta"]["name"] or theme_id

    limits = {
        "controls": {"height": (24, 40), "padding": (4, 16), "radius": (0, 20),
                     "duration_ms": (0, 600)},
        "spacing": {"panel": (8, 28), "section": (4, 20), "item": (2, 12)},
        "motion": {"percent": (0, 200)},
    }
    for section, fields in limits.items():
        if not isinstance(t[section], dict):
            raise ThemeError(f"{path}: {section} must be a table")
        for key, (low, high) in fields.items():
            value = t[section][key]
            if type(value) is not int or not low <= value <= high:
                raise ThemeError(f"{path}: {section}.{key} must be an integer in {low}..{high}")

    hooks = t["hooks"].get("apply") if isinstance(t["hooks"], dict) else None
    if not isinstance(hooks, list) or not all(isinstance(h, str) and "\0" not in h for h in hooks):
        raise ThemeError(f"{path}: hooks.apply must be an array of commands")

    pal = t["palette"]
    for key, value in list(pal.items()):
        if isinstance(value, str) and value in pal and key != value:
            pal[key] = pal[value]  # allow references like border_active = "accent"
    for key, value in pal.items():
        if key in ("opacity", "bar_opacity"):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not 0 <= value <= 1
            ):
                raise ThemeError(f"{path}: palette.{key} must be between 0 and 1")
        elif key != "opacity" and not HEX.match(str(value)):
            raise ThemeError(f"{path}: palette.{key} must be #rrggbb[aa], got {value!r}")
    pal["bg_rgba"] = _rgba(pal["bg"], pal["opacity"])

    wp = t["wallpaper"]
    if wp["path"]:
        resolved = paths.expand(wp["path"], path.parent)
        wp["path"] = str(resolved) if resolved.is_file() else ""
        if not resolved.is_file():
            wp["missing"] = str(resolved)

    fx = t["effects"]
    alpha = fx.get("panel_opacity", pal["opacity"])
    if type(alpha) not in (float, int) or not 0 <= alpha <= 1:
        raise ThemeError(f"{path}: effects.panel_opacity must be between 0 and 1")
    fx["panel_opacity"] = alpha
    if type(fx.get("blur_size", 6)) is not int or not 1 <= fx.get("blur_size", 6) <= 40:
        raise ThemeError(f"{path}: effects.blur_size must be 1..40")
    if t["shape"]["bar"] not in ("floating", "docked"):
        raise ThemeError(f"{path}: shape.bar must be floating|docked")
    t["shape"]["widget_radius"] = {
        "pill": 999,
        "rounded": max(4, t["shape"]["radius"] // 2),
        "square": 0,
    }.get(t["shape"]["widget"], 999)
    t["source"] = str(path)
    t["rev"] = time.time_ns()
    return t


# ---- outputs ------------------------------------------------------------------


def _hypr_color(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({h}{'ff' if len(h) == 6 else ''})"


def _lua(value: Any, indent: int = 0) -> str:
    pad = "\t" * (indent + 1)
    if isinstance(value, dict):
        items = ",\n".join(f"{pad}{k} = {_lua(v, indent + 1)}" for k, v in value.items())
        return "{\n" + items + "\n" + "\t" * indent + "}"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    return json.dumps(str(value), ensure_ascii=False)


def to_lua(t: dict[str, Any]) -> str:
    pal, shape, fx = t["palette"], t["shape"], t["effects"]
    data = {
        "id": t["id"],
        "palette": {
            "accent": _hypr_color(pal["accent"]),
            "accent_alt": _hypr_color(pal["accent_alt"]),
            "border_active": _hypr_color(pal["border_active"]),
            "border_inactive": _hypr_color(pal["border_inactive"]),
            "shadow": _hypr_color(pal["bg"]),
        },
        "shape": {k: shape[k] for k in ("radius", "border", "gaps_in", "gaps_out")},
        "effects": fx,
    }
    return f"-- generated by `omh theme apply {t['id']}`; do not edit\nreturn {_lua(data)}\n"


def _recover() -> None:
    """Finish interrupted rollback. theme.json is always the last rename."""
    pending = paths.STATE / ".appearance-pending"
    if not pending.exists():
        return
    marker = pending / "ready"
    if marker.exists():
        meta = json.loads(marker.read_text())
        if (current() or {}).get("rev") != meta["rev"]:
            for dest in (paths.THEME_LUA, paths.PALETTE_JSON):
                backup = pending / (dest.name + ".old")
                if (pending / dest.name).exists():
                    continue  # rename was never attempted or did not succeed
                if backup.exists():
                    os.replace(backup, dest)
                elif dest.name not in meta["existed"]:
                    dest.unlink(missing_ok=True)
        marker.unlink()
    shutil.rmtree(pending)


def _commit(files: dict[Path, str], rev: int) -> None:
    """Stage every file before publishing. All paths share the state filesystem."""
    pending = paths.STATE / ".appearance-pending"
    pending.mkdir(mode=0o700)
    try:
        existed = []
        for dest, text in files.items():
            staged = pending / dest.name
            with staged.open("x", encoding="utf-8") as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(text)
            if dest.exists() and dest != paths.THEME_JSON:
                os.link(dest, pending / (dest.name + ".old"))
                existed.append(dest.name)
        (pending / "meta").write_text(json.dumps({"rev": rev, "existed": existed}))
        os.replace(pending / "meta", pending / "ready")
        for dest in files:
            os.replace(pending / dest.name, dest)
    finally:
        _recover()


@contextmanager
def state_lock():
    paths.STATE.mkdir(parents=True, exist_ok=True)
    with (paths.STATE / "appearance.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        _recover()
        yield


def in_ohmyhypr_session() -> bool:
    try:
        out = subprocess.run(
            ["hyprctl", "repl", "return OHMYHYPR_ROOT"], capture_output=True, text=True, timeout=3
        )
        out.check_returncode()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        # An offline CLI has no compositor to synchronize. In an ohmyhypr
        # session, a failed probe must leave the user a way to retry.
        if os.environ.get("OHMYHYPR_ROOT"):
            raise
        return False
    return out.stdout.strip() not in ("", "nil")


def publish(t: dict[str, Any]) -> dict[str, Any]:
    """Publish a complete resolved appearance; caller holds state_lock()."""
    t["rev"] = time.time_ns()
    t["palette"]["bg_rgba"] = _rgba(t["palette"]["bg"], t["palette"]["opacity"])
    color_state = {
        "source": t.get("palette_source", "theme"),
        "wallpaper": t.get("palette_wallpaper", t["wallpaper"]["path"]),
        "dark": t["meta"]["dark"],
        "colors": t["palette"],
        "rev": t["rev"],
    }
    _commit({
        paths.THEME_LUA: to_lua(t),
        paths.PALETTE_JSON: json.dumps(color_state, ensure_ascii=False, indent=2),
        paths.THEME_JSON: json.dumps(t, ensure_ascii=False, indent=2),
    }, t["rev"])
    return _sync(t)


def sync() -> dict[str, Any]:
    """Retry external consumers without rewriting the saved appearance."""
    with state_lock():
        t = current()
        if not t:
            raise ThemeError("没有可同步的已保存外观")
        return _sync(t)


def _sync(t: dict[str, Any]) -> dict[str, Any]:
    report: dict[str, Any] = {"saved": True, "theme": t["id"], "hyprland": "skipped", "hooks": []}
    try:
        if in_ohmyhypr_session():
            out = subprocess.run(["hyprctl", "reload", "config-only"], capture_output=True,
                                 text=True, timeout=8)
            report["hyprland"] = out.stdout.strip() or out.stderr.strip()
            if out.returncode:
                report["hyprland_error"] = out.returncode
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        report["hyprland"] = "failed"
        report["hyprland_error"] = type(exc).__name__

    env = {**os.environ, "OHMYHYPR_THEME_JSON": str(paths.THEME_JSON), "OHMYHYPR_THEME": t["id"],
           "OHMYHYPR_PALETTE_JSON": str(paths.PALETTE_JSON)}
    for index, hook in enumerate(t.get("hooks", {}).get("apply", []), 1):
        try:
            res = subprocess.run(hook, shell=True, env=env, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, timeout=30)
            result = {"index": index, "rc": res.returncode}
        except (OSError, subprocess.TimeoutExpired) as exc:
            result = {"index": index, "rc": -1, "error": type(exc).__name__}
        report["hooks"].append(result)
    return report


def _prepare(theme_id: str | None, *, full=False, **options) -> tuple[dict, str | None]:
    old = current()
    warning = None
    if full and not theme_id:
        raise ThemeError("choose a theme for --full")
    if theme_id is None and old:
        t = old
    else:
        t = resolve(theme_id or DEFAULT_ID)
        if old and not full:
            # Preserve custom extensions and the exact palette, even if its image is offline.
            t["meta"]["dark"] = old["meta"]["dark"]
            for key in ("id", "meta", "shape", "font", "effects", "controls", "spacing",
                        "motion", "hooks", "source"):
                old[key] = t[key]
            t = old
        else:
            t["palette_source"] = "theme"
            if t["wallpaper"]["path"]:
                try:
                    palette.follow(t, Path(t["wallpaper"]["path"]))
                except palette.PaletteError as e:
                    warning = str(e) + "; using theme colors"
            elif t["wallpaper"].get("missing"):
                warning = "wallpaper not found; using theme colors"

    if "animation" in options:
        t["effects"]["animation"] = options.pop("animation")
    if "workspace" in options:
        t["effects"]["workspace"] = options.pop("workspace")
    if "duration" in options:
        duration = options.pop("duration")
        if not 0 <= duration <= 200:
            raise ThemeError("duration must be 0..200")
        t.setdefault("motion", {})["percent"] = duration
    if options:
        prefs = t.setdefault("color_preferences", {})
        prefs.update(options)
        accent = prefs.get("accent", "auto")
        if accent not in ("auto", "alternate") and not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ThemeError("accent must be auto, alternate or #RRGGBB")
        if not 0 <= prefs.get("saturation", 100) <= 200:
            raise ThemeError("saturation must be 0..200")
        if not 100 <= prefs.get("contrast", 100) <= 160:
            raise ThemeError("contrast must be 100..160")
        image = t.get("palette_wallpaper") or t["wallpaper"]["path"]
        if not image:
            raise ThemeError("请先选择壁纸再调整取色")
        try:
            palette.follow(t, Path(image))
        except palette.PaletteError as e:
            raise ThemeError(str(e)) from e
    return t, warning


def shell_view(t: dict) -> dict:
    fields = ("id", "meta", "wallpaper", "wallpapers", "palette", "shape", "font", "effects",
              "controls", "spacing", "motion", "palette_source", "color_preferences")
    result = {key: t[key] for key in fields if key in t}
    pal = t["palette"]
    result["palette"] = {**pal, "bg_rgba": _rgba(pal["bg"], pal["opacity"])}
    return result


def preview(theme_id: str | None, **options) -> dict[str, Any]:
    t, warning = _prepare(theme_id, **options)
    result = shell_view(t)
    if warning:
        result["warning"] = warning
    return result


def apply(theme_id: str | None, **options) -> dict[str, Any]:
    with state_lock():
        t, warning = _prepare(theme_id, **options)
        report = publish(t)
    if warning:
        report["warning"] = warning
    return report


def reset_wallpaper() -> dict:
    with state_lock():
        t = current() or resolve(DEFAULT_ID)
        preset = resolve(t["id"])
        t["wallpaper"] = preset["wallpaper"]
        t.pop("wallpapers", None)
        t.pop("palette_wallpaper", None)
        if t["wallpaper"]["path"]:
            palette.follow(t, Path(t["wallpaper"]["path"]))
        else:
            t["palette"] = preset["palette"]
            t["meta"]["dark"] = preset["meta"]["dark"]
            t["palette_source"] = "theme"
        return publish(t)


def current() -> dict[str, Any] | None:
    try:
        return json.loads(paths.THEME_JSON.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def summary() -> list[dict[str, Any]]:
    active = current() or {}
    cur = active.get("id")
    out = []
    for theme_id in available():
        try:
            t = resolve(theme_id)
        except (ThemeError, tomllib.TOMLDecodeError) as e:
            out.append({"id": theme_id, "error": str(e)})
            continue
        out.append(
            {
                "id": theme_id,
                "name": t["meta"]["name"],
                "description": t["meta"]["description"],
                "current": theme_id == cur,
                "wallpaper": active.get(
                    "palette_wallpaper", active.get("wallpaper", t["wallpaper"])["path"]
                ),
                "shape": t["shape"],
                "effects": {key: t["effects"][key] for key in ("panel_opacity", "blur", "shadow")},
                "palette": {
                    k: active.get("palette", t["palette"])[k]
                    for k in ("bg", "surface", "fg", "accent", "accent_alt")
                },
                "radius": t["shape"]["radius"],
            }
        )
    return out
