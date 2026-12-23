import contextlib
import io
import json
import unittest
from unittest.mock import patch

from ohmyhypr import cli, config


class BarConfigTests(unittest.TestCase):
    def test_allow_partial_and_empty_sections_without_provider_data(self):
        self.assertEqual(config.bar_layout({}), {})
        layout = {"left": ["launcher", "clock"], "center": []}
        with patch.object(config, "load", return_value={
            "providers": {"unused": {"api_key": "private"}}, "bar": layout,
        }), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["bar-config"]), 0)
            self.assertEqual(json.loads(out.getvalue()), layout)

    def test_bad_layout(self):
        for value in [1, {"middle": []}, {"left": None}, {"right": ["shell"]},
                      {"left": [{}]}, {"right": ["gpu"], "left": ["gpu"]}]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                config.bar_layout({"bar": value})
