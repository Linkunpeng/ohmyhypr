import QtQuick
import Quickshell

Image {
    required property string symbol

    source: Quickshell.shellDir + "/power/icons/" + symbol + ".png"
    fillMode: Image.PreserveAspectFit
    mipmap: true
}
