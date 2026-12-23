"""`omh` command line: the brain's human / shell / script interface."""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from pathlib import Path

from . import (
    assistant,
    config,
    connectivity,
    context,
    doctor,
    hypr,
    lockscreen,
    metrics,
    palette,
    providers,
    quota,
    theme,
    tray,
    wallpaper,
)


def _appearance_report(report: dict) -> int:
    print(json.dumps(report, ensure_ascii=False))
    errors = []
    if report.get("hyprland_error"):
        errors.append("Hyprland 重载失败")
    failed = [str(h["index"]) for h in report.get("hooks", []) if h["rc"]]
    if failed:
        errors.append("外部同步钩子 " + "、".join(failed) + " 失败")
    if errors:
        print("外观已保存，" + "，".join(errors) + "。可用 omh theme sync 重试。", file=sys.stderr)
        return 1
    return 0


def cmd_ask(args: argparse.Namespace, cfg: dict) -> int:
    if args.stdin and args.prompt:
        print("omh: --stdin cannot be combined with a prompt", file=sys.stderr)
        return 2
    prompt = (
        sys.stdin.readline(assistant.MAX_PROMPT + 2).rstrip("\n")
        if args.stdin
        else " ".join(args.prompt)
    )
    if not prompt.strip() or len(prompt) > assistant.MAX_PROMPT:
        print("omh: 请输入 1 至 32768 个字符", file=sys.stderr)
        return 2
    scopes = [scope for scope in assistant.SCOPES if getattr(args, scope)]
    if args.context or (not scopes and args.context is None and cfg["ai"].get("include_context")):
        scopes = list(assistant.SCOPES)
    name = assistant.route(cfg, args.provider, scopes)
    try:
        if args.dry_run:
            data = {"provider": name, "messages": assistant.messages(prompt, scopes)}
            print(json.dumps(data, ensure_ascii=False, indent=2))
            return 0
        assistant.authorize(cfg, name, scopes, args.allow_remote_context)
        conversation = assistant.messages(prompt, scopes)
        for chunk in assistant.stream(cfg, name, conversation):
            if args.jsonl:
                print(json.dumps({"text": chunk}, ensure_ascii=False), flush=True)
            else:
                print(chunk, end="", flush=True)
    except (providers.ProviderError, ValueError) as e:
        print(f"omh: {e}", file=sys.stderr)
        return 2
    if not args.jsonl:
        print()
    return 0


