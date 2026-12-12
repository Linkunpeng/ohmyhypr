pragma ComponentBehavior: Bound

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
    readonly property bool animated: Theme.data.effects?.animation !== "none"
    readonly property bool confirming: pendingAction !== ""
    readonly property string actionSymbol: pendingAction === "reboot" ? "reboot-longhair" : "shutdown-twintails"
    readonly property string actionLabel: pendingAction === "poweroff" ? "关机" : "重启"
    readonly property string statusText: request.running ? "正在提交请求…"
        : error || (nested && confirming ? "嵌套会话仅供预览。" : "")

    readonly property color panelTone: mix(Theme.bgSolid, Theme.surface, Theme.dark ? 0.48 : 0.22)
    readonly property color rebootTint: mix(Theme.accent, "#91d8bd", 0.65)
    readonly property color warningTint: error ? Theme.urgent : "#ffb85c"
    readonly property int corner: Math.max(20, Theme.radius + 8)

    visible: menuOpen
    screen: Quickshell.screens.find(s => s.name === root.targetScreen) ?? Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    color: "#9c080912"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "omh-power"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

    function mix(base: color, tint: color, amount: real): color {
        return Qt.rgba(
            base.r + (tint.r - base.r) * amount,
            base.g + (tint.g - base.g) * amount,
            base.b + (tint.b - base.b) * amount, 1
        );
    }

    function toggle(): void {
        if (request.running) return;
        if (menuOpen) {
            menuOpen = false;
            return;
        }
        pendingAction = "";
        error = "";
        targetScreen = Hyprland.focusedMonitor?.name ?? "";
        menuOpen = true;
        powerButton.forceActiveFocus(Qt.TabFocusReason);
        if (animated) entrance.restart();
    }

    function select(action: string): void {
        const previousAction = pendingAction;
        pendingAction = action;
        error = "";
        const target = confirming ? cancelButton : previousAction === "reboot" ? rebootButton : powerButton;
        target.forceActiveFocus(Qt.TabFocusReason);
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
                console.warn("Power menu:", root.error);
                cancelButton.forceActiveFocus(Qt.TabFocusReason);
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        onClicked: if (!request.running) root.menuOpen = false
    }

    FocusScope {
        id: panel
        readonly property bool compact: parent.width < 480 || parent.height < 360
        readonly property int inset: compact ? 12 : 24
        readonly property int cardSpacing: compact ? 10 : 14
        readonly property int footerSpacing: compact ? 10 : 18
        readonly property int footerHeight: compact ? 40 : 56
        readonly property int cardHeight: Math.max(0, Math.floor(Math.min(
            (width - 2 * inset - cardSpacing) / 2,
            parent.height - 24 - 2 * inset - footerSpacing - footerHeight
        )))
        readonly property int actionSize: Math.max(0, cardHeight - (compact ? 12 : 24))
        anchors.centerIn: parent
        width: Math.max(0, Math.min(820, parent.width - (compact ? 24 : 48)))
        height: content.implicitHeight + 2 * inset
        Keys.onEscapePressed: root.back()
        Keys.onPressed: event => {
            if (event.modifiers !== Qt.NoModifier || (event.key !== Qt.Key_H && event.key !== Qt.Key_L))
                return;

            const left = event.key === Qt.Key_H;
            const target = root.confirming ? (left ? cancelButton : confirmButton)
                : (left ? powerButton : rebootButton);
            if (target.enabled)
                target.forceActiveFocus(Qt.TabFocusReason);
            event.accepted = true;
        }

        ParallelAnimation {
            id: entrance
            NumberAnimation { target: panel; property: "opacity"; from: 0; to: 1; duration: Theme.duration(150) }
            NumberAnimation { target: panel; property: "scale"; from: 0.975; to: 1; duration: Theme.duration(180); easing.type: Easing.OutCubic }
        }

        Rectangle {
            anchors.fill: parent
            anchors.topMargin: 10
            anchors.bottomMargin: -12
            anchors.leftMargin: -5
            anchors.rightMargin: -5
            radius: root.corner + 4
            color: "#29000000"
        }

        Rectangle {
            anchors.fill: parent
            radius: root.corner
            border.color: Theme.withAlpha(Theme.fg, 0.16)
            gradient: Gradient {
                GradientStop { position: 0; color: root.mix(root.panelTone, Theme.accent, Theme.dark ? 0.15 : 0.08) }
                GradientStop { position: 0.60; color: root.panelTone }
                GradientStop { position: 1; color: root.mix(root.panelTone, Theme.bgSolid, 0.30) }
            }
        }

        MouseArea { anchors.fill: parent }

        ColumnLayout {
            id: content
            anchors.fill: parent
            anchors.margins: panel.inset
            spacing: panel.footerSpacing

            // Both states use the same bounds. The confirm button stays below
            // the action cards so a second click at the same spot cannot submit.
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: panel.cardHeight

                RowLayout {
                    anchors.fill: parent
                    spacing: panel.cardSpacing
                    visible: !root.confirming

                    MenuButton {
                        id: powerButton
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 1
                        text: "关机"
                        symbol: "shutdown-twintails"
                        portrait: true
                        iconSize: panel.actionSize
                        tint: Theme.urgent
                        KeyNavigation.right: rebootButton
                        onClicked: root.select("poweroff")
                    }

                    MenuButton {
                        id: rebootButton
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 1
                        text: "重启"
                        symbol: "reboot-longhair"
                        portrait: true
                        iconSize: panel.actionSize
                        tint: root.rebootTint
                        onClicked: root.select("reboot")
                    }
                }

                Rectangle {
                    anchors.fill: parent
                    visible: root.confirming
                    radius: root.corner - 6
                    color: root.mix(root.panelTone, root.warningTint, root.error ? 0.20 : 0.08)
                    border.color: Theme.withAlpha(root.warningTint, root.error ? 0.70 : 0.28)

                    PowerIcon {
                        anchors.centerIn: parent
                        width: panel.actionSize
                        height: width
                        symbol: root.actionSymbol
                        opacity: request.running ? 0.55 : 1
                    }

                    Rectangle {
                        anchors {
                            right: parent.right
                            bottom: parent.bottom
                            margins: panel.inset - 2
                        }
                        width: panel.compact ? 30 : 48
                        height: width
                        radius: width / 2
                        color: root.mix(root.panelTone, root.warningTint, 0.16)
                        border.color: Theme.withAlpha(root.warningTint, 0.45)

                        PowerIcon {
                            anchors.centerIn: parent
                            width: parent.width * 0.80
                            height: width
                            symbol: "warning"
                            visible: !request.running
                        }

                        BusyIndicator {
                            anchors.fill: parent
                            anchors.margins: 4
                            running: request.running
                            visible: running
                        }
                    }
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: panel.footerHeight

                MenuButton {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: panel.footerHeight
                    height: parent.height
                    visible: !root.confirming
                    text: "关闭菜单"
                    symbol: "close"
                    onClicked: root.menuOpen = false
                }

                RowLayout {
                    anchors.horizontalCenter: parent.horizontalCenter
                    height: parent.height
                    spacing: 10
                    visible: root.confirming

                    MenuButton {
                        id: cancelButton
                        Layout.preferredWidth: panel.footerHeight + 12
                        Layout.fillHeight: true
                        text: "取消"
                        symbol: "close"
                        enabled: !request.running
                        Accessible.description: root.statusText || "正在运行的应用将关闭，请先保存正在编辑的内容。"
                        KeyNavigation.right: confirmButton
                        onClicked: root.select("")
                    }

                    MenuButton {
                        id: confirmButton
                        Layout.preferredWidth: panel.footerHeight + 20
                        Layout.fillHeight: true
                        text: "确认" + root.actionLabel
                        symbol: "arrow"
                        iconSize: panel.compact ? 30 : 36
                        tint: Theme.urgent
                        primary: true
                        enabled: !request.running && !root.nested
                        onClicked: root.submit()
                    }
                }
            }
        }
    }

    component MenuButton: Button {
        id: button
        required property string symbol
        property int iconSize: panel.compact ? 23 : 30
        property color tint: Theme.accent
        property bool primary: false
        property bool portrait: false
        readonly property color face: root.mix(root.panelTone, Theme.surface, 0.62)
        property color tone: root.mix(face, tint, down ? 0.32 : hovered ? 0.23 : primary ? 0.17 : 0.055)

        padding: 0
        hoverEnabled: true
        Accessible.name: text
        Keys.onReturnPressed: event => { if (!event.isAutoRepeat) button.click(); }
        Keys.onEnterPressed: event => { if (!event.isAutoRepeat) button.click(); }

        Behavior on tone {
            enabled: root.animated
            ColorAnimation { duration: Theme.duration(100) }
        }

        background: Rectangle {
            radius: root.corner - 6
            border.color: button.visualFocus ? root.mix(button.tint, Theme.fg, 0.45)
                : Theme.withAlpha(button.tint, button.hovered || button.primary ? 0.48 : 0.23)
            border.width: button.visualFocus ? 2 : 1
            opacity: button.enabled ? 1 : 0.50
            gradient: Gradient {
                GradientStop { position: 0; color: root.mix(button.tone, button.tint, button.portrait ? 0.13 : 0.035) }
                GradientStop { position: 1; color: button.tone }
            }
        }

        contentItem: Item {
            implicitWidth: button.iconSize
            implicitHeight: button.iconSize

            PowerIcon {
                anchors.centerIn: parent
                width: Math.max(0, Math.min(button.iconSize, parent.height - 8, parent.width - 12))
                height: width
                symbol: button.symbol
                opacity: button.enabled ? 1 : 0.40
            }
        }
    }
}
