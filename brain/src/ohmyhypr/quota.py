"""Query account quotas through the installed CLIs."""

from __future__ import annotations

import json
import os
import select
import signal
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path

TIMEOUT = 10
WINDOWS = {"5h": "5 小时", "weekly": "每周"}


@contextmanager
def _process(command, env):
    with subprocess.Popen(
        command, env=env, cwd=Path.home(), start_new_session=True,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as process:
        try:
            yield process
        finally:
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=0.25)
                except subprocess.TimeoutExpired:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait()


def _messages(process):
    """Read line-delimited replies while keeping the server's stdin open."""
    fd = process.stdout.fileno()
    deadline = time.monotonic() + TIMEOUT
    pending = b""
    while time.monotonic() < deadline:
        if not select.select([fd], [], [], max(0, deadline - time.monotonic()))[0]:
            return
        chunk = os.read(fd, 65536)
        if not chunk:
            return
        lines = (pending + chunk).split(b"\n")
        pending = lines.pop()
        if len(pending) > 1024 * 1024:
            return
        for line in lines:
            with suppress(ValueError):
                message = json.loads(line)
                if isinstance(message, dict):
                    yield message


def _send(process, *messages):
    for message in messages:
        process.stdin.write(json.dumps(message).encode() + b"\n")
    process.stdin.flush()


def _json_command(command, env):
    with _process(command, env) as process:
        output, _ = process.communicate(timeout=TIMEOUT)
        return json.loads(output) if process.returncode == 0 else None


def _object(value):
    return value if isinstance(value, dict) else {}


def _objects(value):
    return (item for item in value if isinstance(item, dict)) if isinstance(value, list) else ()


def _number(value, maximum):
    return type(value) in (int, float) and 0 <= value <= maximum


def _codex(env):
    with _process(["cx", "app-server"], env) as process:
        messages = _messages(process)
        _send(process, {"id": 0, "method": "initialize", "params": {
            "clientInfo": {"name": "ohmyhypr", "version": "0.1.0"},
        }})
        init = next((msg for msg in messages if msg.get("id") == 0), {})
        if "result" not in init:
            return []
        _send(process, {"method": "initialized"}, {"id": 1, "method": "account/rateLimits/read"})
        reply = next((msg for msg in messages if msg.get("id") == 1), {})

    result = _object(reply.get("result"))
    limits = _object(result.get("rateLimitsByLimitId"))
    if not limits:
        limits = {"codex": result.get("rateLimits")}
    rows = []
    for key, limit in limits.items():
        limit = _object(limit)
        for slot in ("primary", "secondary"):
            window = _object(limit.get(slot))
            used, minutes = window.get("usedPercent"), window.get("windowDurationMins")
            if not _number(used, 100) or type(minutes) is not int or minutes <= 0:
                continue
            label = {300: WINDOWS["5h"], 10080: WINDOWS["weekly"]}.get(minutes, f"{minutes} 分钟")
            if key != "codex":
                label = f"{limit.get('limitName') or key} · {label}"
            rows.append({
                "label": label, "remaining": 100 - used, "resetAt": window.get("resetsAt"),
            })
    return rows


def _agy(env):
    result = _object(_json_command(["agyp", "usage", "--json"], env))
    if result.get("status") != "SUCCESS":
        return []
    data = _object(_object(result.get("command")).get("data"))
    rows = []
    for group in _objects(data.get("groups")):
        for bucket in _objects(group.get("buckets")):
            fraction = bucket.get("remaining_fraction")
            window = bucket.get("window")
            name = bucket.get("name")
            if isinstance(window, str):
                name = WINDOWS.get(window, name)
            if not _number(fraction, 1) or not isinstance(name, str) or not name.strip():
                continue
            group_name = group.get("name")
            label = f"{group_name} · {name}" if isinstance(group_name, str) and group_name else name
            row = {"label": label, "remaining": round(fraction * 100, 1)}
            reset = bucket.get("reset_time")
            if isinstance(reset, str):
                with suppress(ValueError, OverflowError):
                    parsed = datetime.fromisoformat(reset)
                    if parsed.tzinfo is not None:
                        row["resetAt"] = int(parsed.timestamp())
            rows.append(row)
    return rows


def _dsh(env):
    # The SDK profile loads the same wallet service used by the DSH account screen.
    plugin = Path(__file__).with_name("dsh_quota.mjs").as_uri()
    with tempfile.TemporaryDirectory(prefix="omh-dsh-") as tmp:
        patch = Path(tmp) / "quota.json"
        patch.write_text(json.dumps([{"insert": [{"id": "ohmyhypr-quota", "name": plugin}]}]))
        with _process(["dsh", "sdk", "--patch", str(patch)], env) as process:
            reply = next((msg for msg in _messages(process) if "ohmyhyprDshBalance" in msg), {})
    balance = _object(reply.get("ohmyhyprDshBalance"))
    if balance.get("status") != "ready":
        return []
    rows = []
    for key, label in (("value", "钱包余额"), ("bonusWallets", "赠余额度")):
        for wallet in _objects(balance.get(key)):
            amount, currency = wallet.get("balance"), wallet.get("currency")
            if isinstance(amount, str) and amount and currency in ("USD", "CNY"):
                rows.append({"label": label, "value": f"{amount} {currency}"})
    return rows


def _rows(data):
    result = []
    for item in _objects(data):
        label, value = item.get("label"), item.get("value")
        remaining, reset = item.get("remaining"), item.get("resetAt")
        if not isinstance(label, str) or not label.strip():
            continue
        row = {"label": label.strip()}
        if _number(remaining, 100):
            row["remaining"] = remaining
        elif isinstance(value, str) and value.strip():
            row["value"] = value.strip()
        else:
            continue
        if type(reset) is int and 0 < reset < 253402300800:
            row["resetAt"] = reset
        result.append(row)
    return result


def snapshot(cfg):
    env = os.environ.copy()
    # A compositor launched by a display manager may omit user-installed CLIs.
    env["PATH"] = os.pathsep.join([*os.get_exec_path(env), str(Path.home() / ".local/bin")])
    commands = _object(_object(cfg.get("quota")).get("commands"))
    providers = {"Codex": _codex, "Gemini / AGY": _agy, "DSH": _dsh} | commands

    def query(provider):
        name, reader = provider
        try:
            if callable(reader):
                data = reader(env)
            elif (
                isinstance(reader, list) and reader and all(isinstance(arg, str) for arg in reader)
            ):
                data = _json_command([os.path.expanduser(reader[0]), *reader[1:]], env)
            else:
                return None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
        rows = _rows(data)
        return {"name": name, "rows": rows} if rows else None

    with ThreadPoolExecutor(max_workers=8) as pool:
        return [result for result in pool.map(query, providers.items()) if result]
