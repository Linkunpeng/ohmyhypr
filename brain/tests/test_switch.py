"""Run the switcher in a disposable checkout with a fake Hyprland."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class SwitchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        repo = self.home / 'my "checkout"'
        self.script = repo / "scripts/switch.sh"
        self.script.parent.mkdir(parents=True)
        shutil.copy2(Path(__file__).resolve().parents[2] / "scripts/switch.sh", self.script)
        example = repo / "hypr/lua/omh/local.example.lua"
        example.parent.mkdir(parents=True)
        example.write_text("return {}\n")

        self.config = self.home / "config home"
        self.target = self.config / "hypr/hyprland.lua"
        self.env = dict(
            HOME=str(self.home), XDG_CONFIG_HOME=str(self.config), PATH=f"{self.home}:/usr/bin:/bin"
        )
        fake = self.home / "Hyprland"
        fake.write_text(
            '#!/bin/sh\n[ "$1" = --verify-config ] || exit 1\necho "config ok"\nexit "${FAIL:-0}"\n'
        )
        fake.chmod(0o700)

    def switch(self, action, *, ok=True):
        result = subprocess.run([self.script, action], env=self.env, cwd=self.home, text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        return result.stdout

    def test_first_install_and_idempotence(self):
        self.assertEqual(self.switch("status").strip(), "disabled")
        self.assertFalse(self.config.exists())
        self.switch("enable")
        self.assertIn(r'my \"checkout\"/hypr/hyprland.lua', self.target.read_text())
        self.assertIn("already enabled", self.switch("enable"))
        self.assertIn("enabled", self.switch("status"))
        self.switch("disable")
        self.switch("disable")
        self.assertFalse(self.target.exists())

    def test_relative_and_dangling_links(self):
        self.target.parent.mkdir(parents=True)
        source = self.config / "dotfiles.lua"
        self.target.symlink_to("../dotfiles.lua")
        for dangling in (True, False):
            if not dangling:
                source.write_text("my config")
            self.switch("enable")
            self.assertFalse(self.target.is_symlink())
            self.assertEqual(source.exists(), not dangling)
            self.switch("disable")
            self.assertEqual(str(self.target.readlink()), "../dotfiles.lua")
            self.assertEqual(source.exists(), not dangling)
            if not dangling:
                self.assertEqual(source.read_text(), "my config")

    def test_restore_exact_backup_even_with_older_mtime(self):
        self.target.parent.mkdir(parents=True)
        for index in (2, 1):
            self.target.write_text(str(index))
            self.target.chmod(0o600)
            os.utime(self.target, (index, index))
            self.switch("enable")
            self.switch("disable")
            self.assertEqual(self.target.read_text(), str(index))
            self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(list(self.target.parent.glob("*.pre-ohmyhypr-*"))), 2)

    def test_failed_validation_and_missing_backup_leave_target_untouched(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("original")
        self.env["FAIL"] = "1"
        self.switch("enable", ok=False)
        self.assertEqual(self.target.read_text(), "original")
        del self.env["FAIL"]
        self.switch("enable")
        wrapper = self.target.read_text()
        next(self.target.parent.glob("*.pre-ohmyhypr-*")).unlink()
        self.target.with_name("hyprland.lua.pre-ohmyhypr-20000101-000000").write_text("stale")
        self.switch("disable", ok=False)
        self.assertEqual(self.target.read_text(), wrapper)
        self.assertFalse(list(self.target.parent.glob(".ohmyhypr.*")))

    def test_edited_wrapper_is_not_removed(self):
        self.switch("enable")
        edited = self.target.read_text() + "-- my changes\n"
        self.target.write_text(edited)
        self.switch("disable", ok=False)
        self.assertEqual(self.target.read_text(), edited)

    def test_legacy_wrapper_uses_timestamp_in_filename(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text('-- ohmyhypr:switch\ndofile("/path/hypr/hyprland.lua")\n')
        for index in (1, 2):
            backup = self.target.with_name(f"hyprland.lua.pre-ohmyhypr-20260101-00000{index}")
            backup.write_text(str(index))
            os.utime(backup, (3 - index, 3 - index))
        self.switch("disable")
        self.assertEqual(self.target.read_text(), "2")
