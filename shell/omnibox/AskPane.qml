import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import "../services"
import "Search.js" as Search

ColumnLayout {
    id: root
    required property string question
    signal editingRequested()
    spacing: Theme.sectionGap

    property var providers: []
    property int chosen: -1
    property string contextProvider: ""
    property bool manuallyChosen: false
    readonly property var provider: providers[chosen] ?? null
    readonly property var scopes: [windows.checked && "windows", clipboard.checked && "clipboard",
                                   selection.checked && "selection"].filter(Boolean)
    readonly property string scopeText: [windows.checked && "窗口信息", clipboard.checked && "剪贴板",
                                         selection.checked && "选区"].filter(Boolean).join("、")
    property bool confirming: false
    property var request: null
    readonly property bool busy: !!request
    property string answer: ""
    property string problem: ""
    property string previous: ""
    property string destination: ""

    onQuestionChanged: confirming = false
    onProviderChanged: confirming = false
    onScopesChanged: {
        confirming = false;
        if (!scopes.length || manuallyChosen) return;
        const preferred = providers.findIndex(p => p.name === contextProvider);
        const local = providers.findIndex(p => p.local);
        if (preferred >= 0) chosen = preferred;
        else if (!provider?.local && local >= 0) chosen = local;
    }

    function submit(confirmed: bool): void {
        if (!question || !provider || busy) return;
        const args = Search.askArgs(provider, scopes, confirmed && confirming);
        if (!args.length) {
            confirming = true;
            return;
        }
        confirming = false;
        previous = question;
        answer = "";
        problem = "";
        destination = provider.name + " · " + (scopeText || "仅问题");
        request = worker.createObject(root, {command: [Omh.omh, ...args], prompt: question});
        windows.checked = clipboard.checked = selection.checked = false;
        response.follow = true;
        request.running = true;
        editingRequested();
    }

    function stop(): void {
        const pending = request;
        if (!pending) return;
        request = null;
        pending.running = false;
        pending.destroy();
        problem = "已停止";
    }
    Component.onDestruction: stop()

    Process {
        id: info
        running: true
        command: [Omh.omh, "ai-info"]
        stdout: StdioCollector { id: configuration }
        onExited: (code, status) => {
            try {
                const data = JSON.parse(configuration.text);
                if (code || status || !Array.isArray(data.providers)) throw new Error();
                root.providers = data.providers;
                root.contextProvider = data.context_provider || "";
                root.chosen = data.providers.findIndex(p => p.name === data.default_provider);
            } catch (_) {
                root.problem = "无法读取 AI 配置";
            }
        }
    }

    // Each request owns its streams. A cancelled process can never update the next reply.
    Component {
        id: worker
        Process {
            id: task
            required property string prompt
            stdinEnabled: true
            onStarted: {
                write(prompt.replace(/[\r\n]+/g, " ") + "\n");
                stdinEnabled = false;
            }
            stdout: SplitParser {
                onRead: line => {
                    if (root.request !== task || !line) return;
                    try {
                        const chunk = JSON.parse(line);
                        if (typeof chunk.text !== "string") throw new Error();
                        root.answer += chunk.text;
                    } catch (_) {
                        root.problem = "回答格式有误";
                    }
                }
            }
            stderr: StdioCollector { id: errorOutput }
            onExited: (code, status) => {
                if (root.request !== task) return;
                if (code || status) root.problem = errorOutput.text.trim() || "请求失败，请稍后重试";
                else if (!root.answer && !root.problem) root.problem = "未收到回答";
                root.request = null;
                task.destroy();
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: width < 520 ? 3 : 4
        columnSpacing: Theme.itemGap
        rowSpacing: Theme.itemGap
        OmniButton {
            Layout.columnSpan: root.width < 520 ? 3 : 1
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            text: root.provider ? (root.provider.local ? "本地" : "远程") + " · " + root.provider.name +
                                  " / " + root.provider.model + (root.providers.length > 1 ? "   ↻" : "")
                               : info.running ? "读取配置…" : root.providers.length ? "选择提供商" : "未配置模型"
            Accessible.name: "切换提供商，当前" + text
            enabled: !root.busy && root.providers.length > (root.provider ? 1 : 0)
            opacity: root.provider || enabled ? 1 : 0.65
            onClicked: {
                root.manuallyChosen = true;
                root.chosen = (root.chosen + 1) % root.providers.length;
                root.editingRequested();
            }
        }
        OmniButton {
            id: windows
            text: checked ? "✓ 窗口信息" : "窗口信息"
            enabled: !root.busy && !!root.provider
            checkable: true
        }
        OmniButton {
            id: clipboard
            text: checked ? "✓ 剪贴板" : "剪贴板"
            enabled: !root.busy && !!root.provider
            checkable: true
        }
        OmniButton {
            id: selection
            text: checked ? "✓ 选区" : "选区"
            enabled: !root.busy && !!root.provider
            checkable: true
        }
    }

    Text {
        Layout.fillWidth: true
        text: root.confirming ? "将把" + root.scopeText + "发送到远程服务 " + root.provider.name + "。请单独确认。"
              : root.busy ? (root.answer ? "正在回答 · " : "正在等待回答 · ") + root.destination
              : !root.provider && root.providers.length ? "默认提供商不可用，请先选择提供商"
              : !root.provider ? (info.running ? "正在读取提供商…" : "请在 ohmyhypr 的 config.toml 中配置 AI 提供商")
              : /选中|选区/.test(root.question) && !selection.checked ? "如需处理选中文字，请先勾选「选区」。"
              : root.scopeText ? "仅本次附带" + root.scopeText + "，发送后自动取消勾选"
              : "仅发送问题，默认不附带桌面内容"
        textFormat: Text.PlainText
        color: root.confirming ? Theme.urgent : Theme.muted
        wrapMode: Text.Wrap
        font.family: Theme.font
        font.pixelSize: Theme.fontSize
    }

    Flickable {
        id: response
        visible: !!root.answer
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 0
        implicitHeight: Math.min(340, contentHeight)
        contentWidth: width
        contentHeight: reply.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        property bool follow: true
        onContentYChanged: if (moving || scrollbar.pressed) follow = atYEnd
        onContentHeightChanged: if (follow) contentY = Math.max(0, contentHeight - height)
        ScrollBar.vertical: ScrollBar { id: scrollbar }
        TextEdit {
            id: reply
            width: response.width - 12
            readOnly: true
            selectByMouse: true
            textFormat: TextEdit.PlainText
            text: root.answer
            color: Theme.fg
            wrapMode: TextEdit.Wrap
            font.family: Theme.font
            font.pixelSize: Theme.fontSize + 1
            selectionColor: Theme.accent
            selectedTextColor: Theme.bgSolid
        }
    }

    Text {
        visible: !!root.problem
        Layout.fillWidth: true
        text: root.problem
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        maximumLineCount: 3
        elide: Text.ElideRight
        color: Theme.urgent
        font.family: Theme.font
        font.pixelSize: Theme.fontSize
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.itemGap
        Text {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            text: root.destination ? "上次请求 · " + root.destination : "问答模式不会执行命令"
            visible: !root.busy
            color: Theme.muted
            textFormat: Text.PlainText
            elide: Text.ElideRight
            font.family: Theme.font
            font.pixelSize: Theme.fontSize
        }
        Item { Layout.fillWidth: true; visible: root.busy }
        OmniButton {
            visible: !!root.answer
            text: "复制回答"
            onClicked: Quickshell.clipboardText = root.answer
        }
        OmniButton {
            visible: root.confirming
            text: "取消"
            onClicked: root.confirming = false
        }
        OmniButton {
            visible: root.busy
            text: "停止"
            onClicked: root.stop()
        }
        OmniButton {
            visible: !root.busy
            primary: true
            enabled: !!root.question && !!root.provider
            text: root.confirming ? "确认发送到远程" : root.previous === root.question && root.previous ? "重新提问" : "发送"
            onClicked: root.submit(root.confirming)
        }
    }
}
