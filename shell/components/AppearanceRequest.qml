import QtQuick
import Quickshell.Io
import "../services"

// Only the last request from the current picker session may replace the preview.
Item {
    id: root
    required property bool active
    property bool comparing: false
    property var candidate: null
    property string error: ""
    property var pending: []
    property int revision: 0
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
        if (args.length && active) debounce.start();
        else candidate = null;
    }
    onActiveChanged: request([])

    function save(args): void {
        if (saving || comparing || !active) return;
        error = "";
        write.command = [Omh.omh, ...args];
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
        stderr: StdioCollector { id: writeError }
        onExited: (code, status) => {
            if (code === 0 && status === 0) {
                Theme.reloadSaved();
                root.saved();
            }
            else root.error = writeError.text.trim() || "外观保存失败";
        }
    }
}
