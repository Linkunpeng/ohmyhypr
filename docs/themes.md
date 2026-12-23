# 桌面风格与完整预设

默认从壁纸提取全局配色。风格控制形状、布局、字体、透明度和动效。切换风格时保留现有色板、明暗偏好、各屏幕壁纸和填充方式。最近更换的壁纸提供全局色板。详见[壁纸与配色](appearance.md)。

## 外观面板

按 `Super+Shift+T` 打开。用数字键切页，用方向键或 h/j/k/l 选择。按住空格对比已保存的外观，松开继续预览。Enter 或「应用」保存，Esc 或点击面板外取消。「撤销预览」清空本次调整。

| 页面 | 可以调整的内容 |
|---|---|
| 1 风格 | 鼠标悬停或单击预览。普通切换仅更换风格。选中后可开启「完整预设」，重新选卡会退出完整预设模式。 |
| 2 配色 | 根据壁纸亮度自动选明暗，或固定深色、浅色。可调饱和度、文字对比度和主辅色。所有显示器共用色板。 |
| 3 动画 | 窗口和工作区动画、Shell 过渡时长。仅调整此页时保留其他设置。 |

**完整预设**会替换所有分屏壁纸、配色偏好和风格。预设没有默认壁纸时将使用渐变背景与备用色板。首次初始化且没有已保存外观时也会读取主题默认值。预览只更新 Shell 内存，不写外观文件、不运行 hooks。Hyprland 窗口边框、间距、模糊和动画在确认后生效。

```bash
omh theme list
omh theme preview glass               # 只读 JSON，保留壁纸
omh theme apply glass                 # 只换风格
omh theme next                        # Super+Alt+T，循环切换风格
omh theme apply --mode auto --saturation 100 --contrast 130 --accent auto
omh theme apply --animation smooth --workspace snappy --duration 80
omh theme preview moonlantern --full  # 检查完整预设
omh theme apply moonlantern --full    # 确认替换所有壁纸与配色
```

配色参数支持 `--mode auto|dark|light`、`--saturation 0..200`、`--contrast 100..160`、
`--accent auto|alternate` 或带引号的十六进制颜色。需要可读取的取色壁纸。选定的偏好会用于之后更换的壁纸。
`--workspace inherit|smooth|snappy|none` 控制工作区，`--animation none` 全局关闭动画。
`--duration 0..200` 调整界面过渡时长百分比。可将上述命令中的 apply 换成 preview 检查结果。

保存时更新 `theme.json`、`palette.json` 和 `theme.lua`，在 ohmyhypr 会话中重载 Hyprland 配置并执行已配置的应用钩子。

## 字段

主题放在 `themes/<id>/theme.toml`（仓库内置），或 `~/.config/ohmyhypr/themes/<id>/theme.toml`（用户自定义，同名时优先）。所有字段都可省略。

| 段 | 字段 |
|---|---|
| `[meta]` | `name`、`description`、`dark` |
| `[wallpaper]` | `path`（`~` 或相对路径均可；缺失时用配色渐变）、`fit` = `cover` \| `contain` \| `center` |
| `[palette]` | `bg` `surface` `fg` `muted` `accent` `accent_alt` `urgent` `border_active` `border_inactive`（`#rrggbb[aa]`，也可以写其他键名作引用，如 `"accent"`）、`opacity`（面板不透明度）、`bar_opacity`（可选，状态栏不透明度） |
| `[shape]` | `radius`（窗口和面板圆角）、`border`、`gaps_in`、`gaps_out`、`bar` = `floating` \| `docked`、`bar_position` = `top` \| `bottom`、`bar_height`、`widget` = `pill` \| `rounded` \| `square` |
| `[font]` | `ui`、`mono`、`size` |
| `[effects]` | `blur`、`blur_size`（1–40）、`panel_opacity`（0–1）、`workspace`、`shadow`、`dim_inactive`、`active_opacity` / `inactive_opacity`（焦点 / 非焦点窗口不透明度，默认 1.0）、`animation` = `smooth` \| `snappy` \| `none` |
| `[hooks]` | `apply = ["shell 命令", …]`，用来同步 kitty、GTK 等外部程序 |

壁纸取色会根据图像亮度和文字颜色自动计算 `bar_opacity`：浅色背景下提高不透明度，
深色背景下保留更多透明感。手动应用包含该字段的配色文件时使用文件中的值。

## 内置风格

| 风格 | 圆角 | 外间距 | 状态栏 | 特点 |
|---|---:|---:|---|---|
| `minimal` 极简 | 4 | 4 | 贴边 | 细边框、无模糊和阴影 |
| `glass` 玻璃 | 18 | 12 | 悬浮 | 半透明面板、强模糊 |
| `soft` 柔和 | 24 | 16 | 悬浮 | 大圆角、舒缓过渡 |
| `compact` 紧凑 | 6 | 2 | 贴边 | 小控件、快速过渡 |
| `moonlantern` 月灯 | 16 | 8 | 贴边 | 默认风格、非焦点窗口半透明 |
| `sunpaper` 晴笺 | 10 | 8 | 悬浮 | 紧凑圆角控件，完整预设使用浅色备用色板 |

状态栏保留三段布局，间隙可点击下方窗口。位置、高度和控件形状来自 shape，颜色和背景不透明度来自当前色板。

### 面板按钮

网络面板和通知中心共用以下可选设置。旧主题沿用默认值，尺寸单位为逻辑像素。
通知中心的胶囊按钮比常规按钮矮 4 像素，内容过高时会自动撑开。

```toml
[controls]
height = 30        # 24–40
padding = 10       # 单侧水平留白，4–16
radius = 7         # 网络按钮圆角，0–20
duration_ms = 150  # 颜色过渡，0–600，设为 0 可关闭
```

### 面板间距与动效

以下为默认值，旧主题可省略这两节。修改主题后按原有流程应用主题即可。

```toml
[spacing]
panel = 18    # 内容边距，8–28
section = 12  # 区块间距，4–20
item = 8      # 列表、操作按钮间距，2–12

[motion]
percent = 100 # 动画时长百分比，0–200
```

网络、通知和 AI 额度面板共用间距设置。壁纸选择和快捷键说明在 panel 和 section 基础上分别多留 6 和 2 像素。
percent 设为 50 时动画时长减半，设为 0 时关闭这些过渡。原有的
`effects.animation = "none"` 同样会关闭过渡。时长缩放覆盖 Shell 的主题颜色、壁纸淡入淡出、
状态栏、主题选择、电源菜单与控件过渡，包括 `controls.duration_ms`。它不会改变轮询间隔或 Hyprland 窗口动画时长。

### 保存与恢复

应用外观时先在同一文件系统准备新文件，最后替换 `theme.json`。替换出错会回滚，进程意外中断后下一次写入或 `bin/omh theme sync` 会先恢复未完成的更新。预览不发布状态。

重载和外部钩子在保存后执行。若失败，CLI 返回非零状态并在 JSON 中标明 `saved: true`，面板提供重试。运行 `bin/omh theme sync` 可以重新执行重载和全部应用钩子，保留已保存的版本。钩子应能重复执行。重载限时 8 秒，单个钩子限时 30 秒。
