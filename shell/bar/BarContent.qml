pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland
import "../services"
import "BarLayout.js" as Layout

Item {
    id: root
    required property ShellScreen screen
    property HyprlandMonitor monitor: Hyprland.monitorFor(screen)
    readonly property alias leftBox: leftSegment
    readonly property alias centerBox: centerSegment
    readonly property alias rightBox: rightSegment
    readonly property var sections: BarStyle.sections
    readonly property var arrangement: Layout.fit(
        Math.max(0, width - 2 * BarStyle.marginSide), sections,
        Object.assign({}, leftSegment.sizes, centerSegment.sizes, rightSegment.sizes), BarStyle.spacing)

    // Only configured modules are instantiated. Keep their state when a resize
    // momentarily hides them, including quota queries and open drawers.
    readonly property var modules: ({
        workspaces, cava, media, title, notifications, clock, quota,
        tray, network, hardware, audio, gpu, launcher, power
    })
    Component { id: workspaces; Workspaces { monitor: root.monitor } }
    Component { id: cava; Module { text: Cava.bars } }
    Component { id: media; Media {} }
    Component { id: title; WindowTitle { monitor: root.monitor } }
    Component { id: notifications; Notifications { screenName: root.screen.name } }
    Component { id: clock; Clock {} }
    Component { id: quota; AiQuota { hostScreen: root.screen } }
    Component { id: tray; Tray {} }
    Component { id: network; NetSpeed { screenName: root.screen.name } }
    Component { id: hardware; Hardware {} }
    Component { id: audio; Audio {} }
    Component { id: gpu; Gpu {} }
    Component { id: launcher; AppDrawer {} }
    Component { id: power; Power {} }

    // Quickshell may fail to resolve inline types when reloading a running bar.
    readonly property int boxY: Theme.barBottom ? 0 : BarStyle.marginTop

    BarSegment {
        id: leftSegment
        design: BarStyle
        modules: root.modules
        names: root.sections.left
        placement: root.arrangement.left
        x: BarStyle.marginSide + placement.x
        y: root.boxY
    }

    BarSegment {
        id: centerSegment
        design: BarStyle
        modules: root.modules
        names: root.sections.center
        placement: root.arrangement.center
        x: BarStyle.marginSide + placement.x
        y: root.boxY
    }

    BarSegment {
        id: rightSegment
        design: BarStyle
        modules: root.modules
        names: root.sections.right
        placement: root.arrangement.right
        x: BarStyle.marginSide + placement.x
        y: root.boxY
    }
}
