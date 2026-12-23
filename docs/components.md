# 组件表

此表记录项目当前选择的组件、用途和配置入口。它描述仓库配置，不代表本机已安装或服务正在运行；
部署到不同机器时，可用 `make doctor` 检查其覆盖的依赖。完整分类和功能链路见 [依赖清单](dependencies.md)。
替换组件时，同步更新配置、此表和依赖清单。

## 核心运行组件

| 用途 | 组件 / 命令 | 接入方式 | 配置或代码入口 |
|---|---|---|---|
| 窗口管理 | Hyprland 0.56+、`hyprctl` | Hyprland 加载 Lua 配置；Shell 和 Brain 通过 `hyprctl` 操作或读取状态 | [hypr/hyprland.lua](../hypr/hyprland.lua)、[hypr.py](../brain/src/ohmyhypr/hypr.py) |
| 桌面界面 | Quickshell（`qs`） | 启动 bar、壁纸、Omnibox、主题面板；Hyprland 启动时执行 | [shell.qml](../shell/shell.qml)、[autostart.lua](../hypr/lua/omh/autostart.lua) |
| 命令行与 AI 接入 | Python 3.12+、`uv`、`bin/omh` | Shell 和 Hyprland 调用 `bin/omh`；Python 运行时使用标准库 | [pyproject.toml](../brain/pyproject.toml)、[bin/omh](../bin/omh) |
| 会话环境 | D-Bus、systemd user | 非嵌套会话启动时同步 Wayland 会话环境变量 | [autostart.lua](../hypr/lua/omh/autostart.lua) |

## 桌面应用与服务

| 用途 | 当前选择 | 接入方式 | 配置入口 |
|---|---|---|---|
| 终端 | Kitty（`kitty`） | `Super+Return` | [settings.lua](../hypr/lua/omh/settings.lua)：`terminal` |
| 终端文件管理器 | Ranger（`ranger`） | `Super+R` 在当前配置的终端中打开 | [binds.lua](../hypr/lua/omh/binds.lua) |
| 临时终端 | 当前终端、`jq` | `Super+Shift+Return` 显示 / 收起；浮窗居中，收起至 `special:scratchpad` | [dropdown-terminal.sh](../scripts/dropdown-terminal.sh)、[settings.lua](../hypr/lua/omh/settings.lua)：`dropdown_terminal` |
| 文件管理器 | Thunar（`thunar`） | `Super+E` | [settings.lua](../hypr/lua/omh/settings.lua)：`files` |
| 浏览器 | Chromium（`chromium`） | `Super+B`；不设置系统默认浏览器 | [settings.lua](../hypr/lua/omh/settings.lua)：`browser` |
| 应用启动器 | Rofi（`rofi -show drun`） | `Super+D`；与 `Super+Space` 的 Omnibox 是两个独立入口 | [settings.lua](../hypr/lua/omh/settings.lua)：`launcher` |
| 通知服务 | Quickshell | 状态栏中间的铃铛显示数量，点击打开通知历史，右键清空；新通知在铃铛旁短暂显示预览 | [NotificationStore.qml](../shell/services/NotificationStore.qml)、[NotificationCenter.qml](../shell/notifications/NotificationCenter.qml) |
| AI 额度 | `cx`、`agyp`、`dsh` | 点击状态栏中间的「AI 额度」查询 Codex、Gemini / AGY、DSH 和 DeepSeek API；额外命令可在 `[quota.commands]` 中配置 | [AiQuota.qml](../shell/bar/AiQuota.qml)、[quota.py](../brain/src/ohmyhypr/quota.py) |
| Wi-Fi | iwd、`busctl`、`iwctl` | 状态栏网速模块显示连接类型和信号；左键可开关、扫描和连接网络 | [connectivity.py](../brain/src/ohmyhypr/connectivity.py) |
| 蓝牙 | BlueZ、`busctl`、`bluetoothctl` | 右键状态栏网速模块可开关、扫描和管理设备 | [connectivity.py](../brain/src/ohmyhypr/connectivity.py) |
| 发送通知 | `notify-send` | Shell 用它发送通知，由通知服务显示 | [Omh.qml](../shell/services/Omh.qml) |
| 手动锁屏 | `hyprlock` | `Alt+L` 锁屏 | [lockscreen.py](../brain/src/ohmyhypr/lockscreen.py) |
| 电源菜单 | Quickshell、`systemctl` | `Alt+P` 打开，确认后关机或重启；嵌套会话中仅预览菜单 | [binds.lua](../hypr/lua/omh/binds.lua)、[PowerMenu.qml](../shell/power/PowerMenu.qml) |
| 壁纸与取色 | Quickshell、`ffmpeg` | `Super+Shift+W` 选择壁纸；预览后确认，配色同步到 Quickshell 和 Hyprland，切换风格保留壁纸及色板 | [appearance.md](appearance.md)、[palette.py](../brain/src/ohmyhypr/palette.py) |
| 输入法 | Fcitx5（`fcitx5`） | 非嵌套会话启动，设置 `XMODIFIERS` | [autostart.lua](../hypr/lua/omh/autostart.lua)、[env.lua](../hypr/lua/omh/env.lua) |
| 剪贴板 | wl-clipboard（`wl-paste`）、cliphist | Brain 可读取文本；非嵌套会话监听文本和图片并存入历史 | [context.py](../brain/src/ohmyhypr/context.py)、[autostart.lua](../hypr/lua/omh/autostart.lua) |
| 音量 | WirePlumber（`wpctl`）及音频服务 | 音量键调用默认音频输出 | [binds.lua](../hypr/lua/omh/binds.lua) |
| 媒体播放 | playerctl | 媒体键控制播放、上一首和下一首 | [binds.lua](../hypr/lua/omh/binds.lua) |
| Qt 主题 | qt6ct | 设置 `QT_QPA_PLATFORMTHEME`，具体主题需在外部配置 | [env.lua](../hypr/lua/omh/env.lua) |

