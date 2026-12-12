"""Optional local quota service. No client-supplied commands or configuration."""

import fcntl
import json
import os
import socket
import socketserver
import stat
import threading
import time
from pathlib import Path

from . import config, quota


def endpoint():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        raise OSError("XDG_RUNTIME_DIR required")
    directory = Path(runtime)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OSError("expected a private runtime directory")
    return str(directory / "omhd-v1.sock")


class Cache:
    def __init__(self):
        self.lock = threading.Lock()
        self.until = 0
        self.settings = None
        self.data = []

    def read(self, refresh):
        with self.lock:
            cfg = config.load()
            revisions = []
            for path in quota.key_files(cfg):
                try:
                    revisions.append(path.lstat().st_ctime_ns)
                except OSError:
                    revisions.append(None)
            settings = (cfg.get("quota"), revisions)
            if refresh or settings != self.settings or time.monotonic() >= self.until:
                self.data = quota.snapshot(cfg)
                self.updated = time.time()
                self.settings = settings
                self.until = time.monotonic() + 120 if self.data else 0
            return {"providers": self.data, "updated": self.updated}


class Handler(socketserver.StreamRequestHandler):
    timeout = 2

    def handle(self):
        request = self.rfile.readline(32)
        if request in (b"quota\n", b"refresh\n"):
            data = self.server.cache.read(request == b"refresh\n")
            self.wfile.write(json.dumps(data).encode() + b"\n")


def main():
    path = endpoint()
    with open(path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        Path(path).unlink(missing_ok=True)
        with socketserver.ThreadingUnixStreamServer(path, Handler) as server:
            server.cache = Cache()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                Path(path).unlink(missing_ok=True)


def read(cfg, refresh=False, *, timestamp=False):
    # A terminal may use a different account from the desktop. Never send its key over IPC.
    if os.environ.get("DEEPSEEK_API_KEY"):
        rows = quota.snapshot(cfg)
        return {"providers": rows, "updated": time.time()} if timestamp else rows
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(0.25)
        try:
            client.connect(endpoint())
        except OSError:
            rows = quota.snapshot(cfg)
            return {"providers": rows, "updated": time.time()} if timestamp else rows
        # Once submitted, avoid duplicating expensive provider calls on timeout.
        try:
            client.settimeout(25)
            client.sendall(b"refresh\n" if refresh else b"quota\n")
            with client.makefile("rb") as stream:
                data = json.loads(stream.readline(4 * 1024 * 1024))
                if isinstance(data, dict) and isinstance(data.get("providers"), list):
                    return data if timestamp else data["providers"]
                return []
        except (OSError, ValueError):
            return []
