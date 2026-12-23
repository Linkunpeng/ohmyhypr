import QtQuick
import "../components"
import "../services"

PanelButton {
    property bool primary: false
    readonly property bool filled: primary || checked
    foreground: filled && !highlighted ? Theme.bgSolid : Theme.fg
    fill: filled ? Theme.accent : Theme.surface
    accent: Theme.accent
    transitionMs: Theme.controlDuration
    cornerRadius: Theme.buttonRadius
    minimumHeight: Theme.buttonHeight
    horizontalPadding: Theme.buttonPadding
    font.family: Theme.font
    font.pixelSize: Theme.fontSize
    font.bold: filled
}