通知中心使用 `notifications` IPC 目标；例如
在仓库目录运行 `qs ipc -p "$PWD/shell" call notifications closeCenter` 可收起通知浮窗。
通知历史最多保留 50 条，存于内存中，Shell 重载或退出后可能清空；嵌套开发会话不会接管系统通知。

终端、文件管理器、浏览器和启动器可通过 gitignored 的 `hypr/lua/omh/local.lua` 覆盖；
模板见 [local.example.lua](../hypr/lua/omh/local.example.lua)。其余服务目前在对应模块中直接指定。
`make dev` 是嵌套会话，会跳过表中的会话级守护进程自启动。

## 可选接口与规划组件

| 用途 | 组件 / 接口 | 状态与配置 |
|---|---|---|
| AI 模型 | OpenAI 或 Anthropic 兼容 HTTP API | 已接入；通过用户配置提供 URL、模型和可选密钥，本地与远端使用相同接口。见 [配置示例](../config/ohmyhypr.example.toml) |
| 截图与标注 | 系统 Python 3、GTK 3、`gtk-layer-shell`、`python-gobject`、`python-cairo`、`slurp`、`grim`、`satty`、`wl-copy`、`xdg-user-dir` | `Super+Shift+S` 先在内存冻结画面，框选后进入 Satty；Enter 复制，支持标注和保存到 Pictures/Screenshots。见 [screenshot.sh](../scripts/screenshot.sh)；AI Screen Ask 仍待实现 |
| 模拟输入 | `wtype` | `doctor` 可检查；作为未来输入能力的候选，当前未接入实际操作流程 |

## 检查与维护

- `make doctor` 当前检查 `Hyprland`、`hyprctl`、`qs`、`wl-paste`、`grim`、`slurp`、`satty`、`wl-copy`、`xdg-user-dir`、`cliphist`、`wtype`、`notify-send`、`ffmpeg`、`hyprlock`、`cx`、`agyp`、`dsh`、`systemctl`、`busctl`、`iwctl` 和 `bluetoothctl`，并检查 AI 提供商配置。它不检查表中的所有应用、服务状态或 API 连通性。
- `make verify` 校验 Hyprland 配置、Python、接口测试和主题；它不启动桌面，也不验证通知、音频等服务是否运行。
- 添加或替换组件时，记录用途、实际调用方式、配置位置以及是否已实现；需要自动检查的依赖应同时更新 [doctor.py](../brain/src/ohmyhypr/doctor.py)。

状态栏右侧使用 Quickshell SystemTray/DBusMenu 显示后台应用。系统指标通过
[metrics.py](../brain/src/ohmyhypr/metrics.py) 读取 `/proc`、`/sys`（CPU hwmon、默认路由网卡流量）
和根分区用量，根分区每 30 秒刷新，其他指标每秒刷新；音量和媒体直接使用 Quickshell 的 PipeWire 和 MPRIS 服务。
状态栏还会调用 `cava`（频谱）、`wpctl` 和 `pavucontrol`，缺失时对应功能不可用；GPU 指标优先通过 [NVML](../brain/src/ohmyhypr/nvidia.py) 采样 NVIDIA 独显，找不到可用 NVIDIA 设备时回退到 AMD sysfs。常驻进程复用设备句柄，每秒读取一次。

### 后台刷新和键盘操作

