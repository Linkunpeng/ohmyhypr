"""Compile the complete shell with Quickshell types on a private, offscreen Wayland socket."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISPLAY = """import QtQuick
import QtWayland.Compositor
import QtWayland.Compositor.XdgShell
WaylandCompositor {
    socketName: "wayland-omh"
    WaylandOutput { window: Window { visible: true; width: 1366; height: 768 } }
    XdgShell {}
}
"""


def verify(tmp: Path) -> None:
    shell = tmp / "shell"
    shutil.copytree(ROOT / "shell", shell)
    entry = shell / "shell.qml"
    # Compile the full tree, but never instantiate the user's shell or run autostart.
    entry.rename(shell / "Desktop.qml")
    entry.write_text("""//@ pragma UseQApplication
import QtQuick
import Quickshell
ShellRoot {
    Component { Desktop {} }
    Timer { interval: 50; running: true; onTriggered: { console.log("shell compiled"); Qt.quit(); } }
}
""")
    compositor = tmp / "compositor.qml"
    compositor.write_text(DISPLAY)
    env = dict(HOME=str(tmp), LANG="C.UTF-8", XDG_RUNTIME_DIR=str(tmp), XDG_CACHE_HOME=str(tmp),
               QT_QPA_PLATFORM="offscreen", OHMYHYPR_NESTED="1", QT_QUICK_BACKEND="software",
               NO_COLOR="1", PATH="/usr/lib/qt6/bin:" + os.environ["PATH"])
    with subprocess.Popen(["qml", str(compositor), "--quit-after", "10000"], env=env, cwd=tmp) as display:
        try:
            for _ in range(100):
                if (tmp / "wayland-omh").is_socket() or display.poll() is not None:
                    break
                time.sleep(0.025)
            if not (tmp / "wayland-omh").is_socket():
                raise SystemExit("Cannot start the Qt offscreen compositor")
            env.update(QT_QPA_PLATFORM="wayland", WAYLAND_DISPLAY="wayland-omh")
            result = subprocess.run(["dbus-run-session", "--", "qs", "-p", str(shell)],
                                    env=env, capture_output=True, text=True, cwd=tmp, timeout=10)
            print(result.stdout, result.stderr)
            if result.returncode or "shell compiled" not in result.stdout:
                raise SystemExit("Shell component compilation failed")
        finally:
            display.terminate()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
