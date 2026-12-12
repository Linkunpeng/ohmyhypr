import QtQuick
import "../services"
import "../components"

PanelButton {
    property bool chosen: false
    foreground: chosen ? Theme.bgSolid : Theme.fg
    fill: chosen ? Theme.accent : Theme.surface
    accent: chosen ? Theme.fg : Theme.accent
    font.family: Theme.font
    font.pixelSize: Theme.fontSize
    horizontalPadding: Theme.buttonPadding
    minimumHeight: Theme.buttonHeight
    cornerRadius: Theme.buttonRadius
    transitionMs: Theme.controlDuration
    focusPolicy: Qt.NoFocus
}
