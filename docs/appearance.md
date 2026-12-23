# 壁纸、配色与锁屏

## 更换壁纸

按 `Super+Shift+W` 打开缩略图浮窗，默认递归列出
`~/Pictures/wallpapers` 中的图片。单击或方向键预览，按住空格对比，Enter 或「应用」确认，也可双击应用。
Esc 取消。默认只更换打开面板时的目标屏幕，可切换为全部屏幕，也可切换填充、适应和居中。

在 `~/.config/ohmyhypr/config.toml` 中更换目录：

```toml
[wallpaper]
directory = "~/Pictures/wallpapers"
```

命令行也可指定目标屏幕（不指定 `--screen` 时应用到全部屏幕）：

```bash
bin/omh wallpaper set ~/Pictures/wallpaper.jpg --preview  # 只预览
bin/omh wallpaper set ~/Pictures/wallpaper.jpg
bin/omh wallpaper set ~/Pictures/wallpaper.png --fit contain  # cover / contain / center
bin/omh wallpaper set ~/Pictures/wallpaper.jpg --screen HDMI-A-3
bin/omh wallpaper list  # JSON 缩略图目录清单
bin/omh wallpaper current
bin/omh wallpaper reset  # 恢复当前主题的默认壁纸和配色
```

更换壁纸时，使用 `ffmpeg` 缩小并读取图像的可见像素，按外观面板的明暗及取色偏好生成配色。
壁纸可按屏幕独立保存，文字、强调色和边框等界面配色则全局更新；主题的圆角、间距、字体和特效保持不变。
Quickshell 监听状态文件更新壁纸和控件颜色；在 ohmyhypr 会话内，Hyprland 配置会重新加载以更新边框。
取色失败时，壁纸和已有配色均不会更改。主题默认壁纸不存在或取色失败时，则保留主题原有颜色。

`omh theme apply <id>` 默认保留壁纸及配色；只有显式使用 `--full` 才会应用完整预设。详见[外观面板](themes.md)。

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

状态栏保持左、中、右三段布局。形状及边距跟随风格，文字、背景、描边、日历和图标跟随壁纸色板。
状态栏透明度参考壁纸上下边缘的亮度自动调整，详见 [BarStyle.qml](../shell/services/BarStyle.qml)。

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

### 预览缓存和确认

面板只接受本次打开且匹配当前屏幕的列表和预览。预览生成时可以按 Enter 或双击提前确认，预览成功后只保存一次。换图、切换范围、对比或取消会撤销待处理的确认。

`$XDG_RUNTIME_DIR/ohmyhypr-samples-v1` 只缓存当前会话最近生成的 32 份 64×64 RGBA 采样。更改填充方式或取色偏好可复用采样，图片内容或文件属性改变后会重新解码。运行目录不可用时直接解码。采样不会写入外观状态文件。

可用 `python3 scripts/bench-preview.py` 在临时目录测试 1080p 合成图的 CLI 预览开销。每组执行 11 次，耗时中位数排除第一次，CPU 时间合计和子进程峰值 RSS 包含第一次。结果不包含 Qt 渲染和真实桌面开销。

布局、模块顺序、窄屏收缩规则见[自定义状态栏](bar.md)。修改后可用 `bin/omh bar-config` 检查，随后从仓库根目录执行 `qs -p "$PWD/shell" ipc call bar reload`。
