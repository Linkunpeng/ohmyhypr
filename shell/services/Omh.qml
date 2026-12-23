pragma Singleton

// Shared shell state plus helpers for talking to Hyprland and the brain.

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io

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
    property var barLayout: ({})
    onBarHiddenChanged: if (barHidden) quotaScreen = ""

    Process {
        id: readBar
        command: [root.omh, "bar-config"]
        running: true
        stdout: StdioCollector { id: layoutJson }
        onExited: (code, status) => {
            try {
                if (code || status) throw new Error();
                root.barLayout = JSON.parse(layoutJson.text);
            } catch (_) {
                console.warn("保留现有状态栏布局，请用 bin/omh bar-config 检查配置");
            }
        }
    }
    IpcHandler {
        target: "bar"
        function reload(): void { if (!readBar.running) readBar.running = true; }
    }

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
