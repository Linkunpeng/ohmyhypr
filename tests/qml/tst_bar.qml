import QtQuick
import QtTest
import "../../shell/bar"
import "../../shell/bar/BarLayout.js" as Layout

TestCase {
    id: root
    name: "Bar"
    visible: true
    when: windowShown
    width: 320
    height: 80

    function test_positions() {
        const sections = Layout.sections({left: ["clock", "launcher", "clock"], right: []})
        compare(sections.left, ["clock", "launcher"])
        compare(sections.center, ["notifications", "quota"])
        compare(sections.right, [])
        const empty = Layout.fit(300, sections, {}, 3)
        compare(empty.left.width + empty.center.width + empty.right.width, 0)
    }

    function test_collectors() {
        const pending = Layout.sections(null)
        compare(pending, {left: [], center: [], right: []})
        verify(!Layout.needsMetrics(pending))
        verify(Layout.needsMetrics(Layout.sections({})))
        verify(!Layout.needsMetrics(Layout.sections({right: ["tray", "audio"]})))
        for (const name of ["network", "hardware", "gpu"])
            verify(Layout.needsMetrics(Layout.sections({left: [name], right: []})))
    }

    function test_noOverlap() {
        const sizes = {
            workspaces: {full: 580, compact: 190}, cava: {full: 85}, media: {full: 310},
            title: {full: 355}, notifications: {full: 423, compact: 45},
            clock: {full: 258, compact: 58}, quota: {full: 32},
            tray: {full: 320, compact: 100}, network: {full: 207, compact: 27},
            hardware: {full: 278}, audio: {full: 124}, gpu: {full: 154, compact: 72}
        }
        const sections = Layout.sections({})
        for (const width of [320, 800, 1280, 1366, 1920, 2560, 3840]) {
            for (const drawer of [68, 128, 194, 278]) {
                sizes.hardware.full = drawer
                const layout = Layout.fit(width, sections, sizes, 4)
                verify(layout.left.width <= layout.center.x)
                verify(layout.center.x + layout.center.width <= layout.right.x)
                verify(layout.right.x + layout.right.width <= width)
                verify(layout.center.items.clock)
                if (width >= 1280) {
                    verify(layout.left.items.workspaces)
                    verify(layout.right.items.hardware)
                    verify(layout.right.items.audio)
                    verify(layout.center.items.notifications)
                }
                if (width >= 3840) {
                    compare(layout.center.x, Math.round((width - layout.center.width) / 2))
                    compare(layout.left.items.title.width, sizes.title.full)
                }
            }
        }
    }

    property string titleText: "文件管理器 | 这是一个很长的窗口标题 / Project — Browser"
    property int available: 200
    Component {
        id: titleComponent
        Item {
            implicitWidth: text.implicitWidth
            Text {
                id: text
                width: Math.max(1, parent.width)
                text: root.titleText
                elide: Text.ElideRight
            }
        }
    }
    Component { id: mediaComponent; Item { implicitWidth: 88 } }
    BarSegment {
        id: segment
        modules: ({title: titleComponent, media: mediaComponent})
        names: ["media", "title"]
        design: ({boxHeight: 32, moduleHeight: 28, radius: 5, spacing: 3, background: "black",
                  border: "blue", inactive: "gray"})
        placement: Layout.fit(root.available, {left: names, center: [], right: []}, sizes, 3).left
    }
    function test_naturalWidths() {
        tryVerify(() => segment.sizes.title?.full > 150)
        compare(segment.width, 200)
        const full = segment.sizes.title.full
        root.available = 1000
        compare(segment.placement.items.title.width, Math.ceil(full))
        root.titleText = ""
        compare(segment.width, 96)
        root.titleText = "新标题"
        verify(segment.width > 96)
    }

    QtObject {
        id: process
        property bool running: false
        property int starts: 0
        signal started()
        signal exited()
        onRunningChanged: {
            if (running) {
                ++starts
                started()
            } else exited()
        }
    }
    BarRetry {
        id: backoff
        worker: process
        firstDelay: 30
        maxDelay: 120
    }
    function test_retry() {
        compare(process.starts, 1)
        process.running = false
        compare(backoff.delay, 60)
        tryCompare(process, "starts", 2)
        process.running = false
        compare(backoff.delay, 120)
        tryCompare(process, "starts", 3)
        process.running = false
        compare(backoff.delay, 120)
        backoff.wanted = false
        wait(160)
        compare(process.starts, 3)
        verify(!process.running)
        backoff.wanted = true
        compare(backoff.delay, 30)
        verify(process.running)
        backoff.wanted = false
        verify(!process.running)
    }

    QtObject {
        id: missing
        property bool running: false
        property int starts: 0
        signal started()
        signal exited()
        onRunningChanged: if (running) ++starts
    }
    BarRetry {
        id: startup
        worker: missing
        wanted: false
        startTimeout: 20
        firstDelay: 30
        maxDelay: 60
    }
    function test_missingProcess() {
        compare(missing.starts, 0)
        startup.wanted = true
        tryVerify(() => missing.starts >= 2)
        compare(startup.delay, 60)
        startup.wanted = false
        const stopped = missing.starts
        wait(100)
        compare(missing.starts, stopped)
        verify(!missing.running)
    }
}
