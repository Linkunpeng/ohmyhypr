import QtQuick
import QtTest
import "../../shell/services/Navigation.js" as Nav

TestCase {
    name: "Navigation"
    function test_direction() {
        compare(Nav.direction({key: Qt.Key_H, modifiers: Qt.NoModifier}), "left")
        compare(Nav.direction({key: Qt.Key_L, modifiers: Qt.NoModifier}), "right")
        compare(Nav.direction({key: Qt.Key_J, modifiers: Qt.ControlModifier}), "")
        compare(Nav.vertical({key: Qt.Key_Up, modifiers: Qt.NoModifier}), -1)
    }
    Flickable { id: view; height: 100; contentHeight: 130 }
    function test_bounds() {
        const event = {key: Qt.Key_J, modifiers: Qt.NoModifier, accepted: false}
        Nav.scroll(view, event)
        verify(event.accepted)
        compare(view.contentY, 30)
        event.key = Qt.Key_K
        Nav.scroll(view, event)
        compare(view.contentY, 0)
    }
}
