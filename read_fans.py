#!/usr/bin/env python3
"""Read the two Apple SMC fans mbpfan drives.

Prints one JSON object and ignores arguments and the environment. The only
files opened are name, fan1/fan2 input, min, max, target, and label, and
temp1 through temp32 input, under /sys/class/hwmon/hwmon0 through hwmon31.

The single fixed argument "watch" keeps the process running instead: it
finds the chips once, keeps their files open, and prints a JSON line only
when the reading changes. Lines on stdin set the pace ("fast" or "slow");
end of stdin ends the process. Any other argument is still ignored.
"""

from __future__ import annotations

import json
import os
import re
import select
import stat
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import mbpfan_conf

# Importing this file must not write bytecode beside the plugin. The shell
# reloads a plugin when any file under it changes, so a cache file here would
# reload the widget, run this again, and loop.
sys.dont_write_bytecode = True

SYSFS_ROOT = "/sys/class/hwmon"
CONF_PATH = mbpfan_conf.CONF_PATH
MAX_HWMON_INDEX = 31
MAX_TEMP_INDEX = 32
READ_LIMIT = 64
CONF_LIMIT = mbpfan_conf.CONF_LIMIT
RPM_CEILING = mbpfan_conf.RPM_CEILING
_PROFILES = mbpfan_conf.PROFILES
# coretemp reports millidegrees. 150 C is above anything mbpfan will act on.
TEMP_CEILING_MC = 150_000
LABEL_MAX = 32
CHIP_NAME = "applesmc"
TEMP_CHIP = "coretemp"

_RPM_RE = re.compile(r"[0-9]{1,6}")
_ALLOWED_FILES = frozenset(
    ["name"]
    + [
        f"fan{fan}_{key}"
        for fan in (1, 2)
        for key in ("input", "min", "max", "target", "label")
    ]
)
_TEMP_FILES = frozenset(f"temp{index}_input" for index in range(1, MAX_TEMP_INDEX + 1))
# Characters that would start markup if a label were ever shown as rich text.
_LABEL_DROPPED = frozenset("<>&\"'`\\{}")


def _fixed_root(root: str) -> str:
    if type(root) is not str or not root.startswith("/") or "\0" in root:
        raise ValueError("hwmon root")
    if any(part == ".." for part in root.split("/")):
        raise ValueError("hwmon root")
    real = os.path.realpath(root)
    if not real.startswith("/") or any(part == ".." for part in real.split("/")):
        raise ValueError("hwmon root")
    return real


def _hwmon_file(root: str, index: int, filename: str) -> str:
    if type(index) is not int or index < 0 or index > MAX_HWMON_INDEX:
        raise ValueError("hwmon index")
    if filename not in _ALLOWED_FILES and filename not in _TEMP_FILES:
        raise ValueError("hwmon file")
    return f"{root}/hwmon{index}/{filename}"


def _read_file(root: str, index: int, filename: str) -> str:
    path = _hwmon_file(root, index, filename)
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise OSError("not a regular file")
        data = os.read(fd, READ_LIMIT + 1)
    finally:
        os.close(fd)
    if len(data) > READ_LIMIT:
        raise OSError("fan file too long")
    return data.decode("utf-8", "replace")


def sanitize_label(raw: str) -> str:
    if type(raw) is not str:
        return ""
    kept = []
    for char in raw[:256]:
        code = ord(char)
        if code < 32 or code == 127 or char in _LABEL_DROPPED:
            continue
        kept.append(char)
    return " ".join("".join(kept).split())[:LABEL_MAX]


def _read_rpm(root: str, index: int, filename: str) -> int | None:
    try:
        raw = _read_file(root, index, filename)
    except OSError:
        return None
    text = raw.strip()
    if _RPM_RE.fullmatch(text) is None:
        return None
    value = int(text)
    if value > RPM_CEILING:
        return None
    return value


def _read_millidegree(root: str, index: int, temp_index: int) -> int | None:
    if type(temp_index) is not int or temp_index < 1 or temp_index > MAX_TEMP_INDEX:
        raise ValueError("temp file")
    try:
        raw = _read_file(root, index, f"temp{temp_index}_input")
    except OSError:
        return None
    text = raw.strip()
    if _RPM_RE.fullmatch(text) is None:
        return None
    value = int(text)
    if value > TEMP_CEILING_MC:
        return None
    return value


