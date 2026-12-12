"""Quota CLI against local stand-ins for the provider executables."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class QuotaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(
            os.environ, XDG_RUNTIME_DIR=str(self.root), PATH=str(self.root), HOME=str(self.root), XDG_CONFIG_HOME=str(self.root),
        )
        self.env.pop("DEEPSEEK_API_KEY", None)

    def executable(self, name, body):
        path = self.root / name
        path.write_text(f"#!{sys.executable}\nimport json, sys\n{body}\n")
        path.chmod(0o700)

    def quota(self):
        result = subprocess.run(
            [sys.executable, "-m", "ohmyhypr.cli", "quota"],
            env=self.env, capture_output=True, text=True, check=False, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_real_command_protocols_and_partial_failure(self):
        self.executable("cx", """
assert sys.argv[1] == "app-server"
assert json.loads(sys.stdin.readline())["method"] == "initialize"
print('{"id":0,"result":{}}', flush=True)
assert json.loads(sys.stdin.readline())["method"] == "initialized"
assert json.loads(sys.stdin.readline())["method"] == "account/rateLimits/read"
print('{"method":"account/rateLimits/updated"}', flush=True)
print('{"id":1,"result":{"rateLimits":{"primary":{"usedPercent":100,'
      '"windowDurationMins":300,"resetsAt":1796895627}}}}', flush=True)
sys.stdin.read()
""")
        self.executable("agyp", """
assert sys.argv[1:] == ["usage", "--json"]
print('{"status":"SUCCESS","command":{"data":{"groups":[{"name":"Gemini Models",'
      '"buckets":[{"window":"weekly","remaining_fraction":0.83}]}]}}}')
""")
        self.executable("dsh", 'print("unavailable"); sys.exit(1)')
        self.assertEqual(self.quota(), [
            {"name": "Codex", "rows": [{"label": "5 小时", "remaining": 0, "resetAt": 1796895627}]},
            {"name": "Gemini / AGY", "rows": [{"label": "Gemini Models · 每周", "remaining": 83}]},
        ])

    def test_configured_commands_use_only_valid_rows_and_hide_failures(self):
        config_dir = self.root / "ohmyhypr"
        config_dir.mkdir()
        (config_dir / "config.toml").write_text("""
[quota.commands]
DSH = ["quota-dsh", "wallet balance"]
Broken = ["quota-broken"]
""")
        self.executable("quota-dsh", """
assert sys.argv[1:] == ["wallet balance"]
print(json.dumps([
    {"label":"钱包余额","value":"0 CNY","ignored":"not-for-ui"},
    {"label":"invalid","remaining":True},
    {"label":"invalid","remaining":101},
], ensure_ascii=False))
""")
        self.executable("quota-broken", 'print("[{}]"); sys.exit(1)')
        self.assertEqual(self.quota(), [
            {"name": "DSH", "rows": [{"label": "钱包余额", "value": "0 CNY"}]},
        ])

    def test_dsh_account_wallet(self):
        self.executable("dsh", """
assert sys.argv[1:3] == ["sdk", "--patch"]
with open(sys.argv[3]) as patch:
    assert json.load(patch)[0]["insert"][0]["name"].endswith("/dsh_quota.mjs")
print('{"ohmyhyprDshBalance":{"status":"ready","value":[{"currency":"CNY",'
      '"balance":"2.75"}],"bonusWallets":[]}}', flush=True)
sys.stdin.read()
""")
        self.assertEqual(self.quota(), [{"name": "DSH", "rows": [
            {"label": "钱包余额", "value": "2.75 CNY"},
        ]}])

    def test_missing_and_malformed_commands_return_empty_array(self):
        self.executable("agyp", 'print("{")')
        self.assertEqual(self.quota(), [])

    def test_diagnostics_redact_wallet_errors(self):
        self.executable("dsh", 'print(json.dumps({"ohmyhyprDshBalance": {"status":"secret"}}))')
        result = subprocess.check_output(
            [sys.executable, "-m", "ohmyhypr.cli", "quota", "--diagnose"],
            env=self.env, text=True, timeout=15,
        )
        self.assertNotIn("secret", result)
        self.assertIn({"name": "DSH", "status": "wallet_not_ready"}, json.loads(result))


class DeepSeekTests(unittest.TestCase):
    def test_balances_and_auth(self):
        from unittest.mock import patch

        from ohmyhypr import quota

        with patch.object(quota.http.client, "HTTPSConnection") as https:
            connection = https.return_value
            response = connection.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"is_available": True, "balance_infos": [
                {"currency": "CNY", "total_balance": "3.20", "topped_up_balance": "3.00",
                 "granted_balance": "0.20"},
                {"currency": "USD", "total_balance": "0.00"},
            ]})
            rows = quota._deepseek("test-token")
            https.assert_called_with("api.deepseek.com", timeout=quota.TIMEOUT)
            connection.request.assert_called_once_with(
                "GET", "/user/balance", headers={"Authorization": "Bearer test-token"})
            self.assertEqual([r["value"] for r in rows], ["3.20 CNY", "3.00 CNY", "0.20 CNY", "0.00 USD"])
            response.status = 401
            with self.assertRaisesRegex(quota.ProviderError, "^auth_failed$"):
                quota._deepseek("test-token")
            response.status = 302
            with self.assertRaisesRegex(quota.ProviderError, "^http_302$"):
                quota._deepseek("test-token")

    def test_private_key_file(self):
        from unittest.mock import patch

        from ohmyhypr import quota

        with tempfile.TemporaryDirectory() as folder, patch.object(quota.paths, "CONFIG", Path(folder)):
            with self.assertRaisesRegex(quota.ProviderError, "not_configured"):
                quota._deepseek("")
            key = Path(folder) / "deepseek.key"
            key.write_text("test-token\n")
            key.chmod(0o644)
            with self.assertRaisesRegex(quota.ProviderError, "insecure_key_file"):
                quota._deepseek("")
            quota.save_deepseek_key("test-token")
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            with patch.object(quota.http.client, "HTTPSConnection") as https:
                https.return_value.getresponse.return_value.status = 401
                with self.assertRaisesRegex(quota.ProviderError, "auth_failed"):
                    quota._deepseek("")

    def test_dsh_key_is_opt_in_and_lower_priority(self):
        from unittest.mock import patch

        from ohmyhypr import quota

        cfg = {"quota": {"use_dsh_key": True}}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, DSH_HOME=folder), \
                patch.object(quota.paths, "CONFIG", Path(folder)), \
                patch.object(quota.http.client, "HTTPSConnection") as https:
            source = Path(folder) / ".credentials.yaml"
            source.write_text("records:\n  DEEPSEEK_API_KEY: sk-wrong000000000000\n"
                              "refs:\n  DEEPSEEK_API_KEY: sk-sample000000000000\n")
            source.chmod(0o600)
            with self.assertRaisesRegex(quota.ProviderError, "not_configured"):
                quota._deepseek("")
            https.assert_not_called()
            conn = https.return_value
            conn.getresponse.return_value.status = 200
            conn.getresponse.return_value.read.return_value = b'{"balance_infos":[]}'
            quota._deepseek("", cfg)
            self.assertEqual(conn.request.call_args.kwargs["headers"]["Authorization"],
                             "Bearer sk-sample000000000000")
            self.assertFalse((Path(folder) / "deepseek.key").exists())
            quota.save_deepseek_key("dedicated")
            quota._deepseek("", cfg)
            self.assertEqual(conn.request.call_args.kwargs["headers"]["Authorization"],
                             "Bearer dedicated")
