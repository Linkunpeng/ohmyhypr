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
            os.environ, PATH=str(self.root), HOME=str(self.root), XDG_CONFIG_HOME=str(self.root),
        )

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
