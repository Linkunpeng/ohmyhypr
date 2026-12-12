import QtQuick
import "../components"
import "../services"

PanelButton {
    id: button
    property alias label: button.text
    foreground: Theme.fg
    fill: Theme.surface
    accent: Theme.accent
    cornerRadius: Theme.buttonRadius
    minimumHeight: Theme.buttonHeight
    horizontalPadding: Theme.buttonPadding
    transitionMs: Theme.controlDuration
    font.family: Theme.font
    font.pixelSize: 12
}
