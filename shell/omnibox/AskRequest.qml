import QtQuick
import Quickshell
import Quickshell.Io
import "AskProtocol.js" as Protocol

// One short-lived connection per question. Mark the phase before any write or
// disconnect since Quickshell may emit an error synchronously.
QtObject {
    id: root
    required property string program
    required property var plan
    readonly property string runtime: Quickshell.env("XDG_RUNTIME_DIR") || ""
    property string phase: "idle"
    signal chunk(string text)
    signal completed(string problem)

    function start(): void {
        phase = "connecting";
        if (!runtime.startsWith("/")) {
            receive(null);
            return;
        }
        handshake.start();
        client.connected = true;
    }

    function cancel(): void {
        phase = "finished";
        handshake.stop();
        if (client.connected) client.connected = false;
        if (cli.running) cli.running = false;
    }

    function finish(problem: string): void {
        cancel();
        completed(problem);
    }

    function receive(message): void {
        const action = Protocol.next(phase, message, Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE") || "",
                                     Quickshell.env("WAYLAND_DISPLAY") || "");
        switch (action) {
        case "cli":
            phase = "cli";
            handshake.stop();
            if (client.connected) client.connected = false;
            cli.running = true;
            break;
        case "submit":
            phase = "submitted";
            handshake.stop();
            client.write(JSON.stringify(plan.payload) + "\n");
            client.flush();
            break;
        case "chunk":
            phase = "streaming";
            chunk(message.text);
            break;
        case "error": finish(message.error || "请求失败"); break;
        case "done": finish(""); break;
        case "interrupted": finish("问答连接中断，请手动重试"); break;
        }
    }

    readonly property Timer handshake: Timer {
        interval: 500
        onTriggered: if (root.phase === "connecting" || root.phase === "hello") root.receive(null)
    }

    readonly property Socket client: Socket {
        path: root.runtime + "/omhd-v1.sock"
        onConnectionStateChanged: {
            if (!connected) Qt.callLater(root.receive, null);
            else if (root.phase === "connecting") {
                root.phase = "hello";
                write('{"method":"hello"}\n');
                flush();
            }
        }
        // Quickshell tears its socket down after the error signal. Re-entering
        // that teardown here can crash the shell on a peer-initiated close.
        onError: Qt.callLater(root.receive, null)
        parser: SplitParser {
            onRead: line => {
                let message;
                try { message = JSON.parse(line); }
                catch (_) { message = null; }
                root.receive(message);
            }
        }
    }

    readonly property Process cli: Process {
        command: [root.program, ...root.plan.args]
        stdinEnabled: true
        onStarted: {
            write(root.plan.payload.prompt + "\n");
            stdinEnabled = false;
        }
        stdout: SplitParser {
            onRead: line => {
                if (root.phase !== "cli" || !line) return;
                try {
                    const message = JSON.parse(line);
                    if (typeof message.text !== "string") throw new Error();
                    root.chunk(message.text);
                } catch (_) {
                    root.finish("回答格式有误");
                }
            }
        }
        stderr: StdioCollector { id: errorOutput }
        onExited: (code, status) => {
            if (root.phase === "cli")
                root.finish(code || status ? errorOutput.text.trim() || "请求失败，请稍后重试" : "");
        }
    }
}
