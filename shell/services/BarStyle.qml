pragma Singleton

import QtQuick
import Quickshell

Singleton {
    readonly property string font: Theme.monoFont
    readonly property int fontSize: Theme.fontSize
    readonly property int marginTop: Theme.barFloating ? Math.max(3, Theme.gap / 2) : 0
    readonly property int marginSide: Theme.barFloating ? Theme.gap : 0
    readonly property int boxHeight: Math.max(28, Theme.shape.bar_height ?? 34)
    readonly property int moduleHeight: boxHeight - 4
    readonly property int radius: Math.min(moduleHeight / 2, Theme.shape.widget_radius ?? 15)
    readonly property int spacing: 3
    readonly property int padding: 6

    readonly property color background: Theme.withAlpha(Theme.bgSolid, Theme.palette.bar_opacity ?? 0.78)
    readonly property color border: Theme.accent
    readonly property color volume: Theme.accentAlt
    readonly property color text: Theme.fg
    readonly property color inactive: Theme.muted
    readonly property color gold: Theme.accent
    readonly property color sapphire: Theme.accent
    readonly property color mauve: Theme.accentAlt
    readonly property color sky: Theme.fg
    readonly property color teal: Theme.accent
    readonly property color red: Theme.urgent
    readonly property color tooltip: Theme.bgSolid

    // waybar max-length: cut to `max` characters, the last one becoming an ellipsis.
    function elide(text: string, max: int): string {
        const chars = Array.from(text);
        return chars.length > max ? chars.slice(0, max - 1).join("") + "…" : text;
    }
}
