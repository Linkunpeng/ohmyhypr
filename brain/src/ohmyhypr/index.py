"""On-demand local desktop search. No launch commands or window titles on disk."""

from __future__ import annotations

import configparser
import copy
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from contextlib import suppress
from pathlib import Path

from . import hypr

APP_TTL = 30
WINDOW_TTL = 5


def _app_dirs() -> list[Path]:
    user = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(d) / "applications" for d in [user, *system.split(":")] if d.startswith("/")]


def _locales() -> list[str]:
    name = os.getenv("LC_ALL") or os.getenv("LC_MESSAGES") or os.getenv("LANG", "")
    locale, _, modifier = name.partition("@")
    locale = locale.split(".")[0]
    variants = [locale, locale.split("_")[0]]
    return ([f"{v}@{modifier}" for v in variants] if modifier else []) + variants


def _applications(dirs: list[Path], locales: list[str], desktop: str) -> list[dict]:
    entries, seen = [], set()
    desktops = set(desktop.split(":")) - {""}
    for root in dirs:
        for path in sorted(root.rglob("*.desktop")):
            # The first data directory wins, even if it hides a system entry.
            ident = "-".join(path.relative_to(root).with_suffix("").parts)
            if ident in seen or not path.is_file():
                continue
            seen.add(ident)
            parser = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=False)
            parser.optionxform = str
            try:
                with path.open(encoding="utf-8") as stream:
                    parser.read_file(stream)
                item = parser["Desktop Entry"]
            except (OSError, UnicodeError, configparser.Error, KeyError):
                continue
            only = item.get("OnlyShowIn")
            dbus = item.get("DBusActivatable", "").lower() == "true"
            if (item.get("Type") != "Application" or not item.get("Name")
                    or item.get("Hidden", "").lower() == "true"
                    or item.get("NoDisplay", "").lower() == "true"
                    or (only is not None and not desktops.intersection(only.split(";")))
                    or desktops.intersection(item.get("NotShowIn", "").split(";"))
                    or (item.get("TryExec") and not shutil.which(item["TryExec"]))
                    or (not item.get("Exec") and not dbus)):
                continue
            name = next((item[f"Name[{lang}]"] for lang in locales if item.get(f"Name[{lang}]")),
                        item["Name"])
            terms = [item["Name"], item.get("GenericName", ""), item.get("Keywords", "")]
            terms.extend(item.get(f"Keywords[{lang}]", "") for lang in locales)
            entries.append({"kind": "app", "id": ident, "name": name,
                            "icon": item.get("Icon", ""), "_terms": " ".join(terms)})
    return entries


def _event_path() -> str | None:
    base = os.environ.get("XDG_RUNTIME_DIR", "")
    session = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    if not base.startswith("/") or session in ("", ".", "..") or "/" in session:
        return None
    return str(Path(base) / "hypr" / session / ".socket2.sock")


class DesktopIndex:
    """Cache windows only while a session's event connection is alive."""

    def __init__(self, watch: bool = True):
        self._watch = watch
        self._apps_lock = threading.Lock()
        self._app_key = None
        self._apps: list[dict] = []
        self._app_until = 0.0
        self._lock = threading.Lock()
        self._stream: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._session: str | None = None
        self._clients: list[dict] | None = None
        self._until = 0.0

    def _disconnect(self) -> None:
        self._clients = None
        if self._stream:
            with suppress(OSError):
                self._stream.shutdown(socket.SHUT_RDWR)
            self._stream.close()
            self._stream = None

    def _events(self, stream: socket.socket) -> None:
        # Any bytes invalidate the snapshot. Never parse or retain event payloads.
        # Disconnect after a short idle period. The next explicit query resubscribes.
        try:
            while True:
                with self._lock:
                    if self._stream is not stream:
                        return
                    remaining = self._until - time.monotonic()
                    if remaining <= 0:
                        break
                stream.settimeout(remaining)
                try:
                    if not stream.recv(65536):
                        break
                except TimeoutError:
                    continue
                with self._lock:
                    if self._stream is stream:
                        self._clients = None
        except OSError:
            pass
        finally:
            with self._lock:
                if self._stream is stream:
                    self._disconnect()

    def _connect(self, path: str) -> None:
        stream = socket.socket(socket.AF_UNIX)
        try:
            stream.settimeout(0.1)
            stream.connect(path)
        except OSError:
            stream.close()
            return
        self._stream = stream
        self._thread = threading.Thread(target=self._events, args=(stream,), daemon=True)
        self._thread.start()

    def close(self) -> None:
        with self._lock:
            self._watch = False
            self._disconnect()
            thread = self._thread
        if thread:
            thread.join(timeout=1)

    def windows(self) -> list[dict]:
        with self._lock:
            session = _event_path() if self._watch else None
            if self._session != session or time.monotonic() >= self._until:
                self._disconnect()
                self._session = session
            if session and not self._stream:
                self._connect(session)
            if self._clients is None:
                try:
                    clients = hypr.clients()
                    if not isinstance(clients, list) or any(
                            not isinstance(w, dict) for w in clients):
                        raise ValueError
                except (hypr.HyprError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
                    self._disconnect()
                    raise hypr.HyprError("cannot read Hyprland windows") from exc
                if not self._stream:
                    return clients
                self._clients = clients
                self._until = time.monotonic() + WINDOW_TTL
            return copy.deepcopy(self._clients)

    def _entries(self) -> list[dict]:
        key = (_app_dirs(), _locales(), os.getenv("XDG_CURRENT_DESKTOP", "Hyprland"))
        with self._apps_lock:
            if key != self._app_key or time.monotonic() >= self._app_until:
                self._apps = _applications(*key)
                self._app_key = key
                self._app_until = time.monotonic() + APP_TTL
            return self._apps

    def search(self, query: str, scope: str, limit: int = 20) -> list[dict]:
        if scope not in ("apps", "windows", "all"):
            raise ValueError("scope must be apps, windows or all")
        if limit <= 0:
            return []
        rows = []
        if scope != "windows":
            rows.extend(self._entries())
        if scope != "apps":
            try:
                windows = self.windows()
            except hypr.HyprError:
                if scope == "windows":
                    raise
                windows = []
            for win in windows:
                address = win.get("address")
                if (not win.get("mapped", True) or win.get("hidden")
                        or not re.fullmatch(r"0x[0-9a-fA-F]+", str(address))):
                    continue
                ws = win.get("workspace") or {}
                rows.append({"kind": "window", "address": address,
                             "title": str(win.get("title") or ""),
                             "class": str(win.get("class") or ""),
                             "workspace": str(ws.get("name", "") if isinstance(ws, dict) else "")})

        text = query.strip().casefold()
        words = text.split()
        matches = []
        for row in rows:
            label = (row.get("name") or row.get("title") or "").casefold()
            alias = (row.get("id") or row.get("class") or "").casefold()
            haystack = " ".join((label, alias, row.get("_terms", "").casefold()))
            if all(word in haystack for word in words):
                score = (text not in (label, alias), not label.startswith(text),
                         not alias.startswith(text), text not in label, label)
                matches.append((score, row))
        matches.sort(key=lambda item: item[0])
        return [{k: v for k, v in row.items() if k != "_terms"} for _, row in matches[:limit]]
