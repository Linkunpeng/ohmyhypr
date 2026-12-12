import os
import socketserver
import tempfile
import threading
import unittest
from unittest.mock import patch

from ohmyhypr import daemon


class DaemonTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_RUNTIME_DIR=tmp, DEEPSEEK_API_KEY=""), \
                patch.object(daemon.config, "load", return_value={}), \
                patch.object(daemon.quota, "snapshot", side_effect=[[1], [2], [3], [4]]) as query:
            self.assertEqual(daemon.read({}), [1])
            with socketserver.ThreadingUnixStreamServer(daemon.endpoint(), daemon.Handler) as server:
                server.cache = daemon.Cache()
                worker = threading.Thread(target=server.serve_forever, args=(0.01,))
                worker.start()
                try:
                    self.assertEqual(daemon.read({}), [2])
                    self.assertEqual(daemon.read({}), [2])
                    cached = daemon.read({}, timestamp=True)
                    self.assertEqual(cached["updated"], server.cache.updated)
                    self.assertEqual(cached["providers"], [2])
                    self.assertEqual(daemon.read({}, True), [3])
                    server.cache.until = 0
                    self.assertEqual(daemon.read({}), [4])
                    self.assertEqual(query.call_count, 4)
                finally:
                    server.shutdown()
                    worker.join()
