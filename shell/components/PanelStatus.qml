import QtQuick

Text {
    id: status
    required property var design
    property bool loading: false
    property string loadingText: qsTr("正在加载…")
    property string errorText: ""
    property string emptyText: ""
    property string detail: ""

    visible: text.length > 0
    text: errorText || (loading ? loadingText : emptyText || detail)
    textFormat: Text.PlainText
    font.family: design.font
    font.pixelSize: design.fontSize
    color: errorText ? design.urgent : design.muted
    wrapMode: Text.Wrap
    maximumLineCount: 3
    elide: Text.ElideRight
    Accessible.role: Accessible.StaticText
    Accessible.name: text
}
