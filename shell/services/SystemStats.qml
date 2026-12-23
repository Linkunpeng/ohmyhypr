pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import "../bar" as Bar
import "../bar/BarLayout.js" as Layout

Singleton {
    id: root
    property var metrics: ({})
    IpcHandler {
        target: "systemStats"
        function gpu(): string {
            const m = root.metrics;
            return JSON.stringify({name: m.gpu_name, gpu: m.gpu, vram: m.vram,
                                   usedMiB: m.vram_used_mib, totalMiB: m.vram_total_mib});
        }
    }
    Bar.BarRetry {
        id: controller
        worker: monitor
        wanted: Layout.needsMetrics(BarStyle.sections)
        onWantedChanged: if (!wanted) root.metrics = ({})
    }
    Process {
        id: monitor
        command: [Omh.omh, "metrics", "--watch"]
        stdout: SplitParser {
            onRead: line => {
                if (!controller.wanted) return;
                try { root.metrics = JSON.parse(line); }
                catch (e) { console.warn("system metrics:", e); }
            }
        }
        onExited: root.metrics = ({})
    }
}
