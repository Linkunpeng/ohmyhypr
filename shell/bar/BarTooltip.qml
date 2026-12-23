import QtQuick
import Quickshell
import "../services"

// Shared by module labels and tray icons.
PopupWindow {
    id: root
    required property Item target
    property string text
    property int textFormat: Text.PlainText

    anchor.item: target
    anchor.edges: Theme.barBottom ? Edges.Top : Edges.Bottom
    anchor.gravity: Theme.barBottom ? Edges.Top : Edges.Bottom
    anchor.margins.top: Theme.barBottom ? 0 : BarStyle.popupGap
    anchor.margins.bottom: Theme.barBottom ? BarStyle.popupGap : 0
    implicitWidth: card.width
    implicitHeight: card.height
    color: "transparent"
    visible: false

    Timer {
        running: true
        interval: 500
        onTriggered: root.visible = true
    }

    Rectangle {
        id: card
        width: (root.textFormat === Text.PlainText ? Math.min(label.implicitWidth, 460) : label.implicitWidth)
            + 2 * Theme.buttonPadding
        height: label.implicitHeight + 2 * Theme.itemGap
        radius: Theme.radius
        opacity: root.visible ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: BarStyle.transition } }
        color: BarStyle.tooltip
        border.width: 1
        border.color: BarStyle.border
        Text {
            id: label
            anchors.centerIn: parent
            width: Math.max(1, card.width - 2 * Theme.buttonPadding)
            wrapMode: root.textFormat === Text.PlainText ? Text.Wrap : Text.NoWrap
            maximumLineCount: root.textFormat === Text.PlainText ? 12 : 64
            elide: Text.ElideRight
            text: root.text
            textFormat: root.textFormat
            color: BarStyle.text
            font.family: BarStyle.font
            font.pixelSize: BarStyle.fontSize
            font.bold: true
        }
    }
}
