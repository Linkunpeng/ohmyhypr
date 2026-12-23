import QtQuick
import "../services"

// One waybar module with a label or an icon and shared pointer handling.
Item {
    id: root
    property string text
    property string compactText
    readonly property int compactWidth: compactText
        ? Math.ceil(shortMeasure.advanceWidth + padding * 2) : 0
    property Component icon
    property color color: BarStyle.text
    property int textFormat: Text.PlainText
    property int padding: BarStyle.padding
    property int chars: 0              // waybar min-length: fixed width, text centered
    property string tooltip
    property int tooltipFormat: Text.PlainText
    readonly property alias hovered: mouse.containsMouse
    signal clicked(int button)
    signal scrolled(int steps)         // +1 up, -1 down

    visible: icon !== null || text !== ""
    implicitWidth: !icon && !text ? 0 : (icon ? glyph.implicitWidth
        : Math.max(compactText ? fullMeasure.advanceWidth : label.implicitWidth,
                   chars > 0 ? metrics.advanceWidth : 0)) + padding * 2
    implicitHeight: BarStyle.moduleHeight

    TextMetrics {
        id: metrics
        font: BarStyle.labelFont
        text: "0".repeat(root.chars)
    }

    TextMetrics { id: fullMeasure; font: BarStyle.labelFont; text: root.compactText ? root.text : "" }
    TextMetrics { id: shortMeasure; font: BarStyle.labelFont; text: root.compactText }

    Text {
        id: label
        // Elided Text reports no implicit width at exactly zero pixels.
        width: root.textFormat === Text.PlainText ? Math.max(1, root.width - root.padding * 2) : implicitWidth
        horizontalAlignment: Text.AlignHCenter
        elide: root.textFormat === Text.PlainText ? Text.ElideRight : Text.ElideNone
        anchors.centerIn: parent
        visible: !root.icon
        text: root.compactText && root.width <= root.compactWidth ? root.compactText : root.text
        textFormat: root.textFormat
        color: root.color
        font: BarStyle.labelFont
    }

    Loader {
        id: glyph
        anchors.centerIn: parent
        sourceComponent: root.icon
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onClicked: event => root.clicked(event.button)
        onWheel: event => {
            if (event.angleDelta.y !== 0)
                root.scrolled(event.angleDelta.y > 0 ? 1 : -1);
        }
    }

    Loader {
        active: root.tooltip !== "" && mouse.containsMouse
        sourceComponent: BarTooltip {
            target: root
            text: root.tooltip
            textFormat: root.tooltipFormat
        }
    }
}
