"""Private Unix sockets, fake desktop services and a synthetic SSE endpoint."""
import json
import os
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from ohmyhypr import assistant, config, daemon, hypr


class StandIn(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append((self.path, body))
        self.send_response(200)
        self.end_headers()
        if self.path == "/acquire":
            self.server.acquiring.set()
            if self.server.hold_acquire:
                self.server.release_response.wait(5)
            self.wfile.write(b'{"lease_id":"synthetic"}')
        elif self.path == "/release":
            self.server.released.set()
            self.wfile.write(b'{}')
        elif self.path == "/chat/completions":
            self.server.started.set()
            if self.server.slow:
                self.server.release_response.wait(5)
                return
            for text in ("片", "段\n"):
                chunk = {"choices": [{"delta": {"content": text}}]}
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_args):
        pass


class ServiceTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=root,
                                     HYPRLAND_INSTANCE_SIGNATURE="mock", WAYLAND_DISPLAY="fixture",
                                     no_proxy="127.0.0.1", NO_PROXY="127.0.0.1"))
        self.cfg = {"ai": {"default_provider": "fake"}, "providers": {"fake": {
            "type": "openai", "model": "test", "base_url": "https://example.invalid",
        }}}
        self.enterContext(patch.object(config, "load", return_value=self.cfg))
        self.address = daemon.endpoint()
        self.server = self.serve(daemon.Server(self.address))

    def serve(self, server):
        self.enterContext(server)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.shutdown)
        return server

    def http(self, slow=False):
        fake = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), StandIn))
        fake.acquiring = threading.Event()
        fake.hold_acquire = False
        fake.started = threading.Event()
        fake.released = threading.Event()
        fake.release_response = threading.Event()
        self.addCleanup(fake.release_response.set)
        fake.requests = []
        fake.slow = slow
        url = f"http://127.0.0.1:{fake.server_port}"
        self.cfg["providers"]["fake"]["base_url"] = url
        self.cfg["gpu_keeper"] = {"url": url}
        return fake

    def connect(self, request):
        sock = self.enterContext(socket.socket(socket.AF_UNIX))
        sock.settimeout(4)
        sock.connect(self.address)
        sock.sendall(b'{"method":"hello"}\n')
        stream = self.enterContext(sock.makefile("rb"))
        self.assertEqual(json.loads(stream.readline()),
                         {"ready": True, "session": "mock", "display": "fixture"})
        sock.sendall(json.dumps(request).encode() + b"\n")
        return sock, stream

    def test_real_worker_stream_and_lease(self):
        fake = self.http()
        with patch.object(assistant.context, "snapshot", side_effect=AssertionError):
            _, stream = self.connect({"method": "ask", "provider": "fake", "prompt": "问题"})
            self.assertEqual([json.loads(line) for line in stream],
                             [{"text": "片"}, {"text": "段\n"}, {"done": True}])
        self.assertEqual([item[0] for item in fake.requests],
                         ["/acquire", "/chat/completions", "/release"])
        self.assertEqual(fake.requests[1][1]["messages"][-1]["content"], "问题")

    def test_disconnect_cancels_blocked_read_and_releases_lease(self):
        fake = self.http(slow=True)
        sock, stream = self.connect({"method": "ask", "provider": "fake", "prompt": "x"})
        self.assertTrue(fake.started.wait(3))
        stream.close()
        sock.close()
        self.assertTrue(fake.released.wait(3))
        self.assertEqual(len(fake.requests), 3)

    def test_disconnect_while_collecting_never_starts_a_worker(self):
        collecting = threading.Event()
        resume = threading.Event()

        def delayed(*args, **kwargs):
            collecting.set()
            resume.wait(3)
            return {"selection": "sample"}

        self.server.slots = threading.BoundedSemaphore(1)
        with patch.object(assistant.context, "snapshot", side_effect=delayed), \
                patch.object(daemon.Handler, "run_worker") as worker:
            sock, stream = self.connect({"method": "ask", "provider": "fake", "prompt": "x",
                                         "scopes": ["selection"], "allow_remote_context": True})
            self.assertTrue(collecting.wait(2))
            stream.close()
            sock.close()
            resume.set()
            self.assertTrue(self.server.slots.acquire(timeout=2))
            worker.assert_not_called()

    def test_cancel_during_acquire_releases_without_contacting_model(self):
        fake = self.http()
        fake.hold_acquire = True
        cancelled = threading.Event()
        from multiprocessing.process import BaseProcess
        terminate = BaseProcess.terminate

        def notify(process):
            terminate(process)
            cancelled.set()

        with patch.object(BaseProcess, "terminate", notify):
            sock, stream = self.connect({"method": "ask", "provider": "fake", "prompt": "x"})
            self.assertTrue(fake.acquiring.wait(3))
            stream.close()
            sock.close()
            self.assertTrue(cancelled.wait(3))
            fake.release_response.set()
            self.assertTrue(fake.released.wait(3))
        self.assertEqual([r[0] for r in fake.requests], ["/acquire", "/release"])

    def test_deadline(self):
        fake = self.http(slow=True)
        self.cfg["providers"]["fake"]["timeout"] = 1
        _, stream = self.connect({"method": "ask", "provider": "fake", "prompt": "x"})
        self.assertEqual(json.loads(stream.readline()), {"error": "模型请求超时"})
        self.assertTrue(fake.released.wait(3))

    def test_remote_consent_and_invalid_methods(self):
        req = {"method": "ask", "provider": "fake", "prompt": "x", "scopes": ["clipboard"]}
        with patch.object(assistant.context, "snapshot") as capture:
            for bad in [
                req,
                {**req, "allow_remote_context": 1},
                {**req, "scopes": ["exec"]},
                {"method": "exec"},
                {"method": "search", "scope": "apps", "query": "", "limit": -1},
            ]:
                _, stream = self.connect(bad)
                self.assertIn("error", json.loads(stream.readline()))
            capture.assert_not_called()
        self.assertEqual(Path(self.address).stat().st_mode & 0o777, 0o600)

    def test_missing_service_key_delegates_before_collecting(self):
        self.cfg["providers"]["fake"]["api_key_env"] = "UNSET_FAKE_OMH_TEST_KEY"
        with patch.object(assistant.context, "snapshot") as capture:
            _, stream = self.connect({"method": "ask", "provider": "fake", "prompt": "x",
                                      "scopes": ["selection"], "allow_remote_context": True})
            self.assertEqual(json.loads(stream.readline()), {"direct": True})
            capture.assert_not_called()

    def test_search_and_direct_fallback(self):
        with patch.object(self.server.index, "search", return_value=[{"kind": "app"}]) as lookup:
            self.assertEqual(daemon.search("code", "apps", 4), [{"kind": "app"}])
            lookup.assert_called_once_with("code", "apps", 4)
        with (
            tempfile.TemporaryDirectory() as elsewhere,
            patch.dict(os.environ, XDG_RUNTIME_DIR=elsewhere),
            patch.object(hypr, "clients", return_value=[]) as direct,
        ):
            self.assertEqual(daemon.search("code", "windows", 4), [])
            direct.assert_called_once()
