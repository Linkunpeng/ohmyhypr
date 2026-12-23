pragma Singleton

// Shared shell state plus helpers for talking to Hyprland and the brain.

import QtQuick
import Quickshell
import Quickshell.Hyprland

Singleton {
    id: root

    property string quotaScreen: ""
    property bool omniboxOpen: false
    property bool appearanceSaving: false
    property bool themePickerOpen: false
    property bool wallpaperPickerOpen: false
    onThemePickerOpenChanged: if (themePickerOpen) wallpaperPickerOpen = false
    onWallpaperPickerOpenChanged: if (wallpaperPickerOpen) themePickerOpen = false
    property bool barHidden: false
    property bool shortcutGuideOpen: false
    property string wallpaperTargetScreen: ""

    function toggleThemePicker(): void {
        if (!appearanceSaving) themePickerOpen = !themePickerOpen;
    }

    function toggleWallpaperPicker(): void {
        if (appearanceSaving) return;
        if (!wallpaperPickerOpen)
            wallpaperTargetScreen = Hyprland.focusedMonitor?.name ?? "";
        wallpaperPickerOpen = !wallpaperPickerOpen;
    }

    // <repo>/bin/omh runs the brain CLI from this checkout. (Qt.resolvedUrl
    // returns qrc:/qs-blackhole paths under Quickshell; use shellDir.)
    readonly property string repo: Quickshell.shellDir.replace(/\/shell\/?$/, "/")
    readonly property string omh: repo + "bin/omh"

    // Hyprland 0.56 Lua config: dispatch takes a Lua expression, not the
    // legacy "workspace 3" syntax.
    function dispatch(luaExpr: string): void {
        Hyprland.dispatch(luaExpr);
    }

    function focusWorkspace(id: int): void {
        dispatch("hl.dsp.focus({ workspace = " + id + " })");
    }

    // Starts an app named in omh.settings (terminal, files, browser, ...).
    function launch(setting: string): void {
        dispatch("hl.dsp.exec_cmd(OHMYHYPR_SETTINGS." + setting + ")");
    }

    function run(args: list<string>): void {
        Quickshell.execDetached([omh, ...args]);
    }

    function notify(summary: string, body: string): void {
        Quickshell.execDetached(["notify-send", "-a", "ohmyhypr", summary, body]);
    }
}
