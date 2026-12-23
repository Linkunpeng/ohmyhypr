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
    "flock": False,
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

    for name in ("qmllint", "qmltestrunner"):
        tool = shutil.which(name) or shutil.which("/usr/lib/qt6/bin/" + name)
        print(f" {OK if tool else WARN} {name:<12} {tool or 'missing (make verify-qml)'}")

    gtk_check = subprocess.run([
        "/usr/bin/python3", "-c",
        "import gi, cairo; gi.require_version('Gtk','3.0'); "
        "gi.require_version('GtkLayerShell','0.1'); from gi.repository import GtkLayerShell",
    ], capture_output=True, check=False) if shutil.which("/usr/bin/python3") else None
    ready = gtk_check is not None and gtk_check.returncode == 0
    print(f" {OK if ready else WARN} screenshot   GTK 3 / gtk-layer-shell / PyGObject / Pycairo")

    if shutil.which("Hyprland"):
        ver = subprocess.run(["Hyprland", "--version"], capture_output=True, text=True).stdout
        print(f"   {ver.splitlines()[0] if ver else '?'}")

    from . import config, metrics, nvidia, providers

    try:
        config.bar_layout(cfg)
        print(f" {OK} bar          layout valid")
    except ValueError as exc:
        print(f" {WARN} bar          {exc}")

    monitor = nvidia.Monitor()
    try:
        gpu = metrics.gpu_stats(monitor)
        print(f" {OK if gpu['gpu_name'] else WARN} GPU          {gpu['gpu_name'] or 'unavailable'}")
    finally:
        monitor.close()

    try:
        name, provider = providers.resolve(cfg)
        print(f" {OK} {'AI provider':<12} {name} ({provider['type']}, {provider['model']})")
    except (providers.ProviderError, ValueError) as e:
        print(f" {WARN} {'AI provider':<12} {e}")

    print()
    print("all required dependencies present" if not failed else f"{failed} required missing")
    return 1 if failed else 0