def _scan_chips(root: str) -> tuple[int | None, int | None]:
    """First applesmc chip, and the hottest coretemp reading in millidegrees."""
    fan_chip = None
    hottest = None
    for index in range(MAX_HWMON_INDEX + 1):
        try:
            raw = _read_file(root, index, "name")
        except OSError:
            continue
        name = raw.strip()
        if name == CHIP_NAME and fan_chip is None:
            fan_chip = index
            continue
        if name != TEMP_CHIP:
            continue
        for temp_index in range(1, MAX_TEMP_INDEX + 1):
            reading = _read_millidegree(root, index, temp_index)
            if reading is None:
                continue
            if hottest is None or reading > hottest:
                hottest = reading
    return fan_chip, hottest


def _read_capped(path: str, limit: int) -> str | None:
    return mbpfan_conf.read_capped(path, limit)


def _parse_conf_limits(raw: str | None) -> dict:
    return mbpfan_conf.parse_conf_limits(raw)


def _parse_conf_profile(raw: str | None) -> dict:
    return mbpfan_conf.parse_conf_profile(raw)


def read_mbpfan_limits(path: str = CONF_PATH) -> dict:
    """min/max speeds from mbpfan.conf. Missing or unreadable stays unset."""
    return mbpfan_conf.read_mbpfan_limits(path)


def read_mbpfan_profile(path: str = CONF_PATH) -> dict:
    """Which saved curve the conf is using. Anything else is custom."""
    return mbpfan_conf.read_mbpfan_profile(path)


def _with_profile(payload: dict, profile: dict) -> dict:
    payload["mode"] = profile["mode"]
    payload["lowTemp"] = profile["low"]
    payload["highTemp"] = profile["high"]
    payload["maxTemp"] = profile["max"]
    return payload


def _read_fan(root: str, chip: int, fan_index: int, limits: dict) -> dict | None:
    rpm = _read_rpm(root, chip, f"fan{fan_index}_input")
    if rpm is None:
        return None
    try:
        label = sanitize_label(_read_file(root, chip, f"fan{fan_index}_label"))
    except OSError:
        label = ""
    scale = limits.get(fan_index) or {"min": None, "max": None}
    return {
        "index": fan_index,
        "label": label,
        "rpm": rpm,
        "minRpm": _read_rpm(root, chip, f"fan{fan_index}_min"),
        "maxRpm": _read_rpm(root, chip, f"fan{fan_index}_max"),
        "target": _read_rpm(root, chip, f"fan{fan_index}_target"),
        # mbpfan's own floor and ceiling. The widget colors against these,
        # because that is the fastest and slowest speed mbpfan will set.
        "scaleMin": scale["min"],
        "scaleMax": scale["max"],
    }


def read_fans(hwmon_root: str = SYSFS_ROOT, conf_path: str = CONF_PATH) -> dict:
    root = _fixed_root(hwmon_root)
    chip, hottest = _scan_chips(root)
    # mbpfan divides the hottest coretemp millidegree reading by 1000.
    temp_c = None if hottest is None else hottest // 1000
    profile = read_mbpfan_profile(conf_path)
    if chip is None:
        return _with_profile({"ok": False, "tempC": temp_c, "fans": []}, profile)
    limits = read_mbpfan_limits(conf_path)
    fans = []
    for fan_index in (1, 2):
        fan = _read_fan(root, chip, fan_index, limits)
        if fan is not None:
            fans.append(fan)
    return _with_profile(
        {"ok": len(fans) > 0, "tempC": temp_c, "fans": fans},
        profile,
    )


_FAILED = {
    "ok": False,
    "tempC": None,
    "mode": "custom",
    "lowTemp": None,
    "highTemp": None,
    "maxTemp": None,
    "fans": [],
}

# Seconds between reads while the popup is open, and while only the bar shows.
PACE = {"fast": 1.0, "slow": 5.0}
# A missing fan chip is looked for again this often, not on every tick.
RESCAN_SECONDS = 30.0
# In slow mode, stat mbpfan.conf every 3rd poll (~15s); fast/now always checks.
SLOW_CONF_EVERY = 3
COMMAND_LIMIT = 256


