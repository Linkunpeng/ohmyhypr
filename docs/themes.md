# 主题

一个 `theme.toml` 定义默认壁纸、配色、窗口边框、控件形状、状态栏样式、字体和特效。壁纸和配色也可独立管理，见 [壁纸、配色与锁屏](appearance.md)。

```bash
omh theme list            # * 标出当前主题
omh theme apply moonlantern  # 一键切换
omh theme next            # 切到下一个（Super+Alt+T）
```

`Super+Shift+T` 打开主题选择面板（← → 选择，Enter 应用）。

## 切换时发生了什么

```
omh theme apply <id>
  ├─ 解析 theme.toml，与默认值合并
  ├─ 默认壁纸存在时提取配色，否则使用主题配色
  ├─ 写 $XDG_STATE_HOME/ohmyhypr/palette.json ──▶ 供其他工具和 hooks 读取
  ├─ 写 $XDG_STATE_HOME/ohmyhypr/theme.json ──▶ Quickshell（颜色渐变过渡、壁纸交叉淡化、bar 形状）
  ├─ 写 $XDG_STATE_HOME/ohmyhypr/theme.lua  ──▶ hyprctl reload config-only（边框、圆角、间隙、模糊、阴影、动画）
  │     （只在 ohmyhypr 会话里 reload，通过 `hyprctl repl 'return OHMYHYPR_ROOT'` 判断）
  └─ 依次运行 [hooks].apply（环境变量 OHMYHYPR_THEME_JSON / OHMYHYPR_PALETTE_JSON 指向状态文件）
```

## 字段

主题放在 `themes/<id>/theme.toml`（仓库内置），或 `~/.config/ohmyhypr/themes/<id>/theme.toml`（用户自定义，同名时优先）。所有字段都可省略。

| 段 | 字段 |
|---|---|
| `[meta]` | `name`、`description`、`dark` |
| `[wallpaper]` | `path`（`~` 或相对路径均可；缺失时用配色渐变）、`fit` = `cover` \| `contain` \| `center` |
| `[palette]` | `bg` `surface` `fg` `muted` `accent` `accent_alt` `urgent` `border_active` `border_inactive`（`#rrggbb[aa]`，也可以写其他键名作引用，如 `"accent"`）、`opacity`（面板不透明度）、`bar_opacity`（可选，状态栏不透明度） |
| `[shape]` | `radius`（窗口和面板圆角）、`border`、`gaps_in`、`gaps_out`、`bar` = `floating` \| `docked`、`bar_position` = `top` \| `bottom`、`bar_height`、`widget` = `pill` \| `rounded` \| `square` |
| `[font]` | `ui`、`mono`、`size` |
| `[effects]` | `blur`、`shadow`、`dim_inactive`、`active_opacity` / `inactive_opacity`（焦点 / 非焦点窗口不透明度，默认 1.0）、`animation` = `smooth` \| `snappy` \| `none` |
| `[hooks]` | `apply = ["shell 命令", …]`，用来同步 kitty、GTK 等外部程序 |

壁纸取色会根据图像亮度和文字颜色自动计算 `bar_opacity`：浅色背景下提高不透明度，
深色背景下保留更多透明感。手动应用包含该字段的配色文件时使用文件中的值。

内置主题：

| 主题 | 风格 |
|---|---|
| `moonlantern` | 月灯（默认）：墨绿青灰、大圆角窗口、非焦点窗口半透明、贴边 bar |


状态栏使用左、中、右三段独立悬浮布局，段间透明区域可点击下方窗口，样式固定为 waybar 风格
（见 [外观](appearance.md#状态栏)）。主题只影响它的位置（`[shape] bar_position`）、描边色（`accent`）
和音量色（`accent_alt`）；`bar`、`bar_height`、`bar_opacity`、`widget` 不再作用于状态栏。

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
