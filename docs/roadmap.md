# Roadmap

## M0 · Foundation
- [x] 仓库骨架、头脑风暴、架构文档
- [x] Hyprland Lua 模块化基础配置，通过 `--verify-config`
- [x] Quickshell 状态栏支持自适应布局、配置模块顺序和采集异常恢复
- [x] `omh doctor` / `omh ctx` / `omh ask`（OpenAI / Anthropic 兼容 API）
- [ ] 在嵌套会话 `make dev` 中完成日常可用性验证（截图、锁屏、媒体键）
- [x] 主题系统：`theme.toml` → 壁纸、配色、形状、bar、字体、特效一键切换；主题面板
- [x] 切换脚本 `scripts/switch.sh`：接管 `~/.config/hypr`，带备份和回滚
- [x] 壁纸会话级取色缓存、分屏预览和外观保存失败恢复
- [ ] kitty / GTK 的主题 hooks 模板

## M1 · Brain
- [x] `omhd` 常驻进程 + systemd user unit
- [x] Unix socket NDJSON 问答、检索、额度服务，Shell 问答保留 CLI 降级
- [x] 应用索引和按需订阅 Hyprland 事件的窗口缓存
- [ ] 终端 cwd 与 Git 仓库上下文（按需授权）
- [x] 模型路由、按次分项授权、本地不可用提示和 GPU Keeper 租约
- [ ] 审计日志 `~/.local/state/ohmyhypr/audit.jsonl`

## M2 · Interaction（P0 触点）
- [x] Omnibox 本地应用、窗口和命令检索，计算与流式问答
- [ ] 自然语言意图 → 执行 Desktop Tools（先预览，后执行）
- [ ] Screen Ask：选区截图 → VLM，结果浮层
- [ ] Selection Actions：翻译 / 解释 / 润色 / 回写

## M3 · Agents
- [ ] ohmyhypr MCP server（窗口、剪贴板、截图、通知、ask_user 确认）
- [ ] Claude Code hooks → Shell 审批 toast
- [ ] Agent Dock：运行中的会话 + taskhub 简报
- [ ] AI Sidebar

## M4 · Voice & Memory
- [ ] Push-to-talk：ASR → 命令 / 听写；TTS 朗读
- [ ] 活动时间线（opt-in、本地）+ 语义检索
- [ ] 剪贴板语义搜索

## M5 · Self-configuring
- [ ] 自然语言改配置：diff → verify → 确认 → reload → commit / 回滚
- [ ] 情境工作区 & 会话恢复、AI 工作区命名
- [ ] AI 生成的 Lua 布局、ComfyUI 壁纸联动主题
