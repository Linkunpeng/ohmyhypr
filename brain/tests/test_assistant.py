"""All model calls, GPU leases and desktop data in this suite are synthetic."""
import contextlib
import io
import json
import sys
import unittest
from unittest.mock import patch

from ohmyhypr import cli, config, context, gpu_keeper, providers


class AskTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {
            "ai": {"default_provider": "cloud", "include_context": False},
            "providers": {
                "cloud": {"type": "anthropic", "model": "cloud-model",
                          "base_url": "https://api.example.com", "api_key": "private"},
                "local": {"type": "openai", "model": "local-model",
                          "base_url": "http://127.0.0.1:12345/v1"},
            },
        }
        self.enterContext(patch.object(config, "load", return_value=self.cfg))
        self.ask = self.enterContext(
            patch.object(providers, "chat", return_value=iter(["答", "案\n"]))
        )
        self.lease = self.enterContext(patch.object(gpu_keeper, "lease"))
        self.paste = self.enterContext(
            patch.object(context, "_paste", return_value="</desktop_context>")
        )
        self.active = self.enterContext(
            patch.object(context.hypr, "active_window", return_value=None)
        )
        self.clients = self.enterContext(patch.object(context.hypr, "clients", return_value=[]))
        self.enterContext(patch.object(context.hypr, "workspaces", return_value=[]))
        self.stdout = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.stderr = self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def test_info_filters_private_fields(self):
        self.assertEqual(cli.main(["ai-info"]), 0)
        out = self.stdout.getvalue()
        self.assertNotIn("private", out)
        self.assertNotIn("base_url", out)
        self.assertEqual(json.loads(out)["context_provider"], "local")

    def test_jsonl_stdin_default_no_context(self):
        self.cfg["ai"]["include_context"] = True
        with patch.object(sys, "stdin", io.StringIO("--context\n")):
            self.assertEqual(cli.main(["ask", "--stdin", "--jsonl", "--no-context"]), 0)
        self.assertEqual([json.loads(line)["text"] for line in self.stdout.getvalue().splitlines()],
                         ["答", "案\n"])
        self.assertEqual(self.ask.call_args.args[1][-1]["content"], "--context")
        self.lease.assert_not_called()
        self.paste.assert_not_called()
        self.active.assert_not_called()

    def test_selection_is_separate_and_local_by_default(self):
        self.assertEqual(cli.main(["ask", "--selection", "翻译"]), 0)
        self.lease.assert_called_once()
        self.assertTrue(self.lease.call_args.args[0]["required"])
        self.paste.assert_called_once_with("--primary")
        self.active.assert_not_called()
        _, messages, route = self.ask.call_args.args
        self.assertEqual(route, "local")
        self.assertNotIn("</desktop_context>", messages[0]["content"])
        self.assertEqual(messages[1]["content"].count("</desktop_context>"), 1)
        self.assertNotIn('"clipboard"', messages[1]["content"])

    def test_remote_context_refused_before_collection(self):
        self.assertEqual(cli.main(["ask", "--clipboard", "--provider", "cloud", "x"]), 2)
        self.paste.assert_not_called()
        self.ask.assert_not_called()
        self.assertIn("--allow-remote-context", self.stderr.getvalue())
        self.assertEqual(cli.main(["ask", "--clipboard", "--provider", "cloud",
                                   "--allow-remote-context", "x"]), 0)
        self.paste.assert_called_once_with()
        self.active.assert_not_called()

    def test_busy_gpu_never_falls_back_to_cloud(self):
        self.lease.side_effect = gpu_keeper.GpuBusy("unavailable")
        self.assertEqual(cli.main(["ask", "--windows", "x"]), 2)
        self.clients.assert_called_once_with()
        self.paste.assert_not_called()
        self.ask.assert_not_called()

    def test_reject_empty_prompt_and_empty_selection(self):
        self.assertEqual(cli.main(["ask", " "]), 2)
        self.paste.return_value = None
        self.assertEqual(cli.main(["ask", "--selection", "x"]), 2)
        self.ask.assert_not_called()
