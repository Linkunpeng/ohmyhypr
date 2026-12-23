import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
import "../services"
import "../components"
import "../services/Navigation.js" as Nav
import "../components/Appearance.js" as Appearance

PanelWindow {
    id: root
    visible: Omh.wallpaperPickerOpen
    screen: Quickshell.screens.find(s => s.name === root.targetScreen) ?? Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    color: Theme.withAlpha(Theme.bgSolid, 0.55)
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "omh-wallpapers"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

    property var images: []
    property string directory: ""
    readonly property string targetScreen: Omh.wallpaperTargetScreen
    readonly property bool connected: !!targetScreen && Quickshell.screens.some(s => s.name === targetScreen)
    readonly property bool selectable: visible && connected && !request.saving && !request.scanning && images.length > 0
    property string error: ""

    function refresh(): void {
        if (request.saving) return;
        error = connected ? "" : "目标屏幕已断开，请重新打开壁纸面板";
        images = [];
        directory = "";
        chosen = -1;
        request.list(connected ? ["wallpaper", "list", "--screen", targetScreen] : []);
    }
    onConnectedChanged: if (visible) refresh()
    onTargetScreenChanged: if (visible) refresh()
    property string fit: ""
    property bool allScreens: false
    property int chosen: -1
    function args(): var {
        const image = images[chosen];
        if (!image || !targetScreen) return [];
        const command = ["wallpaper", "set", image.path];
        if (fit) command.push("--fit", fit);
        if (!allScreens) command.push("--screen", targetScreen);
        return command;
    }
    function choose(index: int): void {
        if (!selectable || !images[index]) return;
        chosen = index;
        error = "";
        const command = args();
        request.request([...command, "--preview"], command);
    }
    function apply(): void {
        if (!selectable || !images[grid.currentIndex] || request.comparing) return;
        if (chosen !== grid.currentIndex) choose(grid.currentIndex);
        request.save();
    }
    AppearanceRequest {
        id: request
        active: root.visible
        onSaved: Omh.wallpaperPickerOpen = false
        onListed: data => {
            if (!Appearance.validCatalog(data, root.targetScreen)) {
                root.error = "无法读取目标屏幕的壁纸目录";
                return;
            }
            root.directory = data.directory;
            root.images = data.items;
            root.error = data.error || "";
            grid.currentIndex = root.images.length ? Math.max(0, root.images.findIndex(i => i.current)) : -1;
        }
    }
    onVisibleChanged: {
        if (visible) {
            chosen = -1;
            fit = "";
            request.comparing = false;
            allScreens = false;
            refresh();
            grid.forceActiveFocus();
        }
    }

    MouseArea { anchors.fill: parent; onClicked: if (!request.saving) Omh.wallpaperPickerOpen = false }
    Rectangle {
        anchors.centerIn: parent
        width: Math.min(1040, root.width - 48)
        height: Math.min(720, root.height - 96)
        color: Theme.bgSolid
        radius: Math.max(12, Theme.radius)
        border.color: Theme.accent
        border.width: 1
        MouseArea { anchors.fill: parent }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Theme.panelPadding + 6
            spacing: Theme.sectionGap + 2
            Text {
                text: "选择壁纸 · " + root.targetScreen
                color: Theme.fg
                font.family: Theme.font
                font.pixelSize: 22
            }
            Text {
                text: root.directory
                color: Theme.muted
                font.family: Theme.font
                Layout.fillWidth: true
                elide: Text.ElideMiddle
            }
            GridView {
                id: grid
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: root.images
                cellWidth: width / Math.max(1, Math.floor(width / 220))
                cellHeight: 168
                keyNavigationEnabled: root.selectable
                focus: true
                ScrollBar.vertical: ScrollBar {}
                Keys.onReleased: event => {
                    if (event.key === Qt.Key_Space && !event.isAutoRepeat) request.comparing = false;
                }
                Keys.onPressed: event => {
                    if (!root.selectable) return;
                    if (event.key === Qt.Key_Space) {
                        request.comparing = true;
                        event.accepted = true;
                        return;
                    }
                    switch (Nav.direction(event)) {
                    case "left": grid.moveCurrentIndexLeft(); break;
                    case "right": grid.moveCurrentIndexRight(); break;
                    case "down": grid.moveCurrentIndexDown(); break;
                    case "up": grid.moveCurrentIndexUp(); break;
                    default: return;
                    }
                    root.choose(grid.currentIndex);
                    event.accepted = true;
                }
                Keys.onEscapePressed: if (!request.saving) Omh.wallpaperPickerOpen = false
                Keys.onReturnPressed: root.apply()
                Keys.onEnterPressed: root.apply()
                delegate: Item {
                    id: tile
                    required property var modelData
                    required property int index
                    width: grid.cellWidth
                    height: grid.cellHeight
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 5
                        radius: 8
                        color: Theme.surface
                        border.width: tile.index === grid.currentIndex ? 3 : 1
                        border.color: tile.index === grid.currentIndex ? Theme.accent : Theme.muted
                        Image {
                            anchors { top: parent.top; left: parent.left; right: parent.right; margins: 5 }
                            height: 116
                            source: tile.modelData.url
                            sourceSize: Qt.size(400, 240)
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                        }
                        Text {
                            textFormat: Text.PlainText
                            anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 10 }
                            text: (tile.modelData.current ? "● " : "") + tile.modelData.name
                            color: Theme.fg
                            font.family: Theme.font
                            elide: Text.ElideMiddle
                        }
                        MouseArea {
                            anchors.fill: parent
                            enabled: root.selectable
                            onClicked: { grid.currentIndex = tile.index; root.choose(tile.index); grid.forceActiveFocus(); }
                            onDoubleClicked: { grid.currentIndex = tile.index; root.apply(); }
                        }
                    }
                }
                Text {
                    anchors.centerIn: parent
                    visible: root.images.length === 0
                    text: request.scanning ? "正在读取壁纸…" : "目录中暂无图片"
                    color: Theme.muted
                    font.family: Theme.font
                }
            }
            Text {
                Layout.fillWidth: true
                visible: text !== ""
                text: root.error || request.error
                textFormat: Text.PlainText
                color: Theme.urgent
                wrapMode: Text.Wrap
                font.family: Theme.font
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: request.saving ? (request.needsSync ? "正在同步…" : "正在保存…")
                        : request.needsSync ? "Enter 重试同步 · Esc 关闭"
                        : request.loading ? "正在取色…" : "方向键预览 · 空格对比 · Enter 应用 · Esc 取消"
                    elide: Text.ElideRight
                    color: Theme.muted
                    font.family: Theme.font
                }
                Button {
                    text: root.fit === "contain" ? "适应" : root.fit === "cover" ? "填充" : root.fit === "center" ? "居中" : "保留比例设置"
                    enabled: root.selectable
                    onClicked: {
                        root.fit = ({"": "cover", cover: "contain", contain: "center", center: ""})[root.fit];
                        root.choose(grid.currentIndex);
                        grid.forceActiveFocus();
                    }
                }
                Button { text: "刷新"; enabled: !request.scanning && !request.saving; onClicked: root.refresh() }
                Button {
                    text: root.allScreens ? "全部屏幕" : "当前屏幕"
                    enabled: root.selectable
                    onClicked: { root.allScreens = !root.allScreens; root.choose(grid.currentIndex); grid.forceActiveFocus(); }
                }
                Button { text: request.needsSync ? "重试同步" : "应用"; enabled: root.selectable && !request.comparing; onClicked: root.apply() }
                Button { text: "关闭"; enabled: !request.saving; onClicked: Omh.wallpaperPickerOpen = false }
            }
        }
    }
}
