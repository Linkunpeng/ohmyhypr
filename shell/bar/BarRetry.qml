import QtQuick

// One timer per shared collector. A successful run resets the backoff only
// after it has stayed alive, to avoid tight loops on repeated startup failures.
Item {
    id: root
    required property var worker
    property bool wanted: true
    property int firstDelay: 1000
    property int maxDelay: 30000
    property int startTimeout: 3000
    property int delay: firstDelay
    property double startedAt: 0
    property bool ready: false
    function launch(): void {
        if (!wanted || worker.running) return;
        startup.restart();
        worker.running = true;
    }
    function schedule(): void {
        startup.stop();
        if (!wanted || retry.running) return;
        if (startedAt && Date.now() - startedAt >= 30000) delay = firstDelay;
        startedAt = 0;
        retry.interval = delay;
        delay = Math.min(maxDelay, delay * 2);
        retry.restart();
    }
    function reconcile(): void {
        if (!ready) return;
        retry.stop();
        startup.stop();
        delay = firstDelay;
        startedAt = 0;
        if (wanted) launch();
        else worker.running = false;
    }
    Component.onCompleted: {
        ready = true;
        reconcile();
    }
    onWantedChanged: reconcile()
    Timer {
        id: retry
        onTriggered: root.launch()
    }
    // Failed starts (e.g. a missing optional binary) may have no exit signal.
    Timer {
        id: startup
        interval: root.startTimeout
        onTriggered: {
            root.worker.running = false;
            root.schedule();
        }
    }
    Connections {
        target: root.worker
        function onStarted() {
            startup.stop();
            root.startedAt = Date.now();
        }
        function onExited() { root.schedule(); }
    }
}
