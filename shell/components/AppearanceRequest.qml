import QtQuick
import Quickshell.Io
import "../services"
import "Appearance.js" as Appearance

// Only the last request from the current picker session may replace the preview.
Item {
    id: root
    required property bool active
    property bool comparing: false
    property var candidate: null
    property string error: ""
    property var pending: []
    property int revision: 0
    property bool needsSync: false
    readonly property bool saving: write.running
    readonly property bool loading: debounce.running || read.running
    signal saved()

    Binding {
        target: Theme
        property: "previewData"
        when: root.active && !root.comparing && !!root.candidate
        value: root.candidate
    }

    function request(args): void {
        revision++;
        debounce.stop();
        pending = args;
        error = "";
        needsSync = false;
        if (args.length && active) debounce.start();
        else candidate = null;
    }
    onActiveChanged: request([])

    function save(args): void {
        if (Omh.appearanceSaving || saving || comparing || !active) return;
        error = "";
        write.token = revision;
        write.retry = needsSync;
        write.command = needsSync ? [Omh.omh, "theme", "sync"] : [Omh.omh, ...args];
        Omh.appearanceSaving = true;
        write.running = true;
    }
    Timer {
        id: debounce
        interval: 170
        onTriggered: {
            if (read.running || !root.active || !root.pending.length) return;
            read.token = root.revision;
            read.command = [Omh.omh, ...root.pending];
            read.running = true;
        }
    }
    Process {
        id: read
        property int token
        stdout: StdioCollector { id: result }
        stderr: StdioCollector { id: readError }
        onExited: (code, status) => {
            if (!root.active || !root.pending.length) return;
            if (read.token !== root.revision) {
                debounce.restart();
                return;
            }
            try {
                const data = JSON.parse(result.text);
                if (code !== 0 || status !== 0 || !data.palette) throw new Error();
                root.candidate = data;
            } catch (_) {
                root.candidate = null;
                root.error = readError.text.trim() || "无法预览，请检查配置或壁纸";
            }
        }
    }
    Process {
        id: write
        property int token
        property bool retry
        stdout: StdioCollector { id: report }
        stderr: StdioCollector { id: writeError }
        onRunningChanged: if (!running) Omh.appearanceSaving = false
        onExited: (code, status) => {
            Omh.appearanceSaving = false;
            const outcome = Appearance.saveResult(code, status, report.text, writeError.text, write.retry);
            if (outcome.published) Theme.reloadSaved();
            if (!root.active || token !== root.revision) return;
            root.needsSync = outcome.needsSync;
            root.error = outcome.error;
            if (outcome.published) root.candidate = null;
            if (!outcome.error) root.saved();
        }
    }
}
