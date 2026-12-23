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
    property var pending: null
    property var lookup: null
    property bool needsSync: false
    readonly property bool saving: write.running
    readonly property bool scanning: !!lookup
    readonly property bool loading: !!pending && (debounce.running || read.running)
    signal saved()
    signal listed(var data)

    Binding {
        target: Theme
        property: "previewData"
        when: root.active && !root.comparing && !!root.candidate
        value: root.candidate
    }

    function request(args, apply): void {
        debounce.stop();
        pending = args.length && active ? Appearance.selection(args, apply) : null;
        if (read.running) read.running = false;
        error = "";
        needsSync = false;
        if (pending) debounce.start();
        else candidate = null;
    }
    onActiveChanged: if (!active) list([])
    onComparingChanged: if (comparing && pending) pending.queued = false

    function list(args): void {
        request([]);
        lookup = args.length ? args : null;
        if (scan.running) scan.running = false;
        if (lookup) Qt.callLater(startScan);
    }
    function startScan(): void {
        if (!active || !lookup || scan.running) return;
        scan.token = lookup;
        scan.command = [Omh.omh, ...lookup];
        scan.running = true;
    }
    Process {
        id: scan
        property var token
        stdout: StdioCollector { id: catalog }
        stderr: StdioCollector { id: scanError }
        onExited: (code, status) => {
            if (!root.active || token !== root.lookup) {
                if (root.lookup) Qt.callLater(root.startScan);
                return;
            }
            root.lookup = null;
            let data;
            try {
                if (code !== 0 || status !== 0) throw new Error();
                data = JSON.parse(catalog.text);
            } catch (_) {
                root.error = scanError.text.trim() || "无法读取列表";
                return;
            }
            root.listed(data);
        }
    }

    function save(): void {
        if (Omh.appearanceSaving || saving || comparing || !active || scanning) return;
        if (needsSync) {
            commit(["theme", "sync"]);
            return;
        }
        if (!pending) return;
        if (!loading && !pending.ready) request(pending.preview, pending.apply);
        const args = Appearance.confirm(pending);
        if (args) commit(args);
    }
    function commit(args): void {
        if (Omh.appearanceSaving || saving || comparing || !active) return;
        error = "";
        write.token = pending;
        write.retry = needsSync;
        write.command = [Omh.omh, ...args];
        Omh.appearanceSaving = true;
        write.running = true;
    }
    function startPreview(): void {
        if (debounce.running || read.running || !active || !pending || pending.ready) return;
        read.token = pending;
        read.command = [Omh.omh, ...pending.preview];
        read.running = true;
    }
    Timer {
        id: debounce
        interval: 120
        onTriggered: root.startPreview()
    }
    Process {
        id: read
        property var token
        stdout: StdioCollector { id: result }
        stderr: StdioCollector { id: readError }
        onExited: (code, status) => {
            if (!root.active || !root.pending) return;
            let data = null;
            try { data = JSON.parse(result.text); } catch (_) {}
            const valid = code === 0 && status === 0 && !!data?.palette;
            const outcome = Appearance.finish(root.pending, token, valid);
            if (outcome.stale) {
                Qt.callLater(root.startPreview);
                return;
            }
            root.candidate = valid ? data : null;
            if (!valid) root.error = readError.text.trim() || "无法预览，请检查配置或壁纸";
            if (outcome.save) root.commit(outcome.save);
        }
    }
    Process {
        id: write
        property var token
        property bool retry
        stdout: StdioCollector { id: report }
        stderr: StdioCollector { id: writeError }
        onRunningChanged: if (!running) Omh.appearanceSaving = false
        onExited: (code, status) => {
            Omh.appearanceSaving = false;
            const outcome = Appearance.saveResult(code, status, report.text, writeError.text, write.retry);
            if (outcome.published) Theme.reloadSaved();
            if (!root.active || token !== root.pending) return;
            root.needsSync = outcome.needsSync;
            root.error = outcome.error;
            if (outcome.published) root.candidate = null;
            if (!outcome.error) root.saved();
        }
    }
}
