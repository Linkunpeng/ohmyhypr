"""Wallpaper, color, and manual lock tests without touching the live session."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ohmyhypr import cli, lockscreen, palette, paths, theme, wallpaper


def rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


class PaletteTests(unittest.TestCase):
    def test_generated_colors_have_readable_contrast(self):
        pixels = bytes([220, 50, 30] * 400 + [25, 100, 190] * 100 + [210, 210, 210] * 100)
        for dark in (True, False):
            colors = palette.from_pixels(pixels, dark)
            for key in ("fg", "muted", "accent", "accent_alt", "urgent"):
                self.assertGreaterEqual(
                    palette.contrast(rgb(colors[key]), rgb(colors["surface"])), 4.49, key
                )
            self.assertEqual(colors["border_active"], colors["accent"])

    def test_auto_brightness_and_accent_contrast(self):
        for value, dark in [(15, True), (245, False)]:
            result = palette.from_pixels(bytes([value] * 300), preferences={
                "mode": "auto", "accent": "#ff0000", "contrast": 160,
            })
            self.assertEqual(rgb(result["bg"])[0] < 128, dark)
            self.assertGreaterEqual(
                palette.contrast(rgb(result["accent"]), rgb(result["surface"])), 4.49
            )

    def test_invalid_pixels_fail(self):
        with self.assertRaises(palette.PaletteError):
            palette.from_pixels(b'')

    def test_bar_opacity_adapts_to_wallpaper_contrast(self):
        bright = palette.from_pixels(bytes([248, 248, 248] * 100), dark=True)
        dark = palette.from_pixels(bytes([8, 8, 8] * 100), dark=True)
        self.assertEqual(dark["bar_opacity"], palette.BAR_OPACITY_MIN)
        self.assertGreater(bright["bar_opacity"], dark["bar_opacity"])
        background = palette._mix((248, 248, 248), rgb(bright["bg"]), bright["bar_opacity"])
        self.assertGreaterEqual(palette.contrast(rgb(bright["fg"]), background), 4.5)

        # Only the pixels behind the bar decide its opacity.
        edge_dark = palette.from_pixels(
            bytes([248, 248, 248] * 100), dark=True, bar_data=bytes([8, 8, 8] * 10)
        )
        self.assertEqual(edge_dark["bar_opacity"], palette.BAR_OPACITY_MIN)

        light_theme = palette.from_pixels(bytes([8, 8, 8] * 100), dark=False)
        background = palette._mix((8, 8, 8), rgb(light_theme["bg"]), light_theme["bar_opacity"])
        self.assertGreaterEqual(palette.contrast(rgb(light_theme["fg"]), background), 4.5)


class SessionProbeTests(unittest.TestCase):
    def test_failed_session_probe_reports_saved_and_still_runs_hooks(self):
        for failure in (
            subprocess.TimeoutExpired("repl", 3),
            PermissionError(),
            FileNotFoundError(),
            subprocess.CompletedProcess("repl", 1),
        ):
            with (
                self.subTest(failure=failure),
                patch.dict(os.environ, OHMYHYPR_ROOT="/test"),
                patch.object(
                    subprocess, "run", side_effect=[failure, subprocess.CompletedProcess("hook", 0)]
                ),
            ):
                result = theme._sync({"id": "test", "hooks": {"apply": ["hook"]}})
                self.assertTrue(result["saved"])
                self.assertIn("hyprland_error", result)
                self.assertEqual(result["hooks"], [{"index": 1, "rc": 0}])

    def test_offline_and_foreign_sessions_skip_reload(self):
        with (
            patch.dict(os.environ, OHMYHYPR_ROOT=""),
            patch.object(subprocess, "run", side_effect=FileNotFoundError()),
        ):
            self.assertNotIn("hyprland_error", theme._sync({"id": "test"}))
        with patch.dict(os.environ, OHMYHYPR_ROOT="/stale"), patch.object(
            subprocess, "run", return_value=subprocess.CompletedProcess("repl", 0, "nil")
        ) as probe:
            self.assertEqual(theme._sync({"id": "test"})["hyprland"], "skipped")
            probe.assert_called_once()


class LockscreenTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(paths, "RUNTIME", root / "runtime"))
        self.enterContext(patch.object(paths, "LOCK_CONFIG", root / "state" / "hyprlock.conf"))
        self.enterContext(patch.object(cli.config, "CONFIG_PATH", root / "config.toml"))
        self.launch = self.enterContext(patch.object(os, "execvp"))

    def test_lock_starts_hyprlock_with_private_config(self):
        self.assertEqual(cli.main(["lock"]), 0)
        self.launch.assert_called_once_with(
            "hyprlock", ["hyprlock", "--no-fade-in", "--config", str(paths.LOCK_CONFIG)]
        )
        self.assertEqual(paths.LOCK_CONFIG.stat().st_mode & 0o777, 0o600)
        config = paths.LOCK_CONFIG.read_text(encoding="utf-8")
        self.assertEqual(config, lockscreen.lock_config())
        self.assertIn("path = screenshot", config)
        self.assertIn("blur_passes = 3", config)
        self.assertIn("blur_size = 8", config)

    def test_lock_ignores_invalid_desktop_settings(self):
        cli.config.CONFIG_PATH.write_text("[broken")
        self.assertEqual(cli.main(["lock"]), 0)
        self.launch.assert_called_once()

    def test_failed_replace_keeps_previous_config_and_allows_retry(self):
        dest = paths.LOCK_CONFIG
        dest.parent.mkdir()
        dest.write_text("previous")
        with patch.object(os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                lockscreen.lock()
        self.launch.assert_not_called()
        self.assertEqual(dest.read_text(), "previous")
        self.assertEqual(list(dest.parent.iterdir()), [dest])
        lockscreen.lock()
        self.launch.assert_called_once()
        self.assertEqual(dest.read_text(), lockscreen.lock_config())


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        fixture = root / "config" / "themes" / "test-theme" / "theme.toml"
        fixture.parent.mkdir(parents=True)
        fixture.write_text('[meta]\nname = "Test theme"\n[wallpaper]\npath = ""\n')
        self.patches = [
            patch.dict(os.environ, XDG_RUNTIME_DIR=str(root)),
            patch.object(paths, "STATE", root),
            patch.object(paths, "THEME_JSON", root / "theme.json"),
            patch.object(paths, "THEME_LUA", root / "theme.lua"),
            patch.object(paths, "PALETTE_JSON", root / "palette.json"),
            patch.object(paths, "CONFIG", root / "config"),
            patch.object(theme, "in_ohmyhypr_session", return_value=False),
        ]
        for item in self.patches:
            item.start()
        self.image = root / "wall #1.ppm"
        self.image.write_bytes(b"P6\n4 4\n255\n" + bytes([220, 40, 30] * 12 + [20, 100, 180] * 4))

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_wallpaper_changes_shared_palette_and_preserves_shape(self):
        self.assertEqual(theme.apply("test-theme")["theme"], "test-theme")
        before = theme.current()
        report = wallpaper.set_wallpaper(self.image.as_uri())
        after = theme.current()
        standalone = palette.current()
        self.assertEqual(report["wallpaper"], str(self.image))
        self.assertEqual(after["wallpaper"]["path"], str(self.image))
        self.assertEqual(after["shape"], before["shape"])
        self.assertEqual(after["palette_source"], "wallpaper")
        self.assertEqual(standalone["colors"], after["palette"])
        self.assertEqual(standalone["rev"], after["rev"])
        self.assertIn(after["palette"]["accent"][1:] + "ff", paths.THEME_LUA.read_text())

    def test_preview_matches_apply_without_publishing_or_running_hooks(self):
        fixture = theme.find("test-theme")
        fixture.write_text(f'[wallpaper]\npath = "{self.image}"\n[hooks]\napply = ["example"]\n')
        colors = palette.from_pixels(bytes([35, 100, 160] * 64))
        with patch.object(palette, "extract", return_value=colors), patch.object(
            theme.subprocess, "run"
        ) as run:
            result = theme.preview("test-theme")
            run.assert_not_called()
            self.assertNotIn("hooks", result)
            for path in (paths.THEME_JSON, paths.THEME_LUA, paths.PALETTE_JSON):
                self.assertFalse(path.exists())
            run.return_value.returncode = 0
            theme.apply("test-theme")
            run.assert_called_once()
        self.assertEqual(result["palette_source"], "wallpaper")
        self.assertEqual(result["palette"], theme.current()["palette"])

    def test_any_rename_failure_rolls_back_before_sync(self):
        files = [paths.THEME_LUA, paths.PALETTE_JSON, paths.THEME_JSON]
        replace = os.replace
        for first in (True, False):
            if not first:
                theme.apply("test-theme")
            before = {f: f.read_bytes() for f in files if f.exists()}
            for failed in files:
                def inject(src, dest, fail=failed):
                    if dest == fail:
                        raise OSError("disk full")
                    replace(src, dest)

                with (
                    self.subTest(first=first, failed=failed),
                    patch.object(os, "replace", inject),
                    patch.object(theme, "_sync") as sync,
                ):
                    with self.assertRaisesRegex(OSError, "disk full"):
                        theme.apply("glass")
                    sync.assert_not_called()
                    self.assertEqual(before, {f: f.read_bytes() for f in files if f.exists()})
                    self.assertFalse((paths.STATE / ".appearance-pending").exists())

    def test_next_writer_recovers_interrupted_publication(self):
        theme.apply("test-theme")
        original_lua = paths.THEME_LUA.read_bytes()
        original_palette = paths.PALETTE_JSON.read_bytes()
        replace = os.replace

        def interrupt(src, dest):
            if dest == paths.THEME_JSON:
                raise InterruptedError()
            replace(src, dest)

        with patch.object(os, "replace", interrupt), patch.object(theme, "_recover"), \
                self.assertRaises(InterruptedError):
            theme.apply("glass")
        self.assertNotEqual(paths.THEME_LUA.read_bytes(), original_lua)
        with theme.state_lock():
            self.assertEqual(paths.THEME_LUA.read_bytes(), original_lua)
            self.assertEqual(paths.PALETTE_JSON.read_bytes(), original_palette)

    def test_sync_failure_and_retry_without_new_revision(self):
        fixture = theme.find("test-theme")
        fixture.write_text('[hooks]\napply=["slow", "fail"]\n')
        with patch.object(theme, "in_ohmyhypr_session", return_value=True), \
                patch.object(theme.subprocess, "run", side_effect=[
                    subprocess.TimeoutExpired("reload", 8), subprocess.TimeoutExpired("slow", 30),
                    subprocess.CompletedProcess("fail", 3)]) as run:
            report = theme.apply("test-theme")
        self.assertTrue(report["saved"])
        self.assertEqual(run.call_count, 3)
        self.assertEqual(report["hyprland_error"], "TimeoutExpired")
        self.assertEqual([h["rc"] for h in report["hooks"]], [-1, 3])
        before = theme.current()
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            self.assertEqual(cli._appearance_report(report), 1)
            self.assertIn("已保存", err.getvalue())
        with patch.object(
            theme.subprocess, "run", return_value=subprocess.CompletedProcess("ok", 0)
        ):
            self.assertTrue(theme.sync()["saved"])
        self.assertEqual(theme.current(), before)

    def test_style_keeps_all_wallpapers_and_palette_even_when_file_is_missing(self):
        theme.apply("test-theme")
        with patch.object(wallpaper, "monitors", return_value=[{"name": "A"}]), \
                patch.object(palette, "extract", return_value=palette.from_pixels(b"abc")):
            wallpaper.set_wallpaper(str(self.image), "contain", "A")
        before = theme.current()
        self.image.unlink()
        with patch.object(palette, "extract", side_effect=AssertionError("unexpected extraction")):
            candidate = theme.preview("glass")
            theme.apply("glass")
        after = theme.current()
        for key in ("wallpaper", "wallpapers", "palette", "palette_source"):
            self.assertEqual(candidate[key], before[key])
            self.assertEqual(after[key], before[key])
        self.assertEqual(after["palette_wallpaper"], before["palette_wallpaper"])
        self.assertEqual(after["shape"]["radius"], 18)
        self.assertEqual(after["effects"]["panel_opacity"], 0.65)
        self.assertEqual(after["meta"]["dark"], before["meta"]["dark"])
        self.assertNotIn("wallpapers", theme.preview("test-theme", full=True))
        theme.apply("test-theme", full=True)
        self.assertNotIn("wallpapers", theme.current())

    def test_adjust_motion_without_a_theme_file(self):
        theme.apply("test-theme")
        before = theme.current()
        theme.find("test-theme").unlink()
        theme.apply(None, duration=45, animation="snappy", workspace="none")
        now = theme.current()
        for key in ("palette", "shape", "wallpaper", "id"):
            self.assertEqual(now[key], before[key])
        self.assertEqual(now["motion"]["percent"], 45)
        self.assertEqual(now["effects"]["workspace"], "none")
        self.assertEqual(now["effects"]["animation"], "snappy")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_wallpaper_preview_preferences_and_reset(self):
        theme.apply("test-theme")
        original = theme.current()
        with patch.object(
            theme, "state_lock", side_effect=AssertionError("preview must not write")
        ):
            candidate = wallpaper.set_wallpaper(str(self.image), preview=True)
        self.assertEqual(original, theme.current())
        wallpaper.set_wallpaper(str(self.image))
        self.assertEqual(candidate["palette"], theme.current()["palette"])
        theme.apply(None, mode="light", saturation=0, contrast=130)
        state = theme.current()
        self.assertFalse(state["meta"]["dark"])
        self.assertEqual(len(set(rgb(state["palette"]["accent"]))), 1)
        wallpaper.set_wallpaper(str(self.image))
        self.assertEqual(theme.current()["palette"], state["palette"])
        self.assertEqual(theme.current()["shape"], original["shape"])
        theme.apply(None, duration=50)
        theme.reset_wallpaper()
        self.assertEqual(theme.current()["motion"]["percent"], 50)
        self.assertEqual(theme.current()["wallpaper"], original["wallpaper"])

    def test_preview_fit_save_use_one_sample_and_replace_invalidates(self):
        theme.apply("test-theme")
        pixels = b"abc\xff" * (64 * 64)
        with patch.object(palette.subprocess, "run", return_value=subprocess.CompletedProcess(
                "ffmpeg", 0, pixels)) as decode:
            wallpaper.set_wallpaper(str(self.image), preview=True)
            wallpaper.set_wallpaper(str(self.image), "contain", preview=True)
            wallpaper.set_wallpaper(str(self.image), "contain")
            theme.preview(None, mode="light")
            self.assertEqual(decode.call_count, 1)
            self.image.write_bytes(b"new")
            palette.extract(self.image)
            self.assertEqual(decode.call_count, 2)
            cache = palette._sample_path(self.image)
            self.assertEqual(cache.stat().st_mode & 0o777, 0o600)
            cache.write_bytes(b"truncated")
            palette.extract(self.image)
            self.assertEqual(decode.call_count, 3)
            with patch.dict(os.environ, XDG_RUNTIME_DIR=""):
                palette.extract(self.image)
            self.assertEqual(decode.call_count, 4)

    def test_sample_cache_is_bounded(self):
        with patch.object(palette, "CACHE_LIMIT", 2), patch.object(
                palette.subprocess, "run", return_value=subprocess.CompletedProcess(
                    "ffmpeg", 0, b"abc\xff" * (64 * 64))):
            for i in range(4):
                self.image.write_bytes(b"x" * i)
                palette._sample(self.image)
            cache = palette._sample_path(self.image).parent
            self.assertEqual(len(list(cache.iterdir())), 2)

    def test_bad_color_settings_do_not_publish(self):
        theme.apply("test-theme")
        before = theme.current()
        for edits in (
            dict(saturation=-1),
            dict(contrast=300),
            dict(accent="bad"),
            dict(duration=-2),
        ):
            with self.assertRaises(theme.ThemeError):
                theme.apply(None, **edits)
        self.assertEqual(theme.current(), before)

    def test_failed_extraction_preserves_existing_state(self):
        theme.apply("test-theme")
        old = {p: p.read_bytes() for p in (paths.THEME_JSON, paths.THEME_LUA, paths.PALETTE_JSON)}
        with patch.object(palette, "extract", side_effect=palette.PaletteError("bad image")):
            with self.assertRaises(wallpaper.WallpaperError):
                wallpaper.set_wallpaper(str(self.image))
        self.assertEqual(old, {p: p.read_bytes() for p in old})

    def test_palette_can_be_applied_without_changing_wallpaper_or_shape(self):
        theme.apply("test-theme")
        before = theme.current()
        colors = palette.from_pixels(bytes([30, 170, 60] * 30))
        file = paths.STATE / "colors.json"
        file.write_text(json.dumps(colors))
        palette.apply_file(file)
        after = theme.current()
        self.assertEqual(after["wallpaper"], before["wallpaper"])
        self.assertEqual(after["shape"], before["shape"])
        self.assertEqual(after["palette"]["accent"], colors["accent"])
        self.assertEqual(after["palette"]["bar_opacity"], colors["bar_opacity"])
        self.assertEqual(palette.current()["source"], "file")

    def test_bad_file_urls_are_rejected(self):
        with self.assertRaises(wallpaper.WallpaperError):
            wallpaper.image_path("file://other-host/tmp/image.png")

    def test_target_screen_keeps_other_screens_wallpaper(self):
        theme.apply("test-theme")
        before = theme.current()["wallpaper"]
        colors = palette.from_pixels(bytes([20, 100, 180] * 20))
        with (
            patch.object(
                wallpaper,
                "monitors",
                return_value=[{"name": "screen-a", "focused": True}, {"name": "screen-b"}],
            ),
            patch.object(palette, "extract", return_value=colors),
        ):
            wallpaper.set_wallpaper(str(self.image), screen="screen-a")
            state = theme.current()
            self.assertEqual(state["wallpaper"], before)
            self.assertEqual(state["wallpapers"]["screen-a"]["path"], str(self.image))
            self.assertNotIn("screen-b", state["wallpapers"])
            self.assertEqual(palette.current()["wallpaper"], str(self.image))
            with self.assertRaises(wallpaper.WallpaperError):
                wallpaper.set_wallpaper(str(self.image), screen="missing")

    def test_catalog_reads_configured_directory_and_encodes_urls(self):
        image = paths.STATE / "a # image.PNG"
        image.touch()
        (paths.STATE / "ignore.txt").touch()
        with patch.object(
            wallpaper, "monitors", return_value=[{"name": "screen-a", "focused": True}]
        ):
            result = wallpaper.catalog({"wallpaper": {"directory": str(paths.STATE)}})
        self.assertEqual(result["screen"], "screen-a")
        self.assertEqual(len(result["items"]), 1)
        self.assertIn("%23", result["items"][0]["url"])

    def test_theme_palette_fallback_when_extraction_fails(self):
        resolved = theme.resolve("test-theme")
        resolved["wallpaper"]["path"] = str(self.image)
        with (
            patch.object(theme, "resolve", return_value=resolved),
            patch.object(
                palette, "extract", side_effect=palette.PaletteError("ffmpeg unavailable")
            ),
        ):
            result = theme.apply("test-theme")
        self.assertIn("theme colors", result["warning"])
        self.assertEqual(json.loads(paths.PALETTE_JSON.read_text())["source"], "theme")


if __name__ == "__main__":
    unittest.main()


class ControlThemeTests(unittest.TestCase):
    def test_defaults_overrides_and_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "theme.toml"
            with patch.object(theme, "find", return_value=path):
                path.write_text("[controls]\nduration_ms = 0\n")
                controls = theme.resolve("demo")["controls"]
                self.assertEqual(controls["height"], 30)
                self.assertEqual(controls["duration_ms"], 0)
                for value in ("height = 0", "padding = true", "radius = 30", "duration_ms = -1"):
                    with self.subTest(value=value), self.assertRaises(theme.ThemeError):
                        path.write_text("[controls]\n" + value)
                        theme.resolve("demo")

    def test_spacing_and_motion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "theme.toml"
            with patch.object(theme, "find", return_value=path):
                path.write_text("[spacing]\nsection = 6\n[motion]\npercent = 0\n")
                result = theme.resolve("demo")
                self.assertEqual(result["spacing"], {"panel": 18, "section": 6, "item": 8})
                self.assertEqual(result["motion"]["percent"], 0)
                for value in ("spacing = 4", "spacing.panel = 60", "spacing.item = true",
                              "motion.percent = -1", "motion.percent = 201"):
                    with self.subTest(value=value), self.assertRaises(theme.ThemeError):
                        path.write_text(value)
                        theme.resolve("demo")