网络面板关闭时每 45 秒查询一次，打开时立即查询并切换到 5 秒间隔，操作后主动刷新。
外观面板用 1/2/3 切页，风格和壁纸使用 h/j/k/l，方向键同样有效。通知用 j/k 选择和 Enter 展开。
快捷键说明、网络和额度面板用 j/k 滚动。网络与额度面板按 r 刷新。输入框沿用文本编辑行为。

可运行 `bin/omh daemon` 启动前台服务（安装 CLI 后也可运行 `omhd`），Ctrl+C 停止。
服务使用私有 `$XDG_RUNTIME_DIR/omhd-v1.sock`，支持额度读取与刷新、本地检索和流式问答。详见[服务协议](architecture.md#本地服务)。
非空额度结果在内存保留 120 秒，按请求更新，配置变更后下次查询重读。
服务不可用时 CLI 直接查询。额度面板按实际查询时间复用结果，全部失败时标记旧数据。

[PanelButton](../shell/components/PanelButton.qml) 统一网络和通知操作的鼠标、焦点、键盘激活及禁用状态。
Tab 聚焦后可用空格或回车激活，按钮标签按纯文本显示。尺寸与动效见 [主题配置](themes.md#面板按钮)。

### 用户会话自启动

在仓库根目录首次安装可选服务（已有同名单元时先核对内容）。

```bash
mkdir -p ~/.config/systemd/user
sed "s|@ROOT@|$PWD|g" config/systemd/omhd.service.in > ~/.config/systemd/user/omhd.service
systemctl --user daemon-reload
systemctl --user enable --now omhd.service
systemctl --user is-active omhd.service
```

非嵌套会话启动时导入 Wayland 与 Hyprland 会话变量，并仅对已运行的用户单元执行 `try-restart`。首次安装的服务若缺少会话变量，Shell 会回退到 CLI。仓库移动后需重新生成单元。用 `systemctl --user disable --now omhd.service` 停用并取消自启动。

### 面板容器与状态

[PanelFrame](../shell/components/PanelFrame.qml) 负责背景、标题、操作区和关闭按钮。
传入 `design: Theme`、`title` 和可选的 `actions`，正文按 ColumnLayout 排列。
关闭按钮和 Esc 都触发 `dismissed`，由外层窗口处理。窗口本身保留原有的屏幕、锚点和焦点策略。

[PanelStatus](../shell/components/PanelStatus.qml) 依次优先显示错误、加载、空状态和详情文本，
无文本时隐藏。网络查询失败保留上次有效结果，网络和额度面板均可按 r 重试。
运行 `make verify-qml` 可离屏检查布局、键盘操作和状态切换。

### 截图与额度窗口

额度面板在点击的显示器上使用独立的 overlay 图层。点击外部、再点图标或按 Esc 关闭。
截图进入选区时，面板不再依赖弹窗焦点。网络、通知和额度面板互斥。

[freeze.py](../scripts/freeze.py) 先获取 grim 原始画面，在 GTK 图层呈现冻结帧，
再启动 slurp。选区按桌面逻辑坐标转换为原图像素，仅裁剪后的 PNG 通过管道送入 Satty。
Esc 取消、显示器插拔或等待超过 120 秒会退出选区。全屏画面不写入临时文件。

DeepSeek 官方余额支持[按需复用 DSH 配置](appearance.md#deepseek-官方-api-余额)，服务在下次请求时检测密钥文件变化并更新缓存。

核对状态栏当前 GPU 数据可在仓库根目录执行 `qs -p "$PWD/shell" ipc call systemStats gpu`，返回显卡名称、使用率、显存占比和可用的显存容量读数。

### 配置切换与外观恢复

`scripts/switch.sh enable` 使用 `flock` 串行切换。入口文件记录本次备份，`disable` 恢复原文件、符号链接或原来没有入口文件的状态。两者均不自动重载桌面。外观已保存但外部同步失败时可用 `bin/omh theme sync` 重试，详见[保存与恢复](themes.md#保存与恢复)。

状态栏启动时用 `bin/omh bar-config` 读取配置中通过校验的模块列表。编辑 `[bar]` 后在仓库根目录运行 `qs -p "$PWD/shell" ipc call bar reload` 可单独重读布局，校验失败会保留上一次生效的配置。布局示例见[状态栏](bar.md)。

开发检查可选用 `make verify-shell`，通过 Qt Wayland Compositor 和私有 D-Bus 会话运行 Quickshell 组件编译检查。此检查覆盖类型解析，不验证交互或合成器实际显示效果。

[Omnibox](omnibox.md) 在 Shell 内使用 DesktopEntries、Hyprland 窗口列表和本地算术解析器。模型调用经 `assistant.py` 选择提供商，回环地址使用 `gpu_keeper.py` 获取、续订和释放 GPU Keeper 租约。可用 `bin/omh ai-info` 检查公开的提供商信息。
