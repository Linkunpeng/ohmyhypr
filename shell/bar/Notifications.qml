import QtQuick
import "../services"

// Keep the unread count and bell reachable when only the preview needs eliding.
Item {
    id: root
    required property string screenName
    readonly property int count: NotificationStore.items.length
    readonly property int compactWidth: Math.ceil(bell.implicitWidth)
    implicitWidth: compactWidth + (hint.implicitWidth ? BarStyle.spacing + hint.implicitWidth : 0)
    implicitHeight: BarStyle.moduleHeight

    function toggle(): void {
        NotificationStore.dismissHint();
        NotificationStore.toggle(screenName);
    }

    Module {
        id: bell
        text: (root.count > 0 ? root.count + "&nbsp;" : "") + "\uf0a2"
            + (root.count > 0 ? "<sup><span style=\"color:red\">\uf444</span></sup>" : "") + "&nbsp;"
        textFormat: Text.RichText
        tooltip: "左键打开通知中心 · 右键清空通知"
        onClicked: button => {
            if (button === Qt.RightButton)
                NotificationStore.clear();
            else
                root.toggle();
        }
    }

    Module {
        id: hint
        x: root.compactWidth + BarStyle.spacing
        width: Math.max(0, root.width - x)
        visible: width > padding * 2 + BarStyle.fontSize && text !== ""
        text: NotificationStore.recent ? NotificationStore.preview : ""
        color: BarStyle.gold
        onClicked: root.toggle()
    }
}
