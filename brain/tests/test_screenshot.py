"""Check screenshot selection transforms without capturing the desktop."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

source = Path(__file__).resolve().parents[2] / "scripts/freeze.py"
spec = importlib.util.spec_from_file_location("freeze", source)
freeze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(freeze)


class ScreenshotTests(unittest.TestCase):
    def test_fractional_scale_and_negative_origin(self):
        self.assertEqual(freeze.pixel_box(
            (0, 0, 2560, 1440), (3840, 2160), (40, 60, 200, 100)), (60, 90, 300, 150))
        self.assertEqual(freeze.pixel_box(
            (-1920, -100, 4480, 1540), (6720, 2310), (-100, -10, 300, 200)),
            (2730, 135, 450, 300))
        with self.assertRaises(ValueError):
            freeze.pixel_box((0, 0, 320, 200), (320, 200), (400, 10, 25, 10))

    def test_cancel_and_crop_only(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, XDG_RUNTIME_DIR=folder), \
                patch.object(freeze.subprocess, "check_output", return_value=b"desktop"), \
                patch.object(freeze, "select", side_effect=[None, b"crop"]) as select, \
                patch.object(freeze.subprocess, "run") as launch:
            freeze.main()
            launch.assert_not_called()
            freeze.main()
            select.assert_called_with(b"desktop")
            launch.assert_called_once()
            self.assertEqual(launch.call_args.kwargs["input"], b"crop")
