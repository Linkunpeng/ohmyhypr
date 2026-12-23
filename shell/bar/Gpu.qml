import QtQuick
import "../services"

Module {
    readonly property var stats: SystemStats.metrics
    function percent(value): string { return value == null ? "—" : value + "%"; }

    compactText: "GPU " + percent(stats.gpu)
    text: "GPU " + percent(stats.gpu) + "  VRAM " + percent(stats.vram)
    tooltip: {
        const lines = [stats.gpu_name || "GPU 暂无数据", "GPU 利用率  " + percent(stats.gpu)];
        let memory = "显存  " + percent(stats.vram);
        if (stats.vram_total_mib != null)
            memory += "  (" + stats.vram_used_mib + " / " + stats.vram_total_mib + " MiB)";
        lines.push(memory);
        if (stats.gpu_temperature != null) lines.push("温度  " + stats.gpu_temperature + " °C");
        if (stats.gpu_power_w != null) lines.push("功耗  " + stats.gpu_power_w + " W");
        if (stats.gpu_fan != null) lines.push("风扇  " + percent(stats.gpu_fan));
        return lines.join("\n");
    }
}
