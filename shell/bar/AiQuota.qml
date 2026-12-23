import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "../components"
import "../services"
import "../services/Navigation.js" as Nav

Module {
    id: root
    required property ShellScreen hostScreen
    property real anchorX: 0
    readonly property bool opened: Omh.quotaScreen !== "" && Omh.quotaScreen === hostScreen.name
    Connections {
        target: NotificationStore
        function onCenterOpenChanged(): void {
            if (NotificationStore.centerOpen) Omh.quotaScreen = "";
        }
    }
    Connections {
        target: Connectivity
        function onOpenMenuChanged(): void {
            if (Connectivity.openMenu) Omh.quotaScreen = "";
        }
    }
    Component.onDestruction: if (opened) Omh.quotaScreen = ""

    property var providers: []
    property double updated: 0
    property bool failed: false
    function refresh(force: bool): void {
        if (query.running) return;
        query.command = [Omh.omh, "quota", "--timestamp", ...(force ? ["--refresh"] : [])];
        failed = false;
        query.running = true;
    }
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
            radius: Theme.buttonRadius
            color: Theme.withAlpha(Theme.accent, 0.17)
            opacity: root.hovered || panel.visible ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: BarStyle.transition } }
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
            Omh.quotaScreen = "";
            return;
        }
        NotificationStore.centerOpen = false;
        Connectivity.openMenu = "";
        anchorX = root.mapToItem(null, root.width / 2, 0).x;
        Omh.quotaScreen = hostScreen.name;
        if (Date.now() - updated >= 120000 || failed) refresh(failed);
    }

    Process {
        id: query
        stdout: StdioCollector { id: output }
        onExited: (code, status) => {
            if (code === 0 && status === 0) {
                try {
                    const data = JSON.parse(output.text);
                    if (Array.isArray(data.providers) && data.providers.length) {
                        root.providers = data.providers;
                        root.updated = data.updated * 1000;
                        return;
                    }
                } catch (_) {}
            }
            root.failed = true;
        }
    }

    PanelWindow {
        screen: root.hostScreen
        visible: Omh.quotaScreen !== ""
        anchors { top: true; bottom: true; left: true; right: true }
        exclusionMode: ExclusionMode.Ignore
        color: "transparent"
        WlrLayershell.namespace: "omh-quota-dismiss"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        MouseArea { anchors.fill: parent; onClicked: Omh.quotaScreen = "" }
    }

    PanelWindow {
        id: panel
        screen: root.hostScreen
        visible: root.opened
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "omh-quota"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        anchors { top: !Theme.barBottom; bottom: Theme.barBottom; left: true }
        readonly property int barOffset: BarStyle.marginTop + BarStyle.boxHeight + BarStyle.popupGap
        margins {
            top: Theme.barBottom ? 0 : panel.barOffset
            bottom: Theme.barBottom ? panel.barOffset : 0
            left: Math.max(0, Math.min(root.hostScreen.width - panel.implicitWidth,
                Math.round(root.anchorX - panel.implicitWidth / 2)))
        }
        implicitWidth: Math.min(380, screen ? screen.width - 24 : 380)
        implicitHeight: Math.min(results.implicitHeight + card.headerHeight + Theme.sectionGap + 2 * Theme.panelPadding, screen ? screen.height - 90 : 520, 520)
        color: "transparent"
        onVisibleChanged: if (visible) card.forceActiveFocus()

        PanelFrame {
            id: card
            anchors.fill: parent
            design: Theme
            title: qsTr("AI 额度")
            border.color: BarStyle.border
            onDismissed: Omh.quotaScreen = ""
            Keys.onPressed: event => {
                if (event.key === Qt.Key_R && event.modifiers === Qt.NoModifier) {
                    root.refresh(true);
                    event.accepted = true;
                } else Nav.scroll(quotaView, event);
            }
            Flickable {
                id: quotaView
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: width
                contentHeight: results.implicitHeight
                clip: true
                ScrollBar.vertical: ScrollBar {}

                ColumnLayout {
                    id: results
                    width: parent.width
                    spacing: Theme.sectionGap

                    PanelStatus {
                        design: Theme
                        Layout.fillWidth: true
                        loading: query.running
                        loadingText: "正在刷新…"
                        errorText: !root.failed ? "" : root.providers.length
                            ? "刷新失败，显示上次结果 · R 重试" : "暂无额度数据 · R 重试"
                        detail: Qt.formatTime(new Date(root.updated), "HH:mm:ss") + " 更新 · R 刷新"
                    }

                    Repeater {
                        model: root.providers
                        delegate: ColumnLayout {
                            id: provider
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: Theme.itemGap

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
