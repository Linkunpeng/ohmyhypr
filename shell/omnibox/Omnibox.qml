import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import "../services"
import "Search.js" as Search

PanelWindow {
    id: root
    visible: Omh.omniboxOpen
    screen: Quickshell.screens.find(s => s.name === Hyprland.focusedMonitor?.name) ?? Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    color: Theme.withAlpha(Theme.bgSolid, 0.42)
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "omh-omnibox"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

    readonly property var query: Search.parse(input.text)
    readonly property bool asking: query.mode === "ask"
    readonly property var apps: Search.apps(DesktopEntries.applications.values)
    readonly property var windows: visible && (query.mode === "all" || query.mode === "window")
                                   ? Search.windows(Hyprland.toplevels.values) : []
    readonly property var results: visible && !asking ? Search.results(query, apps, windows) : []
    readonly property var headings: ({app: "应用", window: "窗口", command: "桌面命令", math: "计算结果"})
    property var pending: null
    property int selected: 0
    property var selectedTarget: null

    onVisibleChanged: {
        input.clear();
        pending = null;
        selectedTarget = null;
        if (visible) input.forceActiveFocus();
    }
    onResultsChanged: {
        // A playing track or another live window title may change while navigating.
        const index = selectedTarget ? results.findIndex(r => r.target === selectedTarget) : -1;
        selected = Math.max(0, index);
        if (index < 0) list.positionViewAtBeginning();
        else list.positionViewAtIndex(index, ListView.Contain);
    }

    function close(): void { Omh.omniboxOpen = false; }
    function back(): void {
        if (pending) pending = null;
        else if (ai.item?.confirming) ai.item.confirming = false;
        else close();
        if (visible) input.forceActiveFocus();
    }
    function accept(row): void {
        if (!row) return;
        if (row.kind === "command") {
            pending = row;
            input.forceActiveFocus();
            return;
        }
        if (row.kind === "math") Quickshell.clipboardText = row.title;
        else if (row.kind === "app") row.target?.execute();
        else if (row.kind === "window") row.target?.wayland?.activate();
        close();
    }
    function confirm(): void {
        const command = pending.target;
        close();
        switch (command) {
        case "theme": if (!Omh.appearanceSaving) Omh.themePickerOpen = true; break;
        case "wallpaper": if (!Omh.wallpaperPickerOpen) Omh.toggleWallpaperPicker(); break;
        case "shortcuts": Omh.shortcutGuideOpen = true; break;
        case "bar": Omh.barHidden = !Omh.barHidden; break;
        case "terminal": case "files": case "browser": Omh.launch(command); break;
        }
    }

    MouseArea { anchors.fill: parent; onClicked: root.close() }
    Rectangle {
        id: panel
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(Math.min(parent.height * 0.18, (parent.height - height) / 2))
        width: Math.max(1, Math.min(740, parent.width - 32))
        height: Math.max(1, Math.min(parent.height - 32, content.implicitHeight + 2 * Theme.panelPadding))
        color: Theme.bgSolid
        radius: Theme.radius
        border.color: Theme.withAlpha(Theme.accent, 0.65)
        clip: true
        MouseArea { anchors.fill: parent }
        Keys.onEscapePressed: root.back()

        ColumnLayout {
            id: content
            anchors.fill: parent
            anchors.margins: Theme.panelPadding
            spacing: Theme.sectionGap

            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Text {
                    text: root.asking ? "AI" : root.headings[root.query.mode] || "搜索"
                    color: Theme.accent
                    font.family: Theme.font
                    font.pixelSize: Theme.fontSize
                    font.bold: true
                }
                TextField {
                    id: input
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    placeholderText: "搜索应用、窗口或命令，输入 ? 提问"
                    color: Theme.fg
                    placeholderTextColor: Theme.muted
                    font.family: Theme.font
                    font.pixelSize: Math.max(17, Theme.fontSize + 4)
                    selectionColor: Theme.accent
                    selectedTextColor: Theme.bgSolid
                    readOnly: ai.item?.busy ?? false
                    focus: true
                    background: Item {}
                    onTextChanged: {
                        root.pending = null;
                        root.selectedTarget = null;
                        root.selected = 0;
                        list.positionViewAtBeginning();
                    }
                    Keys.onPressed: event => {
                        if (inputMethodComposing) return;
                        const key = event.key;
                        const ctrl = event.modifiers === Qt.ControlModifier;
                        if (key === Qt.Key_Escape) root.back();
                        else if (key === Qt.Key_Return || key === Qt.Key_Enter) {
                            if (!event.isAutoRepeat) {
                                if (root.asking) ai.item?.submit(false);
                                else if (root.pending) root.confirm();
                                else root.accept(root.results[root.selected]);
                            }
                        } else if (!root.asking && (key === Qt.Key_Up || key === Qt.Key_Down ||
                                key === Qt.Key_Tab || key === Qt.Key_Backtab || (ctrl && (key === Qt.Key_J || key === Qt.Key_K)))) {
                            root.pending = null;
                            const step = key === Qt.Key_Up || key === Qt.Key_Backtab || key === Qt.Key_K ? -1 : 1;
                            root.selected = Search.move(root.results, root.selected, step, key === Qt.Key_Tab || key === Qt.Key_Backtab);
                            root.selectedTarget = root.results[root.selected]?.target ?? null;
                            if (root.selected >= 0) list.positionViewAtIndex(root.selected, ListView.Contain);
                        } else return;
                        event.accepted = true;
                    }
                }
                OmniButton { text: "Esc"; Accessible.name: "返回或关闭"; onClicked: root.back() }
            }

            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.withAlpha(Theme.muted, 0.25) }

            Loader {
                id: ai
                active: root.visible && root.asking
                visible: active
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0
                sourceComponent: AskPane {
                    question: root.query.text
                    onEditingRequested: input.forceActiveFocus()
                }
            }

            RowLayout {
                visible: !!root.pending
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: "确认执行「" + (root.pending?.title ?? "") + "」？"
                    color: Theme.fg
                    textFormat: Text.PlainText
                    font.family: Theme.font
                    font.pixelSize: Theme.fontSize + 1
                    elide: Text.ElideRight
                }
                OmniButton { text: "取消"; onClicked: root.back() }
                OmniButton { text: "确认执行"; primary: true; onClicked: root.confirm() }
            }

            ListView {
                id: list
                visible: !root.asking && !root.pending && count > 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0
                implicitHeight: Math.min(375, contentHeight)
                model: root.results
                currentIndex: root.selected
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                ScrollBar.vertical: ScrollBar {}
                delegate: Column {
                    id: row
                    required property var modelData
                    required property int index
                    width: list.width - 10
                    Text {
                        visible: row.index === 0 || root.results[row.index - 1]?.kind !== row.modelData.kind
                        height: 29
                        leftPadding: 10
                        verticalAlignment: Text.AlignVCenter
                        text: root.headings[row.modelData.kind]
                        color: Theme.muted
                        font.family: Theme.font
                        font.pixelSize: Theme.fontSize
                    }
                    Rectangle {
                        width: parent.width
                        height: Math.max(42, Theme.buttonHeight + 10)
                        radius: Theme.buttonRadius
                        color: Theme.withAlpha(Theme.accent, root.selected === row.index ? 0.16 : hit.containsMouse ? 0.08 : 0)
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            spacing: 10
                            Item {
                                implicitWidth: 24
                                implicitHeight: 24
                                Image {
                                    id: icon
                                    anchors.fill: parent
                                    sourceSize: Qt.size(24, 24)
                                    asynchronous: true
                                    source: row.modelData.icon ? Quickshell.iconPath(row.modelData.icon, true) : ""
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: icon.status !== Image.Ready
                                    text: ({window: "@", app: "◇", command: "›", math: "="})[row.modelData.kind]
                                    color: Theme.accent
                                    font.pixelSize: 18
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: row.modelData.title
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                color: Theme.fg
                                font.family: Theme.font
                                font.pixelSize: Theme.fontSize + 1
                                font.bold: root.selected === row.index
                            }
                            Text {
                                Layout.maximumWidth: row.width * 0.41
                                text: row.modelData.detail
                                textFormat: Text.PlainText
                                elide: Text.ElideMiddle
                                color: Theme.muted
                                font.family: Theme.font
                                font.pixelSize: Theme.fontSize
                            }
                            Text { text: "↵"; color: Theme.accent; opacity: root.selected === row.index ? 1 : 0 }
                        }
                        MouseArea {
                            id: hit
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.accept(row.modelData)
                        }
                    }
                }
            }

            Text {
                visible: !root.asking && list.count === 0
                Layout.fillWidth: true
                text: root.query.mode === "math" ? "请输入有效算式，例如 =128 * 64" : "没有匹配项。输入 ? 可切换到 AI 问答。"
                color: Theme.muted
                wrapMode: Text.Wrap
                font.family: Theme.font
                font.pixelSize: Theme.fontSize
            }
            Flow {
                Layout.fillWidth: true
                visible: !root.asking && !root.pending
                spacing: Theme.itemGap
                Repeater {
                    model: [["@", "窗口", "window"], [">", "命令", "command"], ["=", "计算", "math"], ["?", "问答", "ask"]]
                    delegate: OmniButton {
                        required property var modelData
                        text: modelData[0] + " " + modelData[1]
                        primary: modelData[2] === root.query.mode
                        onClicked: {
                            input.text = (primary ? "" : modelData[0]) + root.query.text;
                            input.forceActiveFocus();
                            input.cursorPosition = input.length;
                        }
                    }
                }
                Text {
                    visible: panel.width > 600
                    height: Theme.buttonHeight
                    verticalAlignment: Text.AlignVCenter
                    text: "   ↑↓ / Ctrl J K 选择    Tab 切组"
                    font.family: Theme.font
                    font.pixelSize: Theme.fontSize
                    color: Theme.muted
                }
            }
        }
    }
}
