#!/usr/bin/env python3
"""Fixed-path fan curve helper: location and digest checks for the panel."""

from __future__ import annotations

import hashlib
import os
import sys

sys.dont_write_bytecode = True

ROOT_DIR = "/usr/local/libexec/too-hot-to-handle"
HELPER_PATH = f"{ROOT_DIR}/set_fan_mode.py"
DIGEST_NAME = "set_fan_mode.py.sha256"


def helper_path() -> str:
    return HELPER_PATH


def expected_digest_path(plugin_dir: str) -> str:
    return f"{plugin_dir.rstrip('/')}/{DIGEST_NAME}"


def file_digest(path: str) -> str | None:
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


def read_expected_digest(plugin_dir: str) -> str | None:
    path = expected_digest_path(plugin_dir)
    try:
        with open(path, encoding="ascii") as handle:
            text = handle.read().strip().split()
    except OSError:
        return None
    if len(text) != 1 or len(text[0]) != 64:
        return None
    return text[0].lower()


def verify_installed_helper(plugin_dir: str) -> tuple[bool, str]:
    if not os.path.isfile(HELPER_PATH):
        return False, "missing"
    if not os.access(HELPER_PATH, os.X_OK):
        return False, "not-executable"
    actual = file_digest(HELPER_PATH)
    if actual is None:
        return False, "unreadable"
    expected = read_expected_digest(plugin_dir)
    if expected is None:
        return True, "ok"
    if actual.lower() != expected:
        return False, "digest-mismatch"
    return True, "ok"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    if len(args) != 2:
        sys.stderr.write("usage: mode_helper.py <plugin-dir>\n")
        return 2
    ok, reason = verify_installed_helper(args[1])
    if ok:
        print(reason)
        return 0
    print(reason)
    return 1


if __name__ == "__main__":
    sys.exit(main())