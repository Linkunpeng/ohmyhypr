import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import Quickshell
import Quickshell.Io
import "../services"

Module {
    id: root
    property var providers: []
    tooltip: panel.visible ? "" : qsTr("AI 额度")
    Accessible.name: qsTr("AI 额度")
    Accessible.role: Accessible.Button
    Accessible.onPressAction: root.clicked(Qt.LeftButton)

    icon: Item {
        implicitWidth: 24
        implicitHeight: 24

        Rectangle {
            anchors.centerIn: parent
            width: 32
            height: 26
            radius: 8
            color: Theme.withAlpha(Theme.accent, 0.17)
            opacity: root.hovered || panel.visible ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }

        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer

            ShapePath {
                strokeColor: root.hovered || panel.visible ? BarStyle.text : Theme.accent
                strokeWidth: 1.65
                capStyle: ShapePath.RoundCap
                fillColor: "transparent"
                PathSvg {
                    path: "M4.8 18.4 A8.3 8.3 0 0 1 12.5 5.7 M20 11.9 A8.3 8.3 0 0 1 19.2 18.4 M9 20 H15"
                }
            }

            ShapePath {
                strokeColor: Theme.accentAlt
                strokeWidth: 1.7
                capStyle: ShapePath.RoundCap
                fillColor: "transparent"
                PathSvg { path: "M11.9 15.4 L15.3 11.2" }
            }

            ShapePath {
                strokeWidth: -1
                fillColor: Theme.accentAlt
                PathSvg {
                    path: "M11.9 13.8 a1.6 1.6 0 1 0 0 3.2 a1.6 1.6 0 1 0 0 -3.2 Z"
                        + " M18.4 2.3 C18.8 4.6 20 5.7 22.3 6.1 C20 6.5 18.8 7.6 18.4 9.9"
                        + " C18 7.6 16.8 6.5 14.5 6.1 C16.8 5.7 18 4.6 18.4 2.3 Z"
                }
            }
        }
    }

    onClicked: button => {
        if (button !== Qt.LeftButton) return;
        if (panel.visible) {
            panel.visible = false;
            return;
        }
        root.providers = [];
        panel.visible = true;
        query.running = true;
    }

    Process {
        id: query
        command: [Omh.omh, "quota"]
        stdout: StdioCollector { id: output }
        onExited: (code, status) => {
            if (code === 0 && status === 0) {
                try {
                    const data = JSON.parse(output.text);
                    if (Array.isArray(data)) root.providers = data;
                } catch (_) {}
            }
            if (!root.providers.length) panel.visible = false;
        }
    }

    PopupWindow {
        id: panel
        anchor.item: root
        anchor.edges: Theme.barBottom ? Edges.Top : Edges.Bottom
        anchor.gravity: Theme.barBottom ? Edges.Top : Edges.Bottom
        anchor.margins.top: Theme.barBottom ? 0 : 6
        anchor.margins.bottom: Theme.barBottom ? 6 : 0
        implicitWidth: Math.min(380, screen ? screen.width - 24 : 380)
        implicitHeight: Math.min(results.implicitHeight + 28, screen ? screen.height - 90 : 520, 520)
        color: "transparent"
        visible: false
        grabFocus: true
        onVisibleChanged: if (visible) card.forceActiveFocus()

        Rectangle {
            id: card
            anchors.fill: parent
            radius: 12
            color: Theme.bgSolid
            border.width: 1
            border.color: BarStyle.border
            focus: true
            Keys.onEscapePressed: panel.visible = false

            Flickable {
                anchors.fill: parent
                anchors.margins: 14
                contentWidth: width
                contentHeight: results.implicitHeight
                clip: true
                ScrollBar.vertical: ScrollBar {}

                ColumnLayout {
                    id: results
                    width: parent.width
                    spacing: 12

                    Text {
                        visible: !root.providers.length
                        text: "正在查询额度…"
                        color: Theme.muted
                        font.family: Theme.font
                        font.pixelSize: 13
                    }

                    Repeater {
                        model: root.providers
                        delegate: ColumnLayout {
                            id: provider
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 6

                            Text {
                                Layout.fillWidth: true
                                text: provider.modelData.name
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                color: Theme.accent
                                font.family: Theme.font
                                font.pixelSize: 15
                                font.bold: true
                            }

                            Repeater {
                                model: provider.modelData.rows
                                delegate: RowLayout {
                                    id: entry
                                    required property var modelData
                                    readonly property string reset: modelData.resetAt
                                        ? Qt.formatDateTime(new Date(modelData.resetAt * 1000), "M/d HH:mm")
                                        : ""
                                    Layout.fillWidth: true
                                    spacing: 8

                                    Text {
                                        Layout.fillWidth: true
                                        text: entry.modelData.label
                                        textFormat: Text.PlainText
                                        elide: Text.ElideRight
                                        color: Theme.fg
                                        font.family: Theme.font
                                        font.pixelSize: 13
                                    }
                                    Text {
                                        text: entry.modelData.remaining === undefined
                                            ? entry.modelData.value : "剩余 " + entry.modelData.remaining + "%"
                                        textFormat: Text.PlainText
                                        color: Theme.fg
                                        font.family: Theme.font
                                        font.pixelSize: 13
                                        font.bold: true
                                    }
                                    Text {
                                        visible: entry.reset !== ""
                                        text: entry.reset + " 重置"
                                        color: Theme.muted
                                        font.family: Theme.font
                                        font.pixelSize: 11
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
