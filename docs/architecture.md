# 架构

```
┌──────────────────────────────── Human ────────────────────────────────┐
│  keys · voice · mouse · selection                                     │
└───────────────┬───────────────────────────────────────▲───────────────┘
                │ binds (hl.bind)                       │ panels · toasts · bar
┌───────────────▼──────────────┐   global shortcuts   ┌─┴───────────────────────┐
│ Compositor  hypr/  (Lua)     │ ───────────────────▶ │ Shell  shell/ (QML)     │
│ env · look · input · binds   │  ohmyhypr:<name>     │ bar · omnibox · sidebar │
│ rules · ai · autostart       │                      │ screen-ask · approvals  │
│ hl.on(events) ──┐            │ ◀─── hyprctl ─────── │ Omh.dispatch(lua expr)  │
└─────────────────┼────────────┘    dispatch (Lua)    └─────────┬───────────────┘
                  │ events                                      │ omh CLI / socket (M1)
┌─────────────────▼─────────────────────────────────────────────▼───────────────┐
│ Brain  brain/  (Python, `omh` / omhd)                                         │
│  Context Engine ── Model Providers ── Desktop Tools ── Permission + Audit     │
│        │                ├─▶ OpenAI-compatible chat API                        │
│        │                └─▶ Anthropic-compatible messages API                 │
│        └── MCP server (M3) ◀── Claude Code & other agents                     │
└───────────────────────────────────────────────────────────────────────────────┘
```

## 组件

| 组件 | 路径 | 状态 | 职责 |
|---|---|---|---|
| Compositor 配置 | `hypr/hyprland.lua`、`hypr/lua/omh/*.lua` | M0 ✅ | 每个模块负责一个关注点，都返回 `function(s)`；机器相关配置放在 `local.lua` |
| Shell | `shell/` | 已实现 | Quickshell UI；通过 `GlobalShortcut { appid: "ohmyhypr" }` 接收 Lua 层的绑定 |
| Brain CLI | `brain/src/ohmyhypr/` | M0 ✅ | `omh doctor` / `omh ctx` / `omh ask` |
| omhd 守护进程 | `brain/` | 可选 | 额度、桌面检索、问答、socket RPC、systemd user service |
| MCP server | `brain/` | M3 | 把 Desktop Tools 暴露给 Agent |
| Theme engine | `brain/src/ohmyhypr/theme.py`、`themes/` | ✅ | theme.toml → theme.json（Shell）+ theme.lua（Hyprland），见 [themes.md](themes.md) |

## 关键约定

### Hyprland Lua dispatch

Hyprland 0.56 使用 Lua 配置时，`hyprctl dispatch` 的参数是 **Lua 表达式**：

```bash
hyprctl dispatch 'hl.dsp.focus({ workspace = 3 })'   # ✅
hyprctl dispatch workspace 3                          # ❌ 语法错误
```

Quickshell 自带的 `HyprlandWorkspace.activate()` 等方法发送的是旧语法，**不要用**。
Shell 里统一走 `Omh.dispatch()`，brain 里统一走 `hypr.dispatch()`。

### 入口命名

Lua：`hl.dsp.global("ohmyhypr:<name>")`  ⇄  QML：`GlobalShortcut { appid: "ohmyhypr"; name: "<name>" }`

已保留的名字：`omnibox`、`screen-ask`、`selection`、`sidebar`、`voice-start`、`voice-stop`。

### 路由与隐私

普通问答使用 `[ai] default_provider`。显式选择的提供商优先，有桌面内容时可配置 `context_provider`，否则优先回环地址。发往远端需单次确认。详见 [Omnibox](omnibox.md)。

系统指令仅定义任务边界。窗口、剪贴板、选区按范围读取，转义后放入用户消息的 `<desktop_context>` 块。本机推理必须获取 GPU Keeper 租约。问答不能运行命令。

## 本地服务

`bin/omh daemon` 和可选的 systemd 用户单元使用当前用户私有的 `$XDG_RUNTIME_DIR/omhd-v1.sock`，套接字权限 0600。每条消息为单行 UTF-8 JSON，一条连接处理一次请求。旧版 `quota` 和 `refresh` 文本请求仍然可用。

1. 先发 `{"method":"hello"}`，服务回复 `ready`、`session` 和 `display`。客户端核对 Hyprland 和 Wayland 会话。握手失败或会话不匹配时在调用方直接处理。
2. `search` 接受 `query`、`scope`（apps、windows、all）和 `limit`（1–100），返回 `results`。应用从 XDG 目录索引，缓存 30 秒。仅窗口查询和带窗口授权的问答会读取窗口快照，监听 `.socket2.sock` 事件使快照失效，最多缓存 5 秒。无法订阅时每次重新读取。Omnibox 输入时直接过滤 Shell 的本地应用、窗口模型，避免每次击键跨进程请求。
3. `ask` 接受 `provider`、`prompt`、`scopes` 和 `allow_remote_context`，逐行返回 `text`，最后返回 `done` 或 `error`。服务自行加载配置，最多并发两次问答，独立工作进程可在客户端断开或请求超时时终止。客户端不传密钥或提供商配置。若服务环境缺少所需密钥变量，会在采集和调用之前返回 `direct`，由 Shell 直接调用 CLI。提交后断连只提示手动重试，防止重复发送。
4. `quota` 接受可选的 `refresh`，返回 `providers` 和 `updated`，沿用两分钟非空额度缓存。

## 数据流示例：Screen Ask（M2 目标）

```
未来的独立入口 → global ohmyhypr:screen-ask
  → Shell 显示选区遮罩 → slurp/grim 截取 PNG
  → omh ask --image <png> "<用户问题>"
  → 多模态 API（待实现）
  → 流式回答显示在浮层；可"复制 / 发到 Sidebar / 用 Claude 深挖"
```

## 开发与部署

- `make verify`：用 `Hyprland --verify-config` 校验 Lua，并对 brain 做编译检查
- `make dev`：在当前会话里嵌套启动一个 Hyprland，加载本仓库配置，不影响现有桌面
- `make shell`：在当前桌面单独运行 Quickshell（会出现第二个 bar）
- 正式切换（M0 收尾）：`~/.config/hypr/hyprland.lua` 改为 `dofile` 本仓库入口，原文件备份，可一键回滚
