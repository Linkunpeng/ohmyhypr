"""`omh doctor`: check every dependency of the desktop and report."""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

OK, WARN, FAIL = "✔", "!", "✘"

BINARIES = {
    "Hyprland": True,
    "hyprctl": True,
    "qs": True,
    "wl-paste": True,
    "grim": False,
    "slurp": False,
    "satty": False,
    "wl-copy": False,
    "xdg-user-dir": False,
    "cliphist": False,
    "wtype": False,
    "notify-send": False,
    "ffmpeg": False,
    "hyprlock": False,
    "cx": False,
    "agyp": False,
    "dsh": False,
    "systemctl": False,
    "busctl": False,
    "iwctl": False,
    "bluetoothctl": False,
}


def run(cfg: dict[str, Any]) -> int:
    failed = 0
    for name, required in BINARIES.items():
        path = shutil.which(name)
        mark = OK if path else (FAIL if required else WARN)
        failed += mark == FAIL
        print(f" {mark} {name:<12} {path or ('missing (required)' if required else 'missing')}")

    if shutil.which("Hyprland"):
        ver = subprocess.run(["Hyprland", "--version"], capture_output=True, text=True).stdout
        print(f"   {ver.splitlines()[0] if ver else '?'}")

    from . import providers

    try:
        name, provider = providers.resolve(cfg)
        print(f" {OK} {'AI provider':<12} {name} ({provider['type']}, {provider['model']})")
    except (providers.ProviderError, ValueError) as e:
        print(f" {WARN} {'AI provider':<12} {e}")

    print()
    print("all required dependencies present" if not failed else f"{failed} required missing")
    return 1 if failed else 0
