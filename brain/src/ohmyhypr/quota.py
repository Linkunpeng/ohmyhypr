"""Query account quotas through the installed CLIs."""

from __future__ import annotations

import http.client
import json
import os
import re
import select
import signal
import stat
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path

from . import paths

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
            raise subprocess.TimeoutExpired("provider", TIMEOUT)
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
        if process.returncode:
            raise ProviderError("command_failed")
        return json.loads(output)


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


def save_deepseek_key(key):
    if not re.fullmatch(r"[!-~]{1,512}", key):
        raise ProviderError("invalid_key")
    paths.CONFIG.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=paths.CONFIG) as folder:
        temporary = Path(folder) / "key"
        temporary.write_text(key + "\n")
        temporary.chmod(0o600)
        temporary.replace(paths.CONFIG / "deepseek.key")


def key_files(cfg):
    yield paths.CONFIG / "deepseek.key"
    if _object(cfg.get("quota")).get("use_dsh_key") is True:
        home = os.environ.get("DSH_HOME") or Path.home() / ".dsh"
        yield Path(home).expanduser() / ".credentials.yaml"


def _read_key(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, encoding="utf-8") as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077):
            raise ProviderError("insecure_key_file")
        if path.name == "deepseek.key":
            return stream.read(1024).strip()

        # Accept only the literal refs mapping written by DSH. No record decoding.
        in_refs = False
        for line in stream:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line[0].isspace():
                in_refs = line.strip() == "refs:"
            elif in_refs:
                match = re.fullmatch(
                    r"""  DEEPSEEK_API_KEY: +(["']?)(sk-[A-Za-z0-9_-]{16,509})\1""",
                    line.rstrip(),
                )
                if match:
                    return match[2]
        raise ProviderError("not_configured")


def _deepseek(key, cfg=None):
    if not key:
        for path in key_files(cfg or {}):
            try:
                key = _read_key(path)
                break
            except FileNotFoundError:
                continue
        else:
            raise ProviderError("not_configured")
    if not re.fullmatch(r"[!-~]{1,512}", key):
        raise ProviderError("invalid_key")

    # Use the official host only. Never follow redirects with the bearer token.
    client = http.client.HTTPSConnection("api.deepseek.com", timeout=TIMEOUT)
    try:
        client.request("GET", "/user/balance", headers={"Authorization": f"Bearer {key}"})
        response = client.getresponse()
        if response.status in (401, 403):
            raise ProviderError("auth_failed")
        if response.status != 200:
            raise ProviderError(f"http_{response.status}")
        result = json.loads(response.read(65536))
    except TimeoutError:
        raise ProviderError("timeout") from None
    except http.client.HTTPException:
        raise ProviderError("invalid_response") from None
    finally:
        client.close()

    rows = []
    for wallet in _objects(_object(result).get("balance_infos")):
        currency = wallet.get("currency")
        if currency not in ("CNY", "USD"):
            continue
        for field, label in (("total_balance", "可用余额"), ("topped_up_balance", "充值余额"),
                             ("granted_balance", "赠金余额")):
            value = wallet.get(field)
            if isinstance(value, str) and re.fullmatch(r"-?[0-9]+(?:[.][0-9]+)?", value):
                rows.append({"label": label, "value": f"{value} {currency}"})
    return rows


def _dsh(env):
    # The SDK profile loads the same wallet service used by the DSH account screen.
    plugin = Path(__file__).with_name("dsh_quota.mjs").as_uri()
    with tempfile.TemporaryDirectory(prefix="omh-dsh-") as tmp:
        patch = Path(tmp) / "quota.json"
        patch.write_text(json.dumps([{"insert": [{"id": "ohmyhypr-quota", "name": plugin}]}]))
        with _process(["dsh", "sdk", "--patch", str(patch)], env) as process:
            reply = next((msg for msg in _messages(process) if "ohmyhyprDshBalance" in msg), {})
    if not reply:
        raise ProviderError("no_reply")
    if reply["ohmyhyprDshBalance"] is None:
        raise ProviderError("wallet_unavailable")
    balance = _object(reply.get("ohmyhyprDshBalance"))
    if balance.get("status") != "ready":
        raise ProviderError("wallet_not_ready")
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


class ProviderError(Exception):
    pass


def snapshot(cfg, *, diagnose=False):
    env = os.environ.copy()
    # A compositor launched by a display manager may omit user-installed CLIs.
    env["PATH"] = os.pathsep.join([*os.get_exec_path(env), str(Path.home() / ".local/bin")])
    commands = _object(_object(cfg.get("quota")).get("commands"))
    key = env.pop("DEEPSEEK_API_KEY", "").strip()
    providers = {
        "Codex": _codex, "Gemini / AGY": _agy, "DSH": _dsh,
        "DeepSeek": lambda _: _deepseek(key, cfg),
    } | commands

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
                raise ProviderError("invalid_command")
            rows = _rows(data)
            status = "ok" if rows else "empty"
        except ProviderError as exc:
            status = str(exc)
        except FileNotFoundError:
            status = "missing"
        except subprocess.TimeoutExpired:
            status = "timeout"
        except ValueError:
            status = "invalid_data"
        except OSError:
            status = "io_error"
        if diagnose:
            return {"name": name, "status": status}
        return {"name": name, "rows": rows} if status == "ok" else None

    with ThreadPoolExecutor(max_workers=8) as pool:
        return [result for result in pool.map(query, providers.items()) if result]
