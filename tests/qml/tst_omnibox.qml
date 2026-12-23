import QtQuick
import QtTest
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
        const remote = {name: "r", local: false};
        const local = {name: "l", local: true};
        compare(Search.askArgs(null, [], false), []);
        compare(Search.askArgs(remote, [], false), ["ask", "--stdin", "--jsonl", "--no-context", "--provider", "r"]);
        compare(Search.askArgs(remote, ["clipboard"], false), []);
        verify(Search.askArgs(remote, ["selection"], true).includes("--allow-remote-context"));
        const args = Search.askArgs(local, ["windows"], false);
        verify(args.includes("--windows"));
        verify(!args.includes("--clipboard"));
        verify(!args.includes("--allow-remote-context"));
        compare(Search.askArgs(local, ["bogus"], false), []);
    }
}
