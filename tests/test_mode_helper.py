#!/usr/bin/env python3
"""Checks for the fixed-path fan mode helper."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str):
    path = ROOT / name
    spec = importlib.util.spec_from_file_location(name.replace(".", "_"), path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HELPER = load("mode_helper.py")


class ModeHelperTest(unittest.TestCase):
    def test_missing_system_helper_fails(self):
        ok, reason = HELPER.verify_installed_helper(str(ROOT))
        if Path(HELPER.HELPER_PATH).is_file():
            self.skipTest("system helper already installed")
        self.assertFalse(ok)
        self.assertEqual(reason, "missing")


if __name__ == "__main__":
    unittest.main()