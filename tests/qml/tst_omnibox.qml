import QtQuick
import QtTest
import "../../shell/omnibox/AskProtocol.js" as Protocol
import "../../shell/omnibox/Search.js" as Search
import "../../shell/omnibox/Calculator.js" as Calculator

TestCase {
    name: "Omnibox"

    function test_localSearch() {
        const apps = Search.apps([
            {name: "Code", id: "code", keywords: ["编程"]},
            {name: "Code writer", id: "editor", keywords: []},
            {name: "Hidden", noDisplay: true}
        ]);
        const windows = Search.windows([
            {wayland: {appId: "code"}, title: "代码", workspace: {id: 3}},
            {wayland: null, title: "Closed"}
        ]);
        function find(text) { return Search.results(Search.parse(text), apps, windows); }
        compare(find("编程")[0].title, "Code");
        compare(find("hidden").length, 0);
        compare(find("@CODE")[0].title, "代码");
        compare(find("代码")[0].kind, "window");
        compare(find("code writer")[0].title, "Code writer");
        compare(find(">壁纸")[0].target, "wallpaper");
        compare(find("＞主题")[0].target, "theme");
        compare(find(">rm -rf").length, 0);
        compare(find("没有匹配项").length, 0);
        compare(Search.parse("？翻译选中的内容").mode, "ask");
        compare(find("?code").length, 0);
        compare(find("=128*64")[0].title, "8192");
        const rows = find("code");
        compare(Search.move(rows, 0, 1, true), 2);
        compare(Search.move(rows, 2, -1, true), 0);
        compare(Search.move(rows, 0, -1, false), 2);
        compare(Search.move([], 0, 1, true), -1);
    }

    function test_calculator() {
        compare(Calculator.calculate("0.1 + .2"), "0.3");
        compare(Calculator.calculate("-2^2 + 2 × (12 / 3)"), "4");
        compare(Calculator.calculate("2^3^2"), "512");
        compare(Calculator.calculate("2^-2"), "0.25");
        compare(Calculator.calculate("1e2 % 3"), "1");
        compare(Calculator.calculate("0"), "0");
        for (const invalid of ["", " ", "2*(", "1 / 0", "1 2", "1e999", "2^99999", "1+1;quit()", "Math.random()", "0".repeat(257)])
            compare(Calculator.calculate(invalid), "");
    }

    function test_contextConsent() {
        const remote = {name: "r", local: false, api_key: "never transmit"};
        const local = {name: "l", local: true};
        compare(Protocol.plan(null, [], false, "x"), null);
        const basic = Protocol.plan(remote, [], false, "x");
        compare(basic.args, ["ask", "--stdin", "--jsonl", "--no-context", "--provider", "r"]);
        compare(basic.payload, {method: "ask", prompt: "x", provider: "r", scopes: [], allow_remote_context: false});
        compare(Protocol.plan(remote, ["clipboard"], false, "x"), null);
        const scopes = ["selection"];
        const confirmed = Protocol.plan(remote, scopes, true, "a\nb");
        scopes.pop();
        compare(confirmed.payload, {method: "ask", prompt: "a b", provider: "r",
                                    scopes: ["selection"], allow_remote_context: true});
        verify(confirmed.args.includes("--allow-remote-context"));
        const args = Protocol.plan(local, ["windows"], false, "x").args;
        verify(args.includes("--windows"));
        verify(!args.includes("--clipboard"));
        verify(!args.includes("--allow-remote-context"));
        compare(Protocol.plan(local, ["bogus"], false, "x"), null);
    }

    function test_fallback() {
        const ready = {ready: true, session: "instance", display: "display"};
        compare(Protocol.next("connecting", null), "cli");
        compare(Protocol.next("hello", null), "cli");
        compare(Protocol.next("hello", ready, "other", "display"), "cli");
        compare(Protocol.next("hello", ready, "instance", "other"), "cli");
        compare(Protocol.next("hello", ready, "instance", "display"), "submit");
        compare(Protocol.next("hello", {ready: true, session: "", display: ""}, "", ""), "submit");
        compare(Protocol.next("hello", {ready: true}, "", ""), "cli");
        compare(Protocol.next("submitted", {direct: true}), "cli");
        compare(Protocol.next("submitted", {direct: true, error: "mock"}), "error");
        compare(Protocol.next("submitted", null), "interrupted");
        compare(Protocol.next("submitted", {text: "a"}), "chunk");
        compare(Protocol.next("streaming", {direct: true}), "interrupted");
        compare(Protocol.next("streaming", null), "interrupted");
        compare(Protocol.next("streaming", {error: "mock"}), "error");
        compare(Protocol.next("streaming", {done: true}), "done");
        compare(Protocol.next("cli", {direct: true}), "ignore");
        compare(Protocol.next("finished", null), "ignore");
    }
}
