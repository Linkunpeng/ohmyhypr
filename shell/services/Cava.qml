pragma Singleton

// Ten-bar audio spectrum from cava's raw ASCII output (custom/cava_mviz in waybar).

import QtQuick
import Quickshell
import Quickshell.Io
import "../bar" as Bar

Singleton {
    id: root
    readonly property string levels: "▁▂▃▄▅▆▇█"
    property string bars: ""

    Bar.BarRetry {
        id: controller
        worker: spectrum
        wanted: !Omh.barHidden && Object.values(BarStyle.sections).some(side => side.includes("cava"))
    }
    Process {
        id: spectrum
        command: ["cava", "-p", Quickshell.shellDir + "/bar/cava.conf"]
        stdout: SplitParser {
            onRead: line => {
                if (!controller.wanted) return;
                const next = line.split(";").filter(v => v !== "").map(v => root.levels[Math.min(7, Number(v))] ?? "").join("");
                if (next !== root.bars) root.bars = next;
            }
        }
        onExited: root.bars = ""
    }
}
