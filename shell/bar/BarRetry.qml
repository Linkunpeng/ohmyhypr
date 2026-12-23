import QtQuick

// One timer per shared collector. A successful run resets the backoff only
// after it has stayed alive, to avoid tight loops on repeated startup failures.
Item {
    id: root
    required property var worker
    property bool wanted: true
    property int firstDelay: 1000
    property int maxDelay: 30000
    property int delay: firstDelay
    property double startedAt: 0
    property bool ready: false
    function reconcile(): void {
        if (!ready) return;
        retry.stop();
        delay = firstDelay;
        worker.running = wanted;
    }
    Component.onCompleted: {
        ready = true;
        reconcile();
    }
    onWantedChanged: reconcile()
    Timer {
        id: retry
        onTriggered: if (root.wanted && !root.worker.running) root.worker.running = true
    }
    Connections {
        target: root.worker
        function onStarted() { root.startedAt = Date.now(); }
        function onExited() {
            if (!root.wanted) return;
            if (Date.now() - root.startedAt >= 30000) root.delay = root.firstDelay;
            retry.interval = root.delay;
            root.delay = Math.min(root.maxDelay, root.delay * 2);
            retry.restart();
        }
    }
}
