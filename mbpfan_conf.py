"""Shared /etc/mbpfan.conf parsing for the fan reader and mode writer."""

from __future__ import annotations

import os
import re
import stat

CONF_PATH = "/etc/mbpfan.conf"
CONF_LIMIT = 4096
RPM_CEILING = 100_000
POLLING_DEFAULT = 1

# Built-in Normal and Max temperature curves for mbpfan.
PROFILES = {
    "max": {"low": 30, "high": 30, "max": 50},
    "normal": {"low": 55, "high": 55, "max": 90},
}

_CONF_LINE = re.compile(r"(min|max)_fan([12])_speed[ \t]*=[ \t]*([0-9]{1,6})[ \t]*$")
_CONF_TEMP = re.compile(r"(low_temp|high_temp|max_temp)[ \t]*=[ \t]*([0-9]{1,3})[ \t]*$")
_CONF_POLL = re.compile(r"polling_interval[ \t]*=[ \t]*([0-9]{1,3})[ \t]*$")
_RPM_RE = re.compile(r"[0-9]{1,6}")


def read_capped(path: str, limit: int) -> str | None:
    if type(path) is not str or not path.startswith("/") or "\0" in path:
        return None
    if any(part == ".." for part in path.split("/")):
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None
        data = os.read(fd, limit + 1)
    finally:
        os.close(fd)
    if len(data) > limit:
        return None
    return data.decode("utf-8", "replace")


def parse_conf_limits(raw: str | None) -> dict:
    limits = {1: {"min": None, "max": None}, 2: {"min": None, "max": None}}
    if raw is None:
        return limits
    for line in raw.splitlines():
        match = _CONF_LINE.fullmatch(line.strip())
        if match is None:
            continue
        value = int(match.group(3))
        if value > RPM_CEILING:
            continue
        limits[int(match.group(2))][match.group(1)] = value
    for fan_index in (1, 2):
        low = limits[fan_index]["min"]
        high = limits[fan_index]["max"]
        if low is None or high is None or high <= low:
            limits[fan_index]["min"] = None
            limits[fan_index]["max"] = None
    return limits


def parse_conf_profile(raw: str | None) -> dict:
    temps = {"low": None, "high": None, "max": None}
    if raw is None:
        return {"mode": "custom", "low": None, "high": None, "max": None}
    for line in raw.splitlines():
        match = _CONF_TEMP.fullmatch(line.strip())
        if match is None:
            continue
        value = int(match.group(2))
        if value > 150:
            continue
        temps[match.group(1).split("_", 1)[0]] = value
    mode = "custom"
    for name, profile in PROFILES.items():
        if temps == profile:
            mode = name
            break
    return {"mode": mode, "low": temps["low"], "high": temps["high"], "max": temps["max"]}


def parse_existing_conf(raw: str | None) -> tuple[list[tuple[int, int, int]], int]:
    """Extract valid (index, min, max) fan bounds and polling interval."""
    bounds: dict[int, dict[str, int | None]] = {
        1: {"min": None, "max": None},
        2: {"min": None, "max": None},
    }
    polling = POLLING_DEFAULT
    if raw is None:
        return [], polling
    for line in raw.splitlines():
        stripped = line.strip()
        match = _CONF_LINE.fullmatch(stripped)
        if match is not None:
            value = int(match.group(3))
            if value <= RPM_CEILING:
                bounds[int(match.group(2))][match.group(1)] = value
            continue
        poll_match = _CONF_POLL.fullmatch(stripped)
        if poll_match is not None:
            value = int(poll_match.group(1))
            if 1 <= value <= 60:
                polling = value
    fans: list[tuple[int, int, int]] = []
    for index in (1, 2):
        low = bounds[index]["min"]
        high = bounds[index]["max"]
        if low is not None and high is not None and high > low:
            fans.append((index, low, high))
    return fans, polling


def read_mbpfan_limits(path: str = CONF_PATH) -> dict:
    return parse_conf_limits(read_capped(path, CONF_LIMIT))


def read_mbpfan_profile(path: str = CONF_PATH) -> dict:
    return parse_conf_profile(read_capped(path, CONF_LIMIT))