class Watcher:
    """Keeps the hwmon files open and rereads them with pread.

    sysfs regenerates an attribute on every read from offset 0, so an open
    descriptor gives a fresh value without another open, stat, or scan.
    """

    def __init__(self, hwmon_root: str = SYSFS_ROOT, conf_path: str = CONF_PATH):
        self.root = _fixed_root(hwmon_root)
        self.conf_path = conf_path
        self.fds: dict[str, int] = {}
        self._temp_fds: list[int] = []
        self._fan_fds: dict[int, tuple[int | None, int | None]] = {}
        self.chip: int | None = None
        self.temp_files: list[tuple[int, int]] = []
        self.fixed: dict[int, dict] = {}
        self.scanned_at = -RESCAN_SECONDS
        self.conf_key = None
        self.limits = read_mbpfan_limits("/nonexistent")
        self.profile = {"mode": "custom", "low": None, "high": None, "max": None}
        self._last_snap = None
        self._last_encoded: str | None = None

    def close(self) -> None:
        for fd in self.fds.values():
            try:
                os.close(fd)
            except OSError:
                pass
        self.fds.clear()
        self._temp_fds = []
        self._fan_fds = {}
        self._last_snap = None
        self._last_encoded = None

    def _fd(self, index: int, filename: str) -> int:
        path = _hwmon_file(self.root, index, filename)
        fd = self.fds.get(path)
        if fd is not None:
            return fd
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError("not a regular file")
        except OSError:
            os.close(fd)
            raise
        self.fds[path] = fd
        return fd

    def _read_fd(self, fd: int) -> bytes:
        data = os.pread(fd, READ_LIMIT + 1, 0)
        if len(data) > READ_LIMIT:
            raise OSError("fan file too long")
        return data

    def _read(self, index: int, filename: str) -> str:
        fd = self._fd(index, filename)
        try:
            data = self._read_fd(fd)
        except OSError:
            self._drop_fd(index, filename)
            raise
        return data.decode("utf-8", "replace")

    @staticmethod
    def _parse_bytes(data: bytes, ceiling: int) -> int | None:
        trimmed = data.strip()
        if not trimmed or len(trimmed) > 6 or not trimmed.isdigit():
            return None
        value = int(trimmed)
        return None if value > ceiling else value

    def _number_fd(self, fd: int | None, ceiling: int) -> int | None:
        if fd is None:
            return None
        try:
            return self._parse_bytes(self._read_fd(fd), ceiling)
        except OSError:
            return None

    def _drop_fd(self, index: int, filename: str) -> None:
        path = _hwmon_file(self.root, index, filename)
        fd = self.fds.pop(path, None)
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    def _number(self, index: int, filename: str, ceiling: int) -> int | None:
        try:
            return self._parse_bytes(self._read_fd(self._fd(index, filename)), ceiling)
        except OSError:
            self._drop_fd(index, filename)
            return None

    def _scan(self, now: float) -> None:
        self.close()
        self.chip = None
        self.temp_files = []
        self._temp_fds = []
        self._fan_fds = {}
        self.fixed = {}
        self.scanned_at = now
        for index in range(MAX_HWMON_INDEX + 1):
            try:
                name = _read_file(self.root, index, "name").strip()
            except OSError:
                continue
            if name == CHIP_NAME and self.chip is None:
                self.chip = index
            elif name == TEMP_CHIP:
                for temp_index in range(1, MAX_TEMP_INDEX + 1):
                    if _read_millidegree(self.root, index, temp_index) is not None:
                        self.temp_files.append((index, temp_index))
                        try:
                            self._temp_fds.append(self._fd(index, f"temp{temp_index}_input"))
                        except OSError:
                            pass
        if self.chip is not None:
            for fan_index in (1, 2):
                try:
                    in_fd = self._fd(self.chip, f"fan{fan_index}_input")
                except OSError:
                    in_fd = None
                try:
                    tgt_fd = self._fd(self.chip, f"fan{fan_index}_target")
                except OSError:
                    tgt_fd = None
                if in_fd is not None:
                    self._fan_fds[fan_index] = (in_fd, tgt_fd)
                    try:
                        label = sanitize_label(self._read(self.chip, f"fan{fan_index}_label"))
                    except OSError:
                        label = ""
                    self.fixed[fan_index] = {
                        "label": label,
                        "minRpm": self._number(self.chip, f"fan{fan_index}_min", RPM_CEILING),
                        "maxRpm": self._number(self.chip, f"fan{fan_index}_max", RPM_CEILING),
                    }

    def _read_raw_fans(self) -> list[tuple[int, int, int | None]]:
        raw_fans: list[tuple[int, int, int | None]] = []
        if self.chip is None:
            return raw_fans
        for fan_index in (1, 2):
            pair = self._fan_fds.get(fan_index)
            if pair is None:
                continue
            rpm = self._number_fd(pair[0], RPM_CEILING)
            if rpm is None:
                continue
            raw_fans.append((fan_index, rpm, self._number_fd(pair[1], RPM_CEILING)))
        return raw_fans

    def _refresh_conf(self) -> None:
        try:
            info = os.stat(self.conf_path)
            key = (info.st_ino, info.st_size, info.st_mtime_ns)
        except OSError:
            key = None
        if key == self.conf_key and self.conf_key is not None:
            return
        self.conf_key = key
        raw = _read_capped(self.conf_path, CONF_LIMIT)
        self.limits = _parse_conf_limits(raw)
        self.profile = _parse_conf_profile(raw)

    def _sample(self, now: float, check_conf: bool):
        if self.chip is None and now - self.scanned_at >= RESCAN_SECONDS:
            self._scan(now)
        if check_conf:
            self._refresh_conf()
        hottest = None
        for fd in self._temp_fds:
            reading = self._number_fd(fd, TEMP_CEILING_MC)
            if reading is not None and (hottest is None or reading > hottest):
                hottest = reading
        temp_c = None if hottest is None else hottest // 1000
        raw_fans = self._read_raw_fans()
        if self.chip is not None and not raw_fans and now - self.scanned_at >= RESCAN_SECONDS:
            # The chip went away or fans became unreadable. Look again, but not every tick.
            self._scan(now)
            raw_fans = self._read_raw_fans()
        return temp_c, tuple(raw_fans)

    def _build_payload(self, temp_c: int | None, raw_fans: tuple) -> dict:
        fans = []
        for fan_index, rpm, target in raw_fans:
            fixed = self.fixed.get(fan_index) or {"label": "", "minRpm": None, "maxRpm": None}
            scale = self.limits.get(fan_index) or {"min": None, "max": None}
            fans.append(
                {
                    "index": fan_index,
                    "label": fixed["label"],
                    "rpm": rpm,
                    "minRpm": fixed["minRpm"],
                    "maxRpm": fixed["maxRpm"],
                    "target": target,
                    "scaleMin": scale["min"],
                    "scaleMax": scale["max"],
                }
            )
        return _with_profile({"ok": len(fans) > 0, "tempC": temp_c, "fans": fans}, self.profile)

    def read(self, now: float | None = None) -> dict:
        now = time.monotonic() if now is None else now
        temp_c, raw_fans = self._sample(now, check_conf=True)
        return self._build_payload(temp_c, raw_fans)

    def read_encoded(self, now: float | None = None, check_conf: bool = True) -> str:
        """Zero-allocation fast path: skips dict creation and json.dumps when unchanged."""
        now = time.monotonic() if now is None else now
        temp_c, raw_fans = self._sample(now, check_conf=check_conf)
        snap = (temp_c, raw_fans, self.conf_key, self.profile["mode"])
        if snap == self._last_snap and self._last_encoded is not None:
            return self._last_encoded
        encoded = _encode(self._build_payload(temp_c, raw_fans))
        self._last_snap = snap
        self._last_encoded = encoded
        return encoded


