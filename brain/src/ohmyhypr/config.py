"""User config: ~/.config/ohmyhypr/config.toml merged over built-in defaults."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

CONFIG_PATH = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ohmyhypr" / "config.toml"
)

DEFAULTS: dict[str, Any] = {
    "ai": {"default_provider": "openai", "include_context": False},
    "providers": {},
    "wallpaper": {"directory": "~/Pictures/wallpapers"},
}


def _merge(dst: dict[str, Any], src: dict[str, Any]) -> dict[str, Any]:
    for key, value in src.items():
        if isinstance(value, dict) and isinstance(dst.get(key), dict):
            _merge(dst[key], value)
        else:
            dst[key] = value
    return dst


def load() -> dict[str, Any]:
    import copy

    cfg = copy.deepcopy(DEFAULTS)
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("rb") as f:
            _merge(cfg, tomllib.load(f))
    return cfg


BAR_MODULES = {
    "workspaces", "cava", "media", "title", "notifications", "clock", "quota",
    "tray", "network", "hardware", "audio", "gpu", "launcher", "power",
}


def bar_layout(cfg: dict[str, Any]) -> dict[str, list[str]]:
    """Send the shell only its module list, never the entire configuration."""
    layout = cfg.get("bar", {})
    if not isinstance(layout, dict):
        raise ValueError("bar must be a table")
    seen = set()
    for section, modules in layout.items():
        if section not in ("left", "center", "right") or not isinstance(modules, list):
            raise ValueError("bar.left, bar.center and bar.right must be arrays")
        for module in modules:
            if not isinstance(module, str) or module not in BAR_MODULES or module in seen:
                raise ValueError(f"unknown or repeated module in bar.{section}")
            seen.add(module)
    return layout
