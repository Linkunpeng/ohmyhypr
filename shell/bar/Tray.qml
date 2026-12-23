import QtQuick
import Quickshell
import Quickshell.DBusMenu
import Quickshell.Services.SystemTray
import Quickshell.Widgets
import "../services"

// Page long trays in compact mode so each item keeps a full click target.
Item {
    id: root
    readonly property int itemCount: icons.count
    visible: itemCount > 0
    readonly property int gap: Math.max(2, BarStyle.spacing + 1)
    readonly property int compactWidth: (20 + gap) * 4 - gap + 2 * BarStyle.padding
    readonly property bool paged: width < implicitWidth
    property int page: 0
    onItemCountChanged: page = 0
    onPagedChanged: page = 0
    implicitWidth: itemCount > 0 ? (20 + gap) * itemCount - gap + 2 * BarStyle.padding : 0
    implicitHeight: BarStyle.moduleHeight
    Component.onCompleted: TrayRecovery.schedule()

    Row {
        id: row
        anchors.centerIn: parent
        spacing: root.gap
        Repeater {
            id: icons
            model: SystemTray.items
            delegate: Item {
                id: entry
                required property var modelData
                required property int index
                visible: !root.paged || Math.floor(index / 3) === root.page
                width: 20
                height: BarStyle.moduleHeight
                Loader {
                    active: mouse.containsMouse && !menu.visible
                    sourceComponent: BarTooltip {
                        target: entry
                        text: entry.modelData.tooltipTitle || entry.modelData.title || entry.modelData.id
                    }
                }
                IconImage {
                    id: icon
                    anchors.centerIn: parent
                    implicitSize: 20
                    source: entry.modelData.icon
                    opacity: entry.modelData.status === Status.Passive ? 0.6 : 1
                }
                Text {
                    anchors.centerIn: parent
                    visible: icon.status === Image.Error || icon.status === Image.Null
                    text: (entry.modelData.title || entry.modelData.id || "?").slice(0, 1).toUpperCase()
                    color: BarStyle.text
                    font.family: BarStyle.font
                    font.pixelSize: BarStyle.fontSize
                    font.bold: true
                }
                MouseArea {
                    id: mouse
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                    onClicked: event => {
                        if (event.button === Qt.MiddleButton)
                            entry.modelData.secondaryActivate();
                        else if (event.button === Qt.LeftButton && !entry.modelData.onlyMenu)
                            entry.modelData.activate();
                        else if (entry.modelData.hasMenu)
                            menu.open();
                    }
                    onWheel: event => {
                        const horizontal = event.angleDelta.y === 0;
                        entry.modelData.scroll(horizontal ? event.angleDelta.x : event.angleDelta.y, horizontal);
                        event.accepted = true;
                    }
                }
                QsMenuAnchor {
                    id: menu
                    menu: entry.modelData.menu
                    anchor.item: entry
                    anchor.edges: Theme.barBottom ? Edges.Top : Edges.Bottom
                }
            }
        }
        Module {
            width: 20
            visible: root.paged
            text: "…"
            padding: 0
            tooltip: "托盘 · 第 " + (root.page + 1) + " / " + Math.ceil(root.itemCount / 3) + " 页"
            onClicked: button => {
                const pages = Math.ceil(root.itemCount / 3);
                root.page = (root.page + (button === Qt.RightButton ? -1 : 1) + pages) % pages;
            }
        }
    }
}