def cmd_theme(args: argparse.Namespace) -> int:
    try:
        if args.theme_cmd == "list":
            items = theme.summary()
            if args.json:
                print(json.dumps(items, ensure_ascii=False))
            else:
                for t in items:
                    mark = "*" if t.get("current") else " "
                    detail = t.get("error", t.get("description", ""))
                    print(f"{mark} {t['id']:<14} {t.get('name', '')}  {detail}")
            return 0
        if args.theme_cmd == "current":
            print((theme.current() or {}).get("id", ""))
            return 0
        if args.theme_cmd == "sync":
            return _appearance_report(theme.sync())
        if args.theme_cmd == "next":
            ids = theme.available()
            cur = (theme.current() or {}).get("id")
            target = ids[(ids.index(cur) + 1) % len(ids)] if cur in ids else ids[0]
            report = theme.apply(target)
        else:
            keys = (
                "animation",
                "workspace",
                "duration",
                "mode",
                "accent",
                "saturation",
                "contrast",
            )
            options = {k: getattr(args, k) for k in keys if getattr(args, k) is not None}
            if args.theme_cmd == "preview":
                print(
                    json.dumps(
                        theme.preview(args.id, full=args.full, **options), ensure_ascii=False
                    )
                )
                return 0
            if not args.id and not options:
                raise theme.ThemeError("choose a style or supply an appearance option")
            report = theme.apply(args.id, full=args.full, **options)
        return _appearance_report(report)
    except (theme.ThemeError, OSError, ValueError) as e:
        print(f"omh: {e}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="omh", description="ohmyhypr — AI native desktop")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("bar-config", help="print validated shell module lists")
    sub.add_parser("doctor", help="check dependencies and services")

    p_ctx = sub.add_parser("ctx", help="print the current desktop context as JSON")
    p_ctx.add_argument("--no-clipboard", action="store_true")

    search = sub.add_parser("search", help="search applications or windows locally")
    search.add_argument("query", nargs="?", default="")
    search.add_argument("--scope", choices=["apps", "windows", "all"], default="apps")
    search.add_argument("--limit", type=int, default=20)
    sub.add_parser("ai-info", help="list configured provider names and models without secrets")
    p_ask = sub.add_parser("ask", help="ask the desktop assistant")
    p_ask.add_argument("prompt", nargs="*")
    p_ask.add_argument("--stdin", action="store_true", help="read a single prompt line privately")
    p_ask.add_argument(
        "--jsonl", action="store_true", help="print one JSON object per text fragment"
    )
    for scope in assistant.SCOPES:
        p_ask.add_argument(
            "--" + scope, action="store_true", help=f"include {scope} for this request"
        )
    p_ask.add_argument("--allow-remote-context", action="store_true", help="allow this upload once")
    p_ask.add_argument("--provider", help="configured provider name")
    ctx = p_ask.add_mutually_exclusive_group()
    ctx.add_argument(
        "--context",
        dest="context",
        action="store_true",
        default=None,
        help="attach desktop context",
    )
    ctx.add_argument(
        "--no-context", dest="context", action="store_false", help="do not attach desktop context"
    )
    p_ask.add_argument(
        "--dry-run", action="store_true", help="print the request instead of sending"
    )

    p_theme = sub.add_parser("theme", help="list / apply desktop themes")
    th = p_theme.add_subparsers(dest="theme_cmd", required=True)
    th.add_parser("list", help="available themes").add_argument("--json", action="store_true")
    for name, help_text in (("preview", "read-only JSON preview"), ("apply", "save appearance")):
        change = th.add_parser(name, help=help_text)
        change.add_argument("id", nargs="?", help="style id; omit to adjust the active appearance")
        change.add_argument(
            "--full", action="store_true", help="also replace wallpapers and colors"
        )
        change.add_argument("--mode", choices=["auto", "dark", "light"])
        change.add_argument("--accent", help="auto, alternate or #RRGGBB")
        change.add_argument("--saturation", type=int, help="wallpaper saturation percent (0..200)")
        change.add_argument("--contrast", type=int, help="text contrast boost (100..160)")
        change.add_argument("--animation", choices=["smooth", "snappy", "none"])
        change.add_argument("--workspace", choices=["inherit", "smooth", "snappy", "none"])
        change.add_argument(
            "--duration", type=int, help="shell animation duration percent (0..200)"
        )
    th.add_parser("sync", help="retry reload and hooks for saved appearance")
    th.add_parser("current", help="print the applied theme id")
    th.add_parser("next", help="cycle to the next theme")

    p_wallpaper = sub.add_parser("wallpaper", help="set or inspect the wallpaper")
    wp = p_wallpaper.add_subparsers(dest="wallpaper_cmd", required=True)
    wp_set = wp.add_parser("set", help="set an image and derive desktop colors")
    wp_set.add_argument("--preview", action="store_true", help="preview without saving")
    wp_set.add_argument("path", help="local image path or file URL")
    wp_set.add_argument("--screen", help="target monitor name; omitted means all screens")
    wp_list = wp.add_parser("list", help="list configured wallpaper directory as JSON")
    wp_list.add_argument("--screen")
    wp_set.add_argument("--fit", choices=("cover", "contain", "center"))
    wp.add_parser("current", help="show current wallpaper")
    wp.add_parser("reset", help="restore the current theme's wallpaper and colors")

    p_palette = sub.add_parser("palette", help="inspect wallpaper-derived colors")
    pal = p_palette.add_subparsers(dest="palette_cmd", required=True)
    pal.add_parser("current", help="show current palette")
    p_extract = pal.add_parser("extract", help="preview colors without applying them")
    p_extract.add_argument("path", help="local image path or file URL")
    p_extract.add_argument("--light", action="store_true", help="generate colors for a light theme")
    pal.add_parser("apply", help="apply a palette JSON file").add_argument("path")

    sub.add_parser("lock", help="lock the session with hyprlock")
    sub.add_parser("daemon", help="run the optional omhd desktop service")
    quotas = sub.add_parser("quota", help="show AI subscription quotas as JSON")

    quotas.add_argument(
        "--set-deepseek-key", action="store_true", help="save a key from a hidden terminal prompt"
    )
    quotas.add_argument("--diagnose", action="store_true", help="only report provider status")
    quotas.add_argument("--timestamp", action="store_true", help="include query time")
    quotas.add_argument("--refresh", action="store_true", help="bypass service cache")
    sub.add_parser(
        "metrics", help="local CPU, memory, disk, temperature and network counters"
    ).add_argument("--watch", action="store_true")
    sub.add_parser("tray", help="recover active system tray items after the watcher starts")

    p_connectivity = sub.add_parser("connectivity", help="inspect or configure Wi-Fi and Bluetooth")
    con = p_connectivity.add_subparsers(dest="connectivity_cmd", required=True)
    con.add_parser("status", help="report adapter state and available devices as JSON")
    con_action = con.add_parser("action", help="control an adapter or connect a device")
    con_action.add_argument("kind", choices=("wifi", "bluetooth"))
    con_action.add_argument("operation", choices=("on", "off", "scan", "connect", "disconnect"))
    con_action.add_argument("target", nargs="?", default="")

    args = parser.parse_args(argv)
    # Manual locking must still work while the user is editing config.toml.
    if args.cmd == "lock":
        try:
            lockscreen.lock()
            return 0
        except OSError as e:
            print(f"omh: {e}", file=sys.stderr)
            return 1

    cfg = config.load()

    if args.cmd == "search":
        from . import daemon

        if len(args.query) > 512 or not 1 <= args.limit <= 100:
            parser.error("search requires a query up to 512 characters and a limit of 1..100")
        try:
            print(json.dumps(daemon.search(args.query, args.scope, args.limit), ensure_ascii=False))
            return 0
        except hypr.HyprError:
            print("omh: 无法读取当前窗口", file=sys.stderr)
            return 1
    if args.cmd == "ai-info":
        print(json.dumps(assistant.info(cfg), ensure_ascii=False))
        return 0
    if args.cmd == "bar-config":
        try:
            print(json.dumps(config.bar_layout(cfg)))
            return 0
        except ValueError as exc:
            print(f"omh: {exc}", file=sys.stderr)
            return 2
    if args.cmd == "metrics":
        return metrics.run(args.watch)
    if args.cmd in ("quota", "daemon"):
        from . import daemon

        if args.cmd == "daemon":
            daemon.main()
            return 0
        if args.set_deepseek_key:
            import getpass

            if not sys.stdin.isatty():
                print("Use an interactive terminal to enter the API key.", file=sys.stderr)
                return 2
            try:
                quota.save_deepseek_key(getpass.getpass("DeepSeek API key: ").strip())
            except (OSError, quota.ProviderError):
                print(
                    "Could not save DeepSeek key. Check key format and permissions.",
                    file=sys.stderr,
                )
                return 1
            print("DeepSeek key saved. Press R in the quota panel to refresh.")
            return 0
        if args.diagnose:
            data = quota.snapshot(cfg, diagnose=True)
        else:
            data = daemon.read(cfg, args.refresh, timestamp=args.timestamp)
        print(json.dumps(data, ensure_ascii=False))
        return 0
    if args.cmd == "tray":
        tray.recover()
        return 0
    if args.cmd == "connectivity":
        try:
            if args.connectivity_cmd == "status":
                print(json.dumps(connectivity.snapshot(), ensure_ascii=False))
            else:
                connectivity.action(args.kind, args.operation, args.target)
            return 0
        except connectivity.ConnectivityError as e:
            print(str(e), file=sys.stderr)
            return 1
    if args.cmd == "doctor":
        return doctor.run(cfg)
    if args.cmd == "ctx":
        print(json.dumps(context.snapshot(not args.no_clipboard), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "ask":
        if threading.current_thread() is not threading.main_thread():
            return cmd_ask(args, cfg)
        previous = signal.signal(signal.SIGTERM, assistant.stop)
        try:
            return cmd_ask(args, cfg)
        finally:
            signal.signal(signal.SIGTERM, previous)
    if args.cmd == "theme":
        return cmd_theme(args)
    try:
        if args.cmd == "wallpaper":
            if args.wallpaper_cmd == "set":
                result = wallpaper.set_wallpaper(
                    args.path, args.fit, args.screen, preview=args.preview
                )
                return _appearance_report(result)
            elif args.wallpaper_cmd == "list":
                print(json.dumps(wallpaper.catalog(cfg, args.screen), ensure_ascii=False))
            elif args.wallpaper_cmd == "reset":
                return _appearance_report(theme.reset_wallpaper())
            else:
                print(json.dumps((theme.current() or {}).get("wallpaper", {}), ensure_ascii=False))
            return 0
        if args.cmd == "palette":
            if args.palette_cmd == "current":
                result = palette.current() or {}
            elif args.palette_cmd == "apply":
                return _appearance_report(palette.apply_file(Path(args.path).expanduser()))
            else:
                result = palette.extract(wallpaper.image_path(args.path), not args.light)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
    except (wallpaper.WallpaperError, palette.PaletteError, theme.ThemeError, OSError) as e:
        print(f"omh: {e}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
