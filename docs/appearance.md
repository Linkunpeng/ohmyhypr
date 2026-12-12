# 壁纸、配色与锁屏

## 更换壁纸

按 `Super+Shift+W` 打开缩略图浮窗，默认递归列出
`~/Pictures/wallpapers` 中的图片。单击选择后按 Enter 或点击「应用到此屏幕」，也可双击应用；
Esc 关闭。目标屏幕在打开浮窗时固定，应用时仅更换这块屏幕的壁纸。

在 `~/.config/ohmyhypr/config.toml` 中更换目录：

```toml
[wallpaper]
directory = "~/Pictures/wallpapers"
```

命令行也可指定目标屏幕（不指定 `--screen` 时应用到全部屏幕）：

```bash
bin/omh wallpaper set ~/Pictures/wallpaper.jpg
bin/omh wallpaper set ~/Pictures/wallpaper.png --fit contain  # cover / contain / center
bin/omh wallpaper set ~/Pictures/wallpaper.jpg --screen HDMI-A-3
bin/omh wallpaper list  # JSON 缩略图目录清单
bin/omh wallpaper current
bin/omh wallpaper reset  # 恢复当前主题的默认壁纸和配色
```

更换壁纸时，使用 `ffmpeg` 缩小并读取图像的可见像素，生成深色或浅色配色（由当前主题决定）。
壁纸可按屏幕独立保存，文字、强调色和边框等界面配色则全局更新；主题的圆角、间距、字体和特效保持不变。
Quickshell 监听状态文件更新壁纸和控件颜色；在 ohmyhypr 会话内，Hyprland 配置会重新加载以更新边框。
取色失败时，壁纸和已有配色均不会更改。主题默认壁纸不存在或取色失败时，则保留主题原有颜色。

`omh theme apply <id>` 会切换到该主题自己的默认壁纸；若默认壁纸存在则取色，否则使用主题配色。

## 独立管理配色

```bash
bin/omh palette current
bin/omh palette extract ~/Pictures/wallpaper.jpg > /tmp/my-palette.json
bin/omh palette extract ~/Pictures/wallpaper.jpg --light > /tmp/my-light-palette.json
bin/omh palette apply /tmp/my-palette.json
```

`extract` 只预览，不修改桌面；`apply` 单独应用 JSON 配色，不改变壁纸和窗口布局。
JSON 需要 `bg`、`surface`、`fg`、`muted`、`accent`、`accent_alt`、`urgent`、
`border_active`、`border_inactive`，均为 `#rrggbb`；`opacity` 可选，为 0 到 1。
系统也接受 `palette current` 返回的完整 JSON。重新设置壁纸会再次从图片生成配色。

配色处理位于 [palette.py](../brain/src/ohmyhypr/palette.py)，当前配色独立保存为
`$XDG_STATE_HOME/ohmyhypr/palette.json`，并同步到 Shell 使用的 `theme.json` 和 Hyprland 使用的
`theme.lua`（未设置 XDG 变量时使用 `~/.local/state`）。主题 hooks 也可通过
`OHMYHYPR_PALETTE_JSON` 环境变量读取当前配色。

## 锁屏

- `Alt+L` 或 `bin/omh lock` 使用 Hyprlock 锁屏。
- 空闲和系统睡眠前的自动锁屏已关闭。
- 锁屏使用当前桌面的模糊截图作为背景，与原有锁屏样式一致。解锁使用系统的 Hyprlock/PAM 配置。

手动锁屏依赖 `hyprlock`。生成的锁屏配置位于 `$XDG_STATE_HOME/ohmyhypr/hyprlock.conf`。
升级前已启动的项目 `hypridle` 进程会持续运行，直至停止该进程或重新登录。

## 状态栏

状态栏照搬 JaKooLit waybar 的「[TOP] Default」布局和「[Dark] Latte-Wallust combined」样式：
三个半透明黑色圆角盒子（底边 2px 描边），JetBrainsMono Nerd Font 粗体，不做模糊。
waybar 中取自 wallust 的两种颜色改为跟随主题：描边用 `accent`，音量用 `accent_alt`；
其余颜色与 waybar 相同。尺寸常量见 [BarStyle.qml](../shell/services/BarStyle.qml)。

| 位置 | 模块（悬停展开的抽屉在括号内） |
|---|---|
| 左 | 工作区、cava 频谱、MPRIS 媒体（左键上一首 / 中键播放暂停 / 右键下一首）、本显示器最近的窗口标题 |
| 中 | 通知数量与新通知预览、时钟、AI 额度 |
| 右 | 托盘、网速、CPU 温度（CPU、内存、磁盘）、音量（麦克风）、GPU 利用率和显存占用率 |

