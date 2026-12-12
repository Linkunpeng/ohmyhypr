import QtQuick
import QtTest
import "../../shell/components"

TestCase {
    name: "PanelButton"
    when: windowShown
    visible: true
    width: 180
    height: 60
    PanelButton {
        id: button
        text: "Test"
        foreground: "white"
        fill: "black"
        accent: "blue"
        transitionMs: 0
        horizontalPadding: 10
    }
    SignalSpy { id: spy; target: button; signalName: "clicked" }
    function test_activation() {
        button.forceActiveFocus()
        keyClick(Qt.Key_Return)
        keyClick(Qt.Key_Space)
        mouseClick(button)
        compare(spy.count, 3)
        button.enabled = false
        mouseClick(button)
        compare(spy.count, 3)
        button.enabled = true
    }
    function test_geometry() {
        compare(button.implicitWidth, button.implicitContentWidth + 20)
        button.pill = true
        compare(button.background.radius, button.height / 2)
    }
}
