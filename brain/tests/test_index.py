"""Desktop search using disposable data directories and fake Hyprland sockets."""

import os
import socket
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from ohmyhypr import hypr, index


class IndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, clear=True, HOME=temp.name, PATH=temp.name,
                                     XDG_DATA_HOME=str(self.root / "user"),
                                     XDG_DATA_DIRS=str(self.root / "system"),
                                     XDG_CURRENT_DESKTOP="Hyprland", LANG="zh_CN.UTF-8",
                                     XDG_RUNTIME_DIR=temp.name, HYPRLAND_INSTANCE_SIGNATURE="test"))
        self.clients = self.enterContext(patch.object(hypr, "clients"))
        self.clients.return_value = [
            {"address": "0xa", "title": "测试", "class": "Editor", "workspace": {"name": "7"},
             "pid": 123, "mapped": True},
            {"address": "0xb", "title": "hidden", "mapped": False},
            {"address": "invalid", "title": "invalid address"},
        ]
        self.index = index.DesktopIndex()
        self.addCleanup(self.index.close)

    def desktop(self, ident, contents="", base="user"):
        file = self.root / base / "applications" / (ident + ".desktop")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("[Desktop Entry]\nType=Application\nExec=never-run %U\n"
                        f"Name={ident}\n{contents}\n", encoding="utf-8")
        return file

    def test_apps_respect_precedence_locale_and_visibility(self):
        self.desktop("org.editor", "Name[zh_CN]=编辑器\nKeywords[zh]=文本;代码;\nIcon=app")
        self.desktop("tools/Paint", "OnlyShowIn=Hyprland;")
        self.desktop("system", base="system")
        self.desktop("system", "Hidden=true")
        self.desktop("disabled", "NoDisplay=true")
        self.desktop("wrong", "OnlyShowIn=GNOME;")
        self.desktop("other", "NotShowIn=Hyprland;")
        self.desktop("missing", "TryExec=not-installed")
        self.desktop("broken").write_bytes(b"\xff")
        with patch.object(index, "_applications", wraps=index._applications) as scan:
            results = self.index.search("", "apps")
            self.assertEqual({app["id"] for app in results}, {"tools-Paint", "org.editor"})
            self.assertEqual(self.index.search("EDITOR 文本", "apps"), [
                {"kind": "app", "id": "org.editor", "icon": "app", "name": "编辑器"}])
            self.assertEqual(scan.call_count, 1)
            self.desktop("New")
            self.index._app_until = 0
            self.assertEqual(self.index.search("new", "apps")[0]["id"], "New")
            self.assertEqual(scan.call_count, 2)
        self.clients.assert_not_called()
        self.assertIsNone(self.index._thread)

    def test_scope_ranking_and_fallback(self):
        for name in ("A Editor", "Editor", "Editor Pro"):
            self.desktop(name)
        rows = self.index.search("editor", "apps", 2)
        self.assertEqual([app["name"] for app in rows], ["Editor", "Editor Pro"])
        self.assertEqual(self.index.search("", "windows", 0), [])
        with self.assertRaises(ValueError):
            self.index.search("", "unknown")
        self.clients.assert_not_called()
        self.assertEqual(self.index.search("", "windows"), [
            {"kind": "window", "title": "测试", "address": "0xa", "class": "Editor",
             "workspace": "7"}])
        self.assertEqual(len(self.index.search("EDITOR", "all")), 4)
        self.clients.side_effect = hypr.HyprError("disconnected")
        self.assertEqual(len(self.index.search("editor", "all")), 3)
        with self.assertRaises(hypr.HyprError):
            self.index.search("", "windows")

    def listen(self, session="test"):
        path = self.root / "hypr" / session / ".socket2.sock"
        path.parent.mkdir(parents=True)
        server = self.enterContext(socket.socket(socket.AF_UNIX))
        server.settimeout(1)
        server.bind(str(path))
        server.listen()
        return server

    def wait_until(self, condition):
        deadline = time.monotonic() + 2
        while not condition():
            if time.monotonic() >= deadline:
                self.fail("event watcher did not update")
            time.sleep(0.005)

    def test_events_disconnect_reconnect_and_shutdown(self):
        server = self.listen()
        clients = self.index.windows()
        peer = self.enterContext(server.accept()[0])
        clients[0]["workspace"]["name"] = "modified"
        self.assertEqual(self.index.windows()[0]["workspace"]["name"], "7")
        self.assertEqual(self.clients.call_count, 1)
        peer.sendall(b"windowtitle>>0xa\n")
        self.wait_until(lambda: self.index._clients is None)
        self.assertEqual(self.clients.call_count, 1)
        self.clients.return_value = []
        self.assertEqual(self.index.windows(), [])
        self.assertEqual(self.clients.call_count, 2)
        peer.close()
        self.wait_until(lambda: self.index._stream is None)
        self.index.windows()
        self.enterContext(server.accept()[0])
        self.assertEqual(self.clients.call_count, 3)
        self.index.close()
        self.assertIsNone(self.index._clients)
        self.assertFalse(self.index._thread.is_alive())

    def test_concurrent_queries_share_snapshot_and_failure_drops_it(self):
        server = self.listen()
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = list(workers.map(self.index.search, ["Editor"] * 8, ["windows"] * 8))
        self.assertEqual(self.clients.call_count, 1)
        self.assertTrue(all(rows[0]["address"] == "0xa" for rows in results))
        peer = self.enterContext(server.accept()[0])
        peer.sendall(b"closewindow>>a\n")
        self.wait_until(lambda: self.index._clients is None)
        self.clients.return_value = {"invalid": True}
        with self.assertRaises(hypr.HyprError):
            self.index.windows()
        self.assertIsNone(self.index._stream)
        self.assertIsNone(self.index._clients)

    def test_switch_session_and_expire_without_event(self):
        first, second = self.listen(), self.listen("second")
        self.index.windows()
        self.enterContext(first.accept()[0])
        self.clients.return_value = []
        os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = "second"
        with patch.object(index, "WINDOW_TTL", 0.05):
            self.assertEqual(self.index.windows(), [])
            self.enterContext(second.accept()[0])
            self.wait_until(lambda: self.index._stream is None)
        self.assertIsNone(self.index._clients)
        self.assertEqual(self.clients.call_count, 2)

    def test_no_event_socket_or_short_lived_usage(self):
        self.index.windows()
        self.index.windows()
        self.assertEqual(self.clients.call_count, 2)
        self.assertIsNone(self.index._clients)
        self.listen()
        direct = index.DesktopIndex(watch=False)
        self.addCleanup(direct.close)
        self.assertEqual(direct.windows(), self.clients.return_value)
        self.assertIsNone(direct._thread)
        self.assertIsNone(direct._clients)