- 工作区：每个显示器固定显示 5 个（第 n 个显示器为 5n+1…5n+5），加上所有显示器上已有的工作区；
  高亮的是当前焦点工作区。窗口图标按 waybar 的 window-rewrite 表匹配，
  见 [windowicons.js](../shell/bar/windowicons.js)。
- 时钟：左键切换长日期，悬停显示全年日历。
- AI 额度：点击时钟右侧的星芒仪表图标，查询订阅剩余额度与重置时间，或查看 DeepSeek API 与 DSH 钱包余额。查询失败的工具会被隐藏。
- 网速：左键打开 Wi-Fi 菜单，右键打开蓝牙菜单。Wi-Fi 菜单使用 iwd，蓝牙菜单使用 BlueZ；
  首次连接需要凭据的网络或配对设备会打开 Kitty 终端完成交互。
- 音量：左键静音，滚轮调节，右键打开 pavucontrol。
- 根分区用量每 30 秒刷新，其余指标每秒刷新，温度按 CPU 传感器名称识别。GPU 优先监控 NVIDIA，未找到可用 NVIDIA 设备时回退 AMD；同一厂商多卡优先选择显存最大的设备。悬停查看设备名称、显存用量、温度、功耗和风扇转速百分比（按驱动支持显示）。单个指标不可读时显示「—」，不会混用另一张卡的数据。cava 未安装时左侧频谱不显示。

托盘支持左键激活、右键菜单、中键和滚轮；只有支持系统托盘协议的应用才会显示。
状态栏启动时会尝试恢复仍在运行、但因托盘服务切换而丢失的活动图标。

### 扩展 AI 额度查询

`bin/omh quota` 输出当前查询结果的 JSON。内置查询使用 `cx app-server`、
`agyp usage --json` 以及 `dsh sdk` 的账户钱包服务。
在 `~/.config/ohmyhypr/config.toml` 的 `[quota.commands]` 中可用参数数组新增工具，
或以 `"Codex"`、`"Gemini / AGY"`、`"DSH"`、`"DeepSeek"` 为键覆盖内置查询。

```toml
[quota.commands]
"Other AI" = ["~/.local/bin/other-ai-quota", "--json"]
```

命令成功退出时，标准输出为 JSON 数组。每行需要 `label`，以及 `remaining`
（0 到 100 的剩余百分比）或 `value`（如余额）。`resetAt` 为可选的 Unix 时间戳，单位为秒。

```json
[
  {"label": "每周", "remaining": 65, "resetAt": 1796895627},
  {"label": "钱包余额", "value": "10 CNY"}
]
```

### 额度排查

面板重新打开时复用两分钟内的结果，按 r 强制刷新。
`bin/omh quota --refresh` 跳过服务缓存，`--timestamp` 附带查询时间（Unix 秒）。
`bin/omh quota --diagnose` 直接查询并仅输出提供方名称和状态。
DSH 的 no_reply 表示未收到 SDK 消息，wallet_unavailable 表示未取得余额对象，
wallet_not_ready 表示钱包尚未就绪，empty 表示没有可显示的记录。这些状态不能单独证明登录已失效。

### DeepSeek 官方 API 余额

在本机交互终端运行 `bin/omh quota --set-deepseek-key`，在隐藏提示中输入
[DeepSeek 开放平台密钥](https://platform.deepseek.com/api_keys)。密钥以明文保存在
`$XDG_CONFIG_HOME/ohmyhypr/deepseek.key`（默认 `~/.config/ohmyhypr/deepseek.key`），
权限为 0600。再次运行会替换文件。按额度面板的 r 强制刷新，无需重启服务。
也可使用 `DEEPSEEK_API_KEY`，它优先于文件。仅在终端中设置的环境变量不会自动传给桌面服务。

已在 DSH 中配置官方密钥时，可在 ohmyhypr 的 config.toml 的 `[quota]` 下设置
`use_dsh_key = true`（默认关闭）。仅当环境变量和专用密钥文件均缺失时，才读取
`${DSH_HOME:-~/.dsh}/.credentials.yaml` 中的 `refs.DEEPSEEK_API_KEY` 明文项。
只接受当前用户私有的普通文件，不解析其他登录凭据。DSH 更新密钥后按 r 刷新。

查询使用 [GET /user/balance](https://api-docs.deepseek.com/zh-cn/api/get-user-balance/)。
可用余额已包含赠金和充值余额，按币种分别显示。DSH SDK 保持独立。
`--diagnose` 中 not_configured 表示未配置，insecure_key_file 表示文件所有者或权限异常，
auth_failed 表示认证或授权失败。停用时关闭 use_dsh_key，移除专用密钥文件和环境变量，再按 r 刷新。
