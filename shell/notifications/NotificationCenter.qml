import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
import "../components"
import "../services"
import "../services/Navigation.js" as Nav

PanelWindow {
    id: panel
    required property var modelData
    screen: modelData
    visible: NotificationStore.centerOpen && (NotificationStore.targetScreen
        ? modelData.name === NotificationStore.targetScreen : modelData === Quickshell.screens[0])
    anchors { top: true }
    margins { top: 60 }
    implicitWidth: Math.min(448, screen ? screen.width - 36 : 448)
    implicitHeight: Math.min(500, screen ? screen.height - 110 : 500)
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.namespace: "omh-notifications"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand

    readonly property color background: Theme.bgSolid
    readonly property color surface: Theme.palette.surface ?? "#24273a"
    readonly property color foreground: Theme.fg
    readonly property color muted: Theme.muted
    readonly property color accent: Theme.accent
    readonly property string fontFamily: Theme.font
    readonly property int cornerRadius: Math.max(14, Theme.radius)

    PanelFrame {
        design: Theme
        id: glass
        anchors.fill: parent
        anchors.margins: 6
        radius: panel.cornerRadius
        color: Qt.rgba(panel.background.r, panel.background.g, panel.background.b, Theme.palette.opacity ?? 0.9)
        border.width: 1
        border.color: panel.accent
        Keys.onPressed: event => {
            const step = Nav.vertical(event);
            if (!step || !noticeList.count) return;
            noticeList.currentIndex = Math.max(0, Math.min(noticeList.count - 1, noticeList.currentIndex + step));
            event.accepted = true;
        }
        function toggleDetails(): void {
            const item = noticeList.currentItem;
            if (item) item.expanded = !item.expanded;
        }
        Keys.onReturnPressed: glass.toggleDetails()
        Keys.onEnterPressed: glass.toggleDetails()
        onDismissed: NotificationStore.centerOpen = false

        title: "Notifications"
        actions: [
            Text {
                text: NotificationStore.items.length.toString()
                color: panel.muted
                font.family: panel.fontFamily
                font.pixelSize: Theme.fontSize
            },
            NotificationAction {
                text: "Clear all"
                visible: NotificationStore.items.length > 0
                onClicked: NotificationStore.clear()
            }
        ]
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: panel.accent; opacity: 0.4 }
        ListView {
            id: noticeList
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: Theme.itemGap
            model: NotificationStore.items
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            delegate: Rectangle {
                id: card
                required property var modelData
                property bool expanded: false
                width: noticeList.width
                height: content.implicitHeight + 24
                radius: panel.cornerRadius - 4
                color: panel.surface
                border.width: 1
                border.color: ListView.isCurrentItem ? panel.accent : Qt.rgba(panel.accent.r, panel.accent.g, panel.accent.b, cardArea.containsMouse ? 0.6 : 0.25)
                Behavior on border.color { ColorAnimation { duration: Theme.controlDuration } }
                MouseArea {
                    id: cardArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: card.expanded = !card.expanded
                }
                Column {
                    id: content
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                    spacing: Theme.itemGap
                    RowLayout {
                        width: parent.width
                        Text {
                            Layout.fillWidth: true
                            text: card.modelData.app || "Notification"
                            textFormat: Text.PlainText
                            color: panel.accent
                            font.family: panel.fontFamily
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                        Text {
                            text: Qt.formatTime(new Date(card.modelData.time * 1000), "HH:mm")
                            color: panel.muted
                            font.family: panel.fontFamily
                            font.pixelSize: 11
                        }
                    }
                    Text {
                        width: parent.width
                        visible: text.length > 0
                        text: card.modelData.title || ""
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        color: panel.foreground
                        font.family: panel.fontFamily
                        font.pixelSize: 14
                        font.bold: true
                    }
                    Text {
                        width: parent.width
                        visible: text.length > 0
                        text: card.modelData.body || ""
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        maximumLineCount: card.expanded ? 2147483647 : 3
                        elide: Text.ElideRight
                        color: panel.muted
                        font.family: panel.fontFamily
                        font.pixelSize: 12
                    }
                    Text {
                        visible: !!card.modelData.body
                        text: card.expanded ? "Show less" : "Show details"
                        color: panel.accent
                        font.family: panel.fontFamily
                        font.pixelSize: 11
                    }
                    Flow {
                        width: parent.width
                        spacing: Theme.itemGap
                        Repeater {
                            model: card.modelData.live ? card.modelData.actions : []
                            delegate: NotificationAction {
                                required property string modelData
                                required property int index
                                text: modelData
                                onClicked: NotificationStore.invoke(card.modelData.id, index)
                            }
                        }
                        NotificationAction { text: "Remove"; onClicked: NotificationStore.remove(card.modelData.id) }
                    }
                }
            }
            PanelStatus {
                design: Theme
                anchors.centerIn: parent
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                emptyText: noticeList.count ? "" : "No notifications yet"
            }
        }
    }
}
