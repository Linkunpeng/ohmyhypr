# 状态栏布局与采集

在 `~/.config/ohmyhypr/config.toml` 的 `[bar]` 下设置显示的模块和顺序。默认布局如下。

```toml
[bar]
left = ["workspaces", "cava", "media", "title"]
center = ["notifications", "clock", "quota"]
right = ["tray", "network", "hardware", "audio", "gpu"]
```

- 省略某一段时沿用该段默认值，显式设为 `[]` 可隐藏整段。三段全空时不保留状态栏高度。
- 想单独隐藏某个模块，在对应列表中去掉它。移动模块时，手写的位置优先于默认位置。手写的名称必须有效，且每个模块只能出现一次。
- 还可添加 `launcher` 和 `power`。前者打开 Omnibox，悬停展开常用程序；后者打开电源菜单，悬停可锁屏。
- 编辑后在仓库目录运行 `bin/omh bar-config` 检查配置，运行 `qs -p "$PWD/shell" ipc call bar reload` 重新读取布局。配置无效会保留之前的布局。

例如，小屏幕可只显示常用项目，把通知入口移到右边。

```toml
[bar]
left = ["launcher", "workspaces"]
center = ["clock"]
right = ["notifications", "network", "audio", "power"]
```

## 空间不足时

每个屏幕独立计算可用宽度，使用当前字体的实际宽度。优先缩短标题、媒体和通知预览，再收起工作区图标、网速详情等。托盘进入分页模式时，每页最多三个图标，左键或右键点击省略号可翻页。空间仍不足时从标题开始隐藏次要模块，最后保留时钟。宽度恢复后自动还原。模块的常用操作见[状态栏说明](appearance.md#状态栏)。

使用 `Alt+B` 隐藏状态栏或从配置移除 `cava` 会停止频谱采集。多个显示器共享进程。系统指标保持每秒采样，采集进程意外退出后从 1 秒开始加倍重试，最长间隔 30 秒。持续运行 30 秒后，下次故障恢复到初始间隔。

## 验证

`make verify-qml` 离屏检查模块顺序、窄屏显示、不同抽屉宽度和采集重试。性能对照可在相同显示器布局、相同播放内容和相同主题下，分别观察显示和隐藏各 60 秒时 Quickshell、Cava 和指标进程的 CPU 时间增量、常驻内存与进程数量。隐藏期间不应有本项目的 Cava 进程，反复显示后同一桌面会话应只有一个频谱进程。
