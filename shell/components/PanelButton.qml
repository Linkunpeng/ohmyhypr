import QtQuick
import QtQuick.Templates as T

T.AbstractButton {
    id: control
    required property color foreground
    required property color fill
    required property color accent
    required property int transitionMs
    property bool pill: false
    property int cornerRadius: 7
    property int minimumHeight: 30
    readonly property bool highlighted: enabled && (hovered || down)
    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: Math.max(minimumHeight, implicitContentHeight + 6)
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    opacity: enabled ? 1 : 0.45
    Accessible.name: text
    Keys.onReturnPressed: event => { if (!event.isAutoRepeat) control.click(); }
    Keys.onEnterPressed: event => { if (!event.isAutoRepeat) control.click(); }

    contentItem: Text {
        text: control.text
        textFormat: Text.PlainText
        font: control.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        color: control.pill && control.highlighted ? control.fill : control.foreground
    }
    background: Rectangle {
        radius: control.pill ? height / 2 : control.cornerRadius
        color: !control.highlighted ? control.fill : control.pill ? control.accent : Qt.rgba(control.accent.r, control.accent.g, control.accent.b, 0.3)
        border.width: control.visualFocus ? 3 : control.pill ? 2 : 1
        border.color: control.visualFocus ? control.foreground : control.pill ? control.accent : Qt.rgba(control.accent.r, control.accent.g, control.accent.b, 0.5)
        Behavior on color { ColorAnimation { duration: control.transitionMs } }
    }
    HoverHandler { cursorShape: control.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor }
}
