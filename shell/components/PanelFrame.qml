import QtQuick
import QtQuick.Layouts

Rectangle {
    id: frame
    required property var design
    required property string title
    property alias actions: tools.data
    default property alias content: layout.data
    readonly property int headerHeight: header.implicitHeight
    signal dismissed()

    focus: true
    color: design.bgSolid
    radius: Math.max(10, design.radius)
    border.width: 1
    border.color: design.accent
    Keys.onEscapePressed: dismissed()

    children: [
        ColumnLayout {
            id: layout
            anchors.fill: parent
            anchors.margins: frame.design.panelPadding
            spacing: frame.design.sectionGap
            RowLayout {
                id: header
                Layout.fillWidth: true
                spacing: frame.design.itemGap
                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: frame.title
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: frame.design.fg
                    font.family: frame.design.font
                    font.pixelSize: 20
                    font.bold: true
                }
                RowLayout {
                    id: tools
                    spacing: frame.design.itemGap
                    visible: children.length > 0
                }
                PanelButton {
                    text: "×"
                    Accessible.name: qsTr("关闭") + " " + frame.title
                    foreground: frame.design.fg
                    fill: frame.design.surface
                    accent: frame.design.accent
                    transitionMs: frame.design.controlDuration
                    font.pixelSize: 20
                    minimumHeight: frame.design.buttonHeight
                    implicitWidth: implicitHeight
                    pill: true
                    onClicked: frame.dismissed()
                }
            }
        }
    ]
}
