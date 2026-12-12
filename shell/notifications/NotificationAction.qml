import QtQuick
import "../components"
import "../services"

PanelButton {
    pill: true
    foreground: Theme.fg
    fill: Theme.bgSolid
    accent: Theme.accent
    minimumHeight: Theme.buttonHeight - 4
    horizontalPadding: Theme.buttonPadding - 1
    transitionMs: Theme.controlDuration
    font.family: Theme.font
    font.pixelSize: 11
}
