"""Optional desktop search, streaming questions and quota service for a single user."""

import fcntl
import json
import multiprocessing
import os
import signal
import socket
import socketserver
import stat
import threading
import time
from contextlib import suppress
from multiprocessing.connection import wait
from pathlib import Path

from . import assistant, config, providers, quota
from .index import DesktopIndex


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


MAX_LINE = 256 * 1024


def _session() -> dict:
    return {"session": os.getenv("HYPRLAND_INSTANCE_SIGNATURE", ""),
            "display": os.getenv("WAYLAND_DISPLAY", "")}


def _answer(output, cfg, name, conversation):
    """A cancellable worker keeps a stalled HTTP read out of the request thread."""
    signal.signal(signal.SIGTERM, assistant.stop)
    with output:
        try:
            for text in assistant.stream(cfg, name, conversation):
                output.send({"text": text})
            output.send({"done": True})
        except providers.ProviderError as exc:
            output.send({"error": str(exc)})
        except Exception:
            # Never log model responses, prompts, credentials or desktop data.
            output.send({"error": "模型服务请求失败"})
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_DFL)


class Handler(socketserver.StreamRequestHandler):
    timeout = 3

    def send(self, value):
        self.wfile.write(json.dumps(value, ensure_ascii=False).encode() + b"\n")

    def line(self):
        line = self.rfile.readline(MAX_LINE + 1)
        if len(line) > MAX_LINE or not line.endswith(b"\n"):
            raise ValueError
        return line

    def handle(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except Exception as exc:
            # Raw exceptions may include private desktop values.
            error = (
                str(exc) if isinstance(exc, providers.ProviderError) else "本地服务请求无效或不可用"
            )
            with suppress(OSError):
                self.send({"error": error})

    def dispatch(self):
        raw = self.line()
        if raw in (b"quota\n", b"refresh\n"):  # compatible with existing clients
            self.send(self.server.cache.read(raw == b"refresh\n"))
            return
        if json.loads(raw) != {"method": "hello"}:
            raise ValueError
        self.send({"ready": True, **_session()})
        request = json.loads(self.line())
        method = request["method"]
        if method == "search":
            query, scope = request["query"], request["scope"]
            limit = request.get("limit", 20)
            if (
                not isinstance(query, str)
                or len(query) > 512
                or type(limit) is not int
                or not 1 <= limit <= 100
            ):
                raise ValueError
            self.send({"results": self.server.index.search(query, scope, limit)})
        elif method == "ask":
            if not self.server.slots.acquire(blocking=False):
                self.send({"error": "正在处理其他问题，请稍后重试"})
                return
            try:
                self.ask(request)
            finally:
                self.server.slots.release()
        elif method == "quota":
            self.send(self.server.cache.read(request.get("refresh") is True))
        else:
            raise ValueError

    def ask(self, request):
        name, prompt = request["provider"], request["prompt"]
        scopes = request.get("scopes", [])
        if (not isinstance(name, str) or not name or not isinstance(prompt, str)
                or not prompt.strip() or len(prompt) > assistant.MAX_PROMPT
                or not isinstance(scopes, list) or len(scopes) > len(assistant.SCOPES)
                or any(scope not in assistant.SCOPES for scope in scopes)):
            raise ValueError
        cfg = config.load()
        provider = assistant.authorize(
            cfg, name, scopes, request.get("allow_remote_context") is True
        )
        env = provider.get("api_key_env")
        if env and not os.getenv(env):
            # The interactive desktop may have a key missing in the systemd environment.
            self.send({"direct": True})
            return
        if wait([self.connection], 0):
            return
        conversation = assistant.messages(prompt, scopes, clients=self.server.index.windows)
        if wait([self.connection], 0):
            return  # Cancelled during a slow clipboard read or compositor query.
        selected = {"providers": {name: provider}, "gpu_keeper": cfg.get("gpu_keeper", {})}
        self.run_worker(selected, name, conversation, provider.get("timeout", 120))

    def run_worker(self, cfg, name, conversation, timeout):
        ctx = multiprocessing.get_context("spawn")
        receiver, sender = ctx.Pipe(duplex=False)
        with receiver, sender:
            worker = ctx.Process(target=self.server.worker, args=(sender, cfg, name, conversation),
                                 daemon=True)
            worker.start()
            sender.close()
            try:
                deadline = time.monotonic() + timeout
                while True:
                    # One request per connection. Closing it cancels even a blocked first token.
                    remaining = deadline - time.monotonic()
                    ready = wait([receiver, self.connection], remaining) if remaining > 0 else []
                    if self.connection in ready:
                        return
                    if not ready:
                        self.send({"error": "模型请求超时"})
                        return
                    event = receiver.recv()
                    self.send(event)
                    if "text" not in event:
                        worker.join(1)  # Allow normal interpreter cleanup on completion.
                        return
            finally:
                if worker.is_alive():
                    worker.terminate()
                    worker.join(14)  # Allow a pending lease acquisition and release to finish.
                if worker.is_alive():
                    worker.kill()
                worker.join()
                worker.close()


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True
    worker = staticmethod(_answer)

    def __init__(self, path):
        super().__init__(path, Handler)
        os.chmod(path, 0o600)
        self.index = DesktopIndex()
        self.cache = Cache()
        self.slots = threading.BoundedSemaphore(2)

    def server_close(self):
        if hasattr(self, "index"):
            self.index.close()
        super().server_close()


def main():
    path = endpoint()
    with open(path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        Path(path).unlink(missing_ok=True)
        with Server(path) as server:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                Path(path).unlink(missing_ok=True)


def search(query: str, scope: str, limit: int) -> list[dict]:
    """Search is read-only and can be retried locally with the caller's environment."""
    with socket.socket(socket.AF_UNIX) as client:
        try:
            client.settimeout(0.5)
            client.connect(endpoint())
            with client.makefile("rb") as stream:
                client.sendall(b'{"method":"hello"}\n')
                hello = json.loads(stream.readline(2048))
                if hello == {"ready": True, **_session()}:
                    client.settimeout(6)
                    request = {"method": "search", "query": query, "scope": scope, "limit": limit}
                    client.sendall(json.dumps(request).encode() + b"\n")
                    result = json.loads(stream.readline(4 * 1024 * 1024))
                    if isinstance(result, dict) and isinstance(result.get("results"), list):
                        return result["results"]
        except (OSError, ValueError):
            pass
    return DesktopIndex(watch=False).search(query, scope, limit)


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
