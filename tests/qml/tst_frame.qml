import QtQuick
import QtQuick.Layouts
import QtTest
import "../../shell/components"

TestCase {
    name: "PanelFrame"
    when: windowShown
    width: 320
    height: 240
    visible: true
    PanelFrame {
        id: panel
        anchors.fill: parent
        title: "A very long panel title that should elide"
        design: ({
            bgSolid: "black", fg: "white", surface: "gray", muted: "silver",
            urgent: "red", accent: "blue", radius: 12, font: "Sans", fontSize: 13,
            controlDuration: 0, buttonHeight: 30, panelPadding: 18, sectionGap: 12, itemGap: 8
        })
        actions: Text { id: action; text: "Action" }
        PanelStatus {
            id: status
            design: panel.design
            Layout.fillWidth: true
            emptyText: "Empty"
        }
        Item { Layout.fillHeight: true }
    }
    SignalSpy { id: dismissSpy; target: panel; signalName: "dismissed" }
    function test_layout() {
        tryVerify(() => status.width > 0)
        compare(status.width, panel.width - 36)
        verify(status.y >= panel.headerHeight + 12)
        verify(action.mapToItem(panel, action.width, 0).x < panel.width - 30)
        panel.forceActiveFocus()
        keyClick(Qt.Key_Escape)
        compare(dismissSpy.count, 1)
    }
    function test_status() {
        compare(status.text, "Empty")
        status.loading = true
        compare(status.text, status.loadingText)
        status.errorText = "<b>failure</b>"
        compare(status.text, status.errorText)
        compare(status.textFormat, Text.PlainText)
        status.errorText = ""
        status.loading = false
        status.emptyText = ""
        verify(!status.visible)
        status.detail = "Updated"
        verify(status.visible)
    }
}
