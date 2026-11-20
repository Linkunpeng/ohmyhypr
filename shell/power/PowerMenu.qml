import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland
import "../services"

PanelWindow {
    id: root

    property bool menuOpen: false
    property string targetScreen: ""
    property string pendingAction: ""
    property string error: ""
    readonly property bool nested: Quickshell.env("OHMYHYPR_NESTED") === "1"
    readonly property bool confirming: pendingAction !== ""
    readonly property string actionLabel: pendingAction === "poweroff" ? "关机" : "重启"

    visible: menuOpen
    screen: Quickshell.screens.find(s => s.name === root.targetScreen) ?? Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    color: Theme.withAlpha(Theme.bgSolid, 0.55)
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "omh-power"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

    function toggle(): void {
        if (request.running) return;
        if (menuOpen) {
            menuOpen = false;
            return;
        }
        select("");
        targetScreen = Hyprland.focusedMonitor?.name ?? "";
        menuOpen = true;
    }

    function select(action: string): void {
        pendingAction = action;
        error = "";
        leftButton.forceActiveFocus();
    }

    function back(): void {
        if (request.running) return;
        if (confirming) select("");
        else menuOpen = false;
    }

    function submit(): void {
        if (!menuOpen || nested || request.running) return;
        if (pendingAction !== "poweroff" && pendingAction !== "reboot") return;
        error = "";
        // env reports a missing systemctl through the same exit path as a rejected request.
        request.command = ["/usr/bin/env", "systemctl", "--no-ask-password", pendingAction];
        request.running = true;
    }

    Process {
        id: request
        stderr: StdioCollector { id: requestError }
        onExited: code => {
            if (code === 0) root.menuOpen = false;
            else {
                root.error = requestError.text.trim() || "系统拒绝了" + root.actionLabel + "请求。";
                leftButton.forceActiveFocus();
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        onClicked: if (!request.running) root.menuOpen = false
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(396, parent.width - 32)
        height: actions.y + actions.height + (status.visible ? status.height + 16 : 0) + 48
        color: Theme.bgSolid
        radius: Math.max(12, Theme.radius)
        border.color: Theme.withAlpha(Theme.fg, 0.2)
        Keys.onEscapePressed: root.back()

        MouseArea { anchors.fill: parent }

        Item {
            anchors.fill: parent
            anchors.margins: 24

            Text {
                id: title
                anchors.left: parent.left
                anchors.right: parent.right
                text: root.confirming ? "要" + root.actionLabel + "吗？" : "电源菜单"
                color: Theme.fg
                font.family: Theme.font
                font.pixelSize: 24
                font.bold: true
            }

            Rectangle {
                id: warning
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: title.bottom
                anchors.topMargin: 16
                // The confirmation row clears the initial buttons' click area.
                height: Math.max(80, note.implicitHeight + 24)
                visible: root.confirming
                color: Theme.surface
                radius: Math.max(6, Theme.radius - 4)

                Text {
                    id: note
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: 16
                    anchors.verticalCenter: parent.verticalCenter
                    text: "请先保存正在编辑的内容。"
                    color: Theme.fg
                    font.family: Theme.font
                    font.pixelSize: Theme.fontSize
                    wrapMode: Text.Wrap
                }
            }

            RowLayout {
                id: actions
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: root.confirming ? warning.bottom : title.bottom
                anchors.topMargin: 16
                spacing: 10

                MenuButton {
                    id: leftButton
                    focus: true
                    text: root.confirming ? "取消" : "关机"
                    enabled: !request.running
                    KeyNavigation.right: rightButton
                    onClicked: root.select(root.confirming ? "" : "poweroff")
                }

                MenuButton {
                    id: rightButton
                    text: root.confirming ? "确认" + root.actionLabel : "重启"
                    destructive: root.confirming
                    enabled: !request.running && !(root.nested && root.confirming)
                    onClicked: root.confirming ? root.submit() : root.select("reboot")
                }
            }

            Text {
                id: status
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: actions.bottom
                anchors.topMargin: 16
                visible: text !== ""
                text: request.running ? "正在提交请求…" : root.error || (root.nested && root.confirming ? "嵌套会话中禁用系统电源操作。" : "")
                textFormat: Text.PlainText
                color: root.error ? Theme.urgent : Theme.fg
                font.family: Theme.font
                font.pixelSize: Theme.fontSize
                wrapMode: Text.Wrap
                maximumLineCount: 5
                elide: Text.ElideRight
            }
        }
    }

    component MenuButton: Button {
        id: button
        property bool destructive: false
        readonly property color accent: destructive ? Theme.urgent : Theme.accent
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: 44
        font.family: Theme.font
        font.pixelSize: Theme.fontSize + 2
        font.bold: true
        Keys.onReturnPressed: event => { if (!event.isAutoRepeat) button.clicked(); }
        Keys.onEnterPressed: event => { if (!event.isAutoRepeat) button.clicked(); }

        background: Rectangle {
            radius: Math.max(6, Theme.radius - 4)
            color: button.down ? Theme.withAlpha(button.accent, 0.25)
                : button.hovered ? Theme.withAlpha(button.accent, 0.14) : Theme.surface
            border.color: button.activeFocus || button.destructive ? button.accent : "transparent"
            opacity: button.enabled ? 1 : 0.55
        }

        contentItem: Text {
            text: button.text
            font: button.font
            color: button.destructive ? Theme.urgent : Theme.fg
            opacity: button.enabled ? 1 : 0.55
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }
}
