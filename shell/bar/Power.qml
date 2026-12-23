import QtQuick
import "../services"

// waybar group/status: power button opening the built-in power menu; hover reveals lock on its left.
Drawer {
    leftToRight: false

    leader: Module {
        text: " ⏻ "
        tooltip: "电源菜单"
        onClicked: Omh.dispatch('hl.dsp.global("ohmyhypr:power-menu")')
    }

    Module {
        text: "\udb80\udf3e"
        color: BarStyle.teal
        tooltip: "锁定屏幕"
        onClicked: Omh.run(["lock"])
    }
}
