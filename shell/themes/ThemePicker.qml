import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "../services"
import "../components"
import "../services/Navigation.js" as Nav

PanelWindow {
    id: root
    visible: Omh.themePickerOpen
    anchors { top: true; bottom: true; left: true; right: true }
    color: Theme.withAlpha(Theme.bgSolid, 0.40)
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "omh-themes"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

    property var themes: []
    property int selected: -1
    property int tab: 0
    property int row: 0
    property bool full: false
    property var edits: ({})
    property string problem: ""
    readonly property var selectedStyle: themes[selected] ?? null
    readonly property var options: tab === 1 ? [
        ["明暗", "mode", [["跟随亮度", "auto"], ["深色", "dark"], ["浅色", "light"]]],
        ["饱和度", "saturation", [["灰阶", 0], ["柔和", 65], ["原色", 100], ["鲜明", 140]]],
        ["对比度", "contrast", [["标准", 100], ["增强", 130], ["高", 160]]],
        ["强调色", "accent", [["壁纸主色", "auto"], ["壁纸辅色", "alternate"]]]
    ] : [
        ["窗口", "animation", [["流畅", "smooth"], ["快速", "snappy"], ["关闭动效", "none"]]],
        ["工作区", "workspace", [["跟随窗口", "inherit"], ["滑动", "smooth"], ["滑动淡化", "snappy"], ["关闭", "none"]]],
        ["界面时长", "duration", [["关闭", 0], ["50%", 50], ["100%", 100], ["150%", 150]]]
    ]
    readonly property bool changed: selected >= 0 || Object.keys(edits).length > 0

    function value(key: string): var {
        const data = preview.candidate ?? Theme.savedData;
        const defaults = { mode: data.meta?.dark === false ? "light" : "dark", saturation: 100,
            contrast: 100, accent: "auto", animation: data.effects?.animation ?? "smooth",
            workspace: data.effects?.workspace ?? "inherit", duration: data.motion?.percent ?? 100 };
        return edits[key] ?? data.color_preferences?.[key] ?? defaults[key];
    }
    function command(action: string): var {
        const args = ["theme", action];
        if (selectedStyle) args.push(selectedStyle.id);
        if (full) args.push("--full");
        for (const key of Object.keys(edits)) args.push("--" + key, String(edits[key]));
        return args;
    }
    function refresh(): void {
        problem = selectedStyle?.error ? "风格配置无效" : "";
        preview.request(changed && !problem ? command("preview") : []);
    }
    function select(index: int): void {
        if (!visible || preview.saving || !themes[index] || index === selected) return;
        selected = index;
        full = false;
        refresh();
    }
    function edit(key: string, setting): void {
        if (preview.saving) return;
        edits = Object.assign({}, edits, { [key]: setting });

        refresh();
    }
    function reset(): void {
        selected = -1;
        full = false;
        edits = ({});
        refresh();
    }
    function closePicker(): void { if (!preview.saving) Omh.themePickerOpen = false; }
    function apply(): void { if (save.enabled) preview.save(command("apply")); }

    onVisibleChanged: {
        tab = 0;
        row = 0;
        preview.comparing = false;
        themes = [];
        reset();
        if (visible) {
            list.running = true;
            keys.forceActiveFocus();
        }
    }
    onTabChanged: row = 0
    AppearanceRequest {
        id: preview
        active: root.visible
        onSaved: Omh.themePickerOpen = false
        onCandidateChanged: if (candidate && root.tab === 2) Qt.callLater(() => transition.restart())
    }
    Process {
        id: list
        command: [Omh.omh, "theme", "list", "--json"]
        stdout: StdioCollector {
            onStreamFinished: {
                if (!root.visible) return;
                try { root.themes = JSON.parse(text); }
                catch (_) { root.problem = "无法读取风格列表"; }
            }
        }
    }

    Item {
        id: keys
        focus: true
        Keys.onEscapePressed: root.closePicker()
        Keys.onReturnPressed: root.apply()
        Keys.onEnterPressed: root.apply()
        Keys.onPressed: event => {
            if (event.modifiers !== Qt.NoModifier || preview.saving) return;
            const d = Nav.direction(event);
            const step = d === "left" || d === "up" ? -1 : 1;
            if (event.key === Qt.Key_Space) preview.comparing = true;
            else if (event.key >= Qt.Key_1 && event.key <= Qt.Key_3) root.tab = event.key - Qt.Key_1;
            else if (!d) return;
            else if (root.tab === 0) {
                const n = root.themes.length;
                if (!n) return;
                const current = root.themes.findIndex(t => t.current);
                const start = root.selected >= 0 ? root.selected : current >= 0 ? current : step < 0 ? 0 : -1;
                root.select((start + n + step) % n);
            } else if (d === "up" || d === "down") {
                root.row = (root.row + root.options.length + step) % root.options.length;
            } else {
                const [, key, choices] = root.options[root.row];
                const i = choices.findIndex(c => c[1] === root.value(key));
                root.edit(key, choices[(Math.max(i, 0) + choices.length + step) % choices.length][1]);
            }
            event.accepted = true;
        }
        Keys.onReleased: event => {
            if (event.key === Qt.Key_Space && !event.isAutoRepeat) preview.comparing = false;
        }
    }

    MouseArea { anchors.fill: parent; onClicked: root.closePicker() }
    Rectangle {
        id: panel
        anchors.centerIn: parent
        width: Math.max(1, Math.min(root.width - 24, 790))
        height: Math.max(1, Math.min(root.height - 24, 448))
        color: Theme.bgSolid
        clip: true
        radius: Theme.radius
        border.color: Theme.accent
        MouseArea { anchors.fill: parent }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 12
            enabled: !preview.saving
            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: preview.comparing ? "当前外观" : preview.candidate ? "预览 · " + Theme.name : "桌面外观"
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: Theme.fg
                    font.family: Theme.font
                    font.pixelSize: 20
                    font.bold: true
                }
                Repeater {
                    model: ["bg", "surface", "fg", "accent", "accent_alt"]
                    delegate: Rectangle {
                        required property string modelData
                        width: 18; height: 18; radius: 9
                        color: Theme.palette[modelData] ?? Theme.fg
                        border.color: Theme.muted
                    }
                }
            }
            RowLayout {
                Repeater {
                    model: ["1  风格", "2  配色", "3  动画"]
                    delegate: StyleChoice {
                        required property int index
                        required property string modelData
                        text: modelData
                        chosen: root.tab === index
                        onClicked: root.tab = index
                    }
                }
            }
            ListView {
                id: cards
                visible: root.tab === 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                orientation: ListView.Horizontal
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                spacing: 12
                model: root.themes
                currentIndex: root.selected
                highlightMoveDuration: 0
                ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Rectangle {
                    id: card
                    required property var modelData
                    required property int index
                    readonly property var shape: modelData.shape ?? ({})
                    readonly property bool chosen: index === root.selected
                    width: Math.max(1, (cards.width - (cards.width >= 690 ? 24 : cards.width >= 460 ? 12 : 0))
                        / (cards.width >= 690 ? 3 : cards.width >= 460 ? 2 : 1))
                    height: Math.max(1, cards.height - 12)
                    radius: Math.min(18, modelData.radius ?? 8)
                    color: Theme.surface
                    border.width: chosen ? 2 : 1
                    border.color: chosen ? Theme.accent : Theme.withAlpha(Theme.fg, 0.16)
                    clip: true
                    Rectangle {
                        id: sample
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 9 }
                        height: Math.max(0, parent.height - 73)
                        visible: height > 0
                        color: Theme.bgSolid
                        clip: true
                        Image {
                            anchors.fill: parent
                            source: card.modelData.wallpaper ? "file://" + card.modelData.wallpaper.split("/").map(encodeURIComponent).join("/") : ""
                            fillMode: Image.PreserveAspectCrop
                            sourceSize: Qt.size(460, 260)
                            asynchronous: true
                        }
                        Rectangle {
                            readonly property int inset: card.shape.bar === "floating" ? 6 : 0
                            x: inset
                            y: card.shape.bar_position === "bottom" ? parent.height - height - inset : inset
                            width: parent.width - 2 * inset
                            height: (card.shape.bar_height ?? 34) * 0.4
                            radius: inset
                            color: Theme.bgSolid
                            Row {
                                x: 5; spacing: 3; anchors.verticalCenter: parent.verticalCenter
                                Repeater {
                                    model: 4
                                    Rectangle { width: 5; height: 5; radius: 3; color: Theme.accent }
                                }
                            }
                        }
                        Row {
                            readonly property int gap: card.shape.gaps_out ?? 8
                            anchors.centerIn: parent
                            spacing: gap / 2
                            Repeater {
                                model: 2
                                Rectangle {
                                    width: Math.max(1, (sample.width - 2.5 * parent.gap) / 2)
                                    height: Math.max(1, sample.height - 48)
                                    radius: (card.shape.radius ?? 8) * 0.62
                                    border.width: card.shape.border ?? 1
                                    border.color: Theme.accent
                                    color: Theme.withAlpha(Theme.bgSolid, card.modelData.effects?.panel_opacity ?? 0.9)
                                    Column {
                                        anchors.centerIn: parent
                                        spacing: 6
                                        Repeater {
                                            model: 3
                                            Rectangle {
                                                required property int index
                                                width: 46 - 8 * index; height: 3; radius: 2
                                                color: index ? Theme.muted : Theme.accentAlt
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    Column {
                        x: 12; y: sample.height + 15; width: parent.width - 24; spacing: 3
                        Text {
                            width: parent.width
                            text: (card.modelData.current ? "● " : "") + (card.modelData.name ?? card.modelData.id)
                            textFormat: Text.PlainText
                            color: Theme.fg; font.family: Theme.font; font.pixelSize: 15; font.bold: true
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: card.modelData.error ? "配置无效" : "圆角 " + card.shape.radius + " · 间距 " + card.shape.gaps_out
                                + (card.shape.bar === "floating" ? " · 悬浮" : " · 贴边")
                            color: Theme.muted; font.family: Theme.font; font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        onPositionChanged: root.select(card.index)
                        onClicked: root.select(card.index)
                        onWheel: event => {
                            const delta = event.angleDelta.y || event.angleDelta.x;
                            cards.contentX = Math.max(0, Math.min(cards.contentWidth - cards.width, cards.contentX - delta));
                        }
                    }
                }
            }
            Flickable {
                visible: root.tab !== 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: Math.max(width, rows.implicitWidth)
                contentHeight: rows.implicitHeight
                clip: true
                Column {
                    id: rows
                    spacing: 9
                    Repeater {
                        model: root.options
                        delegate: Row {
                            id: line
                            required property int index
                            required property var modelData
                            spacing: 10
                            Text {
                                width: 94
                                anchors.verticalCenter: parent.verticalCenter
                                text: (root.row === line.index ? "›  " : "   ") + line.modelData[0]
                                color: root.row === line.index ? Theme.accent : Theme.fg
                                font.family: Theme.font; font.pixelSize: Theme.fontSize
                            }
                            Repeater {
                                model: line.modelData[2]
                                delegate: StyleChoice {
                                    required property var modelData
                                    chosen: root.value(line.modelData[1]) === modelData[1]
                                    text: modelData[0]
                                    onClicked: {
                                        root.row = line.index;
                                        root.edit(line.modelData[1], modelData[1]);
                                    }
                                }
                            }
                        }
                    }
                }
            }
            PanelStatus {
                Layout.fillWidth: true
                design: Theme
                loading: list.running || preview.loading || preview.saving
                loadingText: preview.saving ? (preview.needsSync ? "正在同步…" : "正在保存…") : "正在预览…"
                errorText: root.problem || preview.error
                detail: preview.candidate?.warning ? "默认壁纸不可用，完整预设将使用备用色板"
                    : root.full ? "完整预设会替换所有屏幕的壁纸和配色"
                    : root.tab === 1 ? "配色取自最近设置的壁纸，所有屏幕共用"
                    : root.tab === 2 ? "窗口和工作区动画在应用后生效，界面过渡可实时预览"
                    : root.selectedStyle?.description || "切换风格保留壁纸和配色"
            }
            RowLayout {
                Layout.fillWidth: true
                StyleChoice {
                    visible: (root.tab === 0 || root.full) && !!root.selectedStyle
                    text: "完整预设"
                    chosen: root.full
                    onClicked: {
                        root.full = !root.full;
                        root.edits = ({});
                        root.refresh();
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: preview.needsSync ? "Enter 重试同步 · Esc 关闭" : "方向键选择 · 空格对比 · Enter 应用 · Esc 取消"
                    color: Theme.muted; font.family: Theme.font; font.pixelSize: 12
                    elide: Text.ElideRight
                }
                StyleChoice { text: "撤销预览"; enabled: root.changed; onClicked: root.reset() }
                StyleChoice {
                    id: save
                    text: preview.needsSync ? "重试同步" : "应用"
                    chosen: true
                    enabled: !preview.comparing && !preview.loading && !root.problem && (preview.needsSync || !!preview.candidate)
                    onClicked: root.apply()
                }
            }
        }
        Rectangle {
            id: example
            visible: root.tab > 0 && panel.width >= 716 && panel.height >= 415
            anchors.right: parent.right
            anchors.rightMargin: 24
            anchors.verticalCenter: parent.verticalCenter
            width: 222
            height: 152
            color: Theme.surface
            radius: Theme.radius
            border.color: Theme.withAlpha(Theme.accent, 0.5)
            clip: true
            Column {
                anchors.centerIn: parent
                spacing: 10
                Text {
                    text: root.tab === 1 ? "壁纸取色" : "界面动效"
                    color: Theme.fg
                    font.family: Theme.font
                    font.pixelSize: 16
                    font.bold: true
                }
                Repeater {
                    model: root.tab === 1 ? ["accent", "accent_alt", "muted"] : []
                    delegate: Row {
                        required property string modelData
                        spacing: 10
                        Rectangle { width: 24; height: 16; radius: 4; color: Theme.palette[modelData] ?? Theme.accent }
                        Text {
                            text: (Theme.palette[modelData] ?? "").toUpperCase()
                            font.family: Theme.monoFont
                            font.pixelSize: 12
                            color: Theme.fg
                        }
                    }
                }
                StyleChoice {
                    visible: root.tab === 2
                    text: "重播过渡"
                    onClicked: transition.restart()
                }
            }
            ParallelAnimation {
                id: transition
                NumberAnimation {
                    target: example; property: "scale"
                    from: 0.82; to: 1; duration: Theme.duration(360); easing.type: Easing.OutCubic
                }
                NumberAnimation {
                    target: example; property: "opacity"
                    from: 0.1; to: 1; duration: Theme.duration(300)
                }
            }
        }
    }
}