def _encode(payload: dict) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True) + "\n"


def watch(stdin_fd: int = 0, out=None, hwmon_root: str = SYSFS_ROOT, conf_path: str = CONF_PATH) -> int:
    out = sys.stdout if out is None else out
    watcher = Watcher(hwmon_root, conf_path)
    mode = "slow"
    pace = PACE[mode]
    last = None
    pending = b""
    tick = 0
    try:
        while True:
            check_conf = tick == 0 or mode == "fast" or (tick % SLOW_CONF_EVERY == 0)
            tick += 1
            try:
                line = watcher.read_encoded(check_conf=check_conf)
            except Exception:
                line = _encode(_FAILED)
            if line != last:
                out.write(line)
                out.flush()
                last = line
            ready, _, _ = select.select([stdin_fd], [], [], pace)
            if not ready:
                continue
            chunk = os.read(stdin_fd, COMMAND_LIMIT)
            if not chunk:
                return 0
            pending = (pending + chunk)[-COMMAND_LIMIT:]
            while b"\n" in pending:
                command, pending = pending.split(b"\n", 1)
                name = command.strip().decode("ascii", "replace")
                if name in PACE:
                    mode = name
                    pace = PACE[name]
                elif name == "now":
                    last = None
                    tick = 0
    except (BrokenPipeError, KeyboardInterrupt):
        return 0
    finally:
        watcher.close()


def main() -> int:
    # Arguments and the environment cannot choose a path. The root is fixed.
    if sys.argv[1:] == ["watch"]:
        return watch()
    try:
        payload = read_fans(SYSFS_ROOT)
    except Exception:
        sys.stderr.write("mbpfan fan read failed\n")
        payload = dict(_FAILED)
    sys.stdout.write(_encode(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
