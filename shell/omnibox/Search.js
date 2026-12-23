.pragma library
.import "Calculator.js" as Calculator

const commands = [
    ["theme", "桌面外观", "主题、配色与动画", "theme style"],
    ["wallpaper", "选择壁纸", "预览并设置当前屏幕的壁纸", "wallpaper"],
    ["shortcuts", "快捷键速查", "查看当前可用的按键绑定", "shortcuts"],
    ["bar", "显示或隐藏状态栏", "切换所有屏幕的状态栏", "bar"],
    ["terminal", "启动终端", "打开默认终端", "terminal"],
    ["files", "文件管理器", "打开默认文件管理器", "files"],
    ["browser", "浏览器", "打开默认浏览器", "browser"]
].map(c => entry("command", c[1], c[2], c[3], c[0], ""));

function parse(value) {
    const text = value.trim();
    const modes = {"@": "window", "＠": "window", ">": "command", "＞": "command",
                   "=": "math", "＝": "math", "?": "ask", "？": "ask"};
    const mode = modes[text.charAt(0)];
    return {mode: mode || "all", text: mode ? text.slice(1).trim() : text};
}

function entry(kind, title, detail, aliases, target, icon) {
    const label = title.toLowerCase();
    return {kind, title, detail, target, icon, label,
            terms: [label, detail, aliases].join(" ").toLowerCase()};
}

function apps(entries) {
    return entries.filter(app => !app.noDisplay && app.name).map(app =>
        entry("app", app.name, app.genericName || app.id,
              [app.id, app.startupClass, ...app.keywords].join(" "), app, app.icon));
}

function windows(toplevels) {
    return toplevels.filter(w => w.wayland).map(w => {
        const app = w.wayland.appId || w.lastIpcObject?.class || "";
        const workspace = w.workspace?.name || w.workspace?.id;
        return entry("window", w.title || app || "未命名窗口",
                     (workspace ? "工作区 " + workspace + "   " : "") + app, "", w, "");
    });
}

// Keep related items together, placing the best matching group first.
function results(query, applications, openWindows) {
    if (query.mode === "ask") return [];
    if (query.mode === "math") {
        const value = Calculator.calculate(query.text);
        return value ? [entry("math", value, "回车复制", "", value, "")] : [];
    }
    const text = query.text.toLowerCase();
    const words = text.split(/\s+/);
    function score(item) {
        if (!text) return 0;
        if (item.label === text) return 0;
        if (item.label.startsWith(text)) return 1;
        if (item.label.includes(text)) return 2;
        return 3;
    }
    const groups = [];
    for (const group of [applications, openWindows, commands]) {
        if (!group.length || (query.mode !== "all" && group[0].kind !== query.mode)) continue;
        const matches = group.filter(item => words.every(word => item.terms.includes(word)));
        if (!matches.length) continue;
        if (text) matches.sort((a, b) => score(a) - score(b));
        groups.push(matches);
    }
    groups.sort((a, b) => score(a[0]) - score(b[0]));
    return [].concat(...groups);
}

function move(items, index, step, group) {
    const count = items.length;
    if (!count) return -1;
    const next = i => (i + step + count) % count;
    let i = next(index);
    if (!group) return i;
    while (i !== index && items[i].kind === items[index].kind) i = next(i);
    while (i > 0 && items[i - 1].kind === items[i].kind) --i;
    return i;
}

// A prompt is only transmitted in ask mode. Never inherit context from CLI defaults.
function askArgs(provider, scopes, confirmed) {
    if (!provider?.name || (!provider.local && scopes.length && !confirmed)) return [];
    const args = ["ask", "--stdin", "--jsonl", "--no-context", "--provider", provider.name];
    for (const scope of scopes) {
        if (!["windows", "clipboard", "selection"].includes(scope)) return [];
        args.push("--" + scope);
    }
    if (scopes.length && !provider.local) args.push("--allow-remote-context");
    return args;
}
