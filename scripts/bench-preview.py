#!/usr/bin/env python3
"""Compare preview latency and resource use across isolated CLI processes."""
import json
import os
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def measure(cached):
    with tempfile.TemporaryDirectory() as directory:
        image = Path(directory) / "fixture.ppm"
        image.write_bytes(b"P6\n1920 1080\n255\n" + bytes(range(256)) * (1920 * 1080 * 3 // 256))
        env = dict(HOME=directory, XDG_RUNTIME_DIR=directory if cached else "",
                   PATH=os.environ["PATH"], PYTHONPATH=str(ROOT / "brain/src"))
        command = [sys.executable, "-m", "ohmyhypr.cli", "wallpaper", "set", str(image), "--preview"]
        durations = []
        for i in range(11):
            start = time.monotonic()
            result = subprocess.check_output(command + ["--fit", ("contain", "cover")[i % 2]], env=env)
            elapsed = time.monotonic() - start
            if i:
                durations.append(elapsed)
            assert "palette" in json.loads(result)
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        print(json.dumps({"cache": cached, "median_ms": round(statistics.median(durations) * 1000, 1),
                          "cpu_ms_total": round(1000 * (usage.ru_utime + usage.ru_stime)),
                          "peak_child_rss_kib": usage.ru_maxrss}))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        measure(sys.argv[1] == "warm")
    else:
        for mode in ("off", "warm"):
            subprocess.run([sys.executable, __file__, mode], check=True)
