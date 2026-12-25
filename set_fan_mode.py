#!/usr/bin/env python3
"""Switch mbpfan between the full-speed profile and a quieter climb.

Max keeps the fans at their floor at or below 30 C and holds them at their
ceiling from 50 C upward. Normal keeps the fans at their floor at or below
55 C, ramps smoothly as temperature rises, and hits the ceiling at 90 C.

Existing fan speed bounds (min_fan*_speed / max_fan*_speed) and
polling_interval from /etc/mbpfan.conf are preserved so this works across
different MacBook models without hardcoded RPMs. If the existing config has
no fan bounds, hardware limits are read from /sys/class/hwmon when present.

Run as root. The only accepted argument is "normal" or "max".
"""

from __future__ import annotations

import math
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import mbpfan_conf

CONF_PATH = mbpfan_conf.CONF_PATH
SYSFS_ROOT = "/sys/class/hwmon"
READ_LIMIT = 64
MAX_HWMON_INDEX = 31
RPM_CEILING = mbpfan_conf.RPM_CEILING
PROFILES = mbpfan_conf.PROFILES

_RPM_RE = re.compile(r"[0-9]{1,6}")


def render_conf(
    mode: str,
    existing_conf: str | None = None,
    fans: list[tuple[int, int, int]] | tuple[tuple[int, int, int], ...] | None = None,
    polling: int | None = None,
) -> str:
    if mode not in PROFILES:
        raise ValueError("mode")
    parsed_fans, parsed_polling = mbpfan_conf.parse_existing_conf(existing_conf)
    chosen_fans = list(fans) if fans is not None else parsed_fans
    chosen_polling = polling if polling is not None else parsed_polling
    temps = PROFILES[mode]
    lines = ["[general]"]
    for index, floor, ceiling in chosen_fans:
        lines.append(f"min_fan{index}_speed = {floor}")
        lines.append(f"max_fan{index}_speed = {ceiling}")
    lines.append(f"low_temp = {temps['low']}")
    lines.append(f"high_temp = {temps['high']}")
    lines.append(f"max_temp = {temps['max']}")
    lines.append(f"polling_interval = {chosen_polling}")
    return "\n".join(lines) + "\n"


def rising_rpm(temp: int, floor: int, ceiling: int, high: int, top: int) -> int:
    """Speed mbpfan picks while the temperature is climbing."""
    if temp <= high:
        return floor
    if temp >= top:
        return ceiling
    steps = (temp - high) * (temp - high + 1) // 2
    span = (top - high) * (top - high + 1) / 2.0
    speed = math.ceil(floor + steps * ((ceiling - floor) / span))
    if speed < floor:
        return floor
    if speed > ceiling:
        return ceiling
    return int(speed)


def write_conf(text: str, path: str) -> None:
    if type(path) is not str or not path.startswith("/") or "\0" in path:
        raise ValueError("conf path")
    if any(part == ".." for part in path.split("/")):
        raise ValueError("conf path")
    directory = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(prefix=".mbpfan.", dir=directory)
    encoded = text.encode("ascii")
    try:
        written = os.write(fd, encoded)
        if written != len(encoded):
            raise OSError("short write")
        os.fsync(fd)
        os.fchmod(fd, 0o644)
        os.close(fd)
        fd = -1
        os.replace(tmp, path)
        tmp = ""
    finally:
        if fd >= 0:
            os.close(fd)
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def read_existing_conf(path: str = CONF_PATH) -> str | None:
    """Read the live config, or None when it is missing. Refuse unreadable paths."""
    if not os.path.exists(path):
        return None
    raw = mbpfan_conf.read_capped(path, mbpfan_conf.CONF_LIMIT)
    if raw is None:
        raise PermissionError("mbpfan.conf is not readable")
    return raw


def probe_hardware_fans(hwmon_root: str = SYSFS_ROOT) -> list[tuple[int, int, int]]:
    """Read applesmc fan min/max limits from sysfs when mbpfan.conf lacks them."""
    chip = None
    for index in range(MAX_HWMON_INDEX + 1):
        raw = mbpfan_conf.read_capped(f"{hwmon_root}/hwmon{index}/name", READ_LIMIT)
        if raw is not None and raw.strip() == "applesmc":
            chip = index
            break
    if chip is None:
        return []
    fans: list[tuple[int, int, int]] = []
    for fan_index in (1, 2):
        low_raw = mbpfan_conf.read_capped(f"{hwmon_root}/hwmon{chip}/fan{fan_index}_min", READ_LIMIT)
        high_raw = mbpfan_conf.read_capped(f"{hwmon_root}/hwmon{chip}/fan{fan_index}_max", READ_LIMIT)
        if low_raw is None or high_raw is None:
            continue
        low_txt, high_txt = low_raw.strip(), high_raw.strip()
        if _RPM_RE.fullmatch(low_txt) is None or _RPM_RE.fullmatch(high_txt) is None:
            continue
        low, high = int(low_txt), int(high_txt)
        if 0 <= low < high <= RPM_CEILING:
            fans.append((fan_index, low, high))
    return fans


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    if len(args) != 2 or args[1] not in PROFILES:
        sys.stderr.write("usage: set_fan_mode.py normal|max\n")
        return 2
    if os.geteuid() != 0:
        sys.stderr.write("mbpfan mode needs root\n")
        return 1
    try:
        existing = read_existing_conf(CONF_PATH)
    except PermissionError:
        sys.stderr.write("mbpfan.conf is not readable\n")
        return 1
    parsed_fans, polling = mbpfan_conf.parse_existing_conf(existing)
    if not parsed_fans:
        parsed_fans = probe_hardware_fans(SYSFS_ROOT)
    write_conf(render_conf(args[1], fans=parsed_fans, polling=polling), CONF_PATH)
    completed = subprocess.run(
        ["/usr/bin/systemctl", "restart", "mbpfan"],
        check=False,
    )
    return 0 if completed.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())