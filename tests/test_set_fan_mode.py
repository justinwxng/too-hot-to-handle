#!/usr/bin/env python3
"""Tests for generalized mbpfan curve switching."""

from __future__ import annotations

import importlib.util
import os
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


MODE = load("set_fan_mode.py")
READER = load("read_fans.py")
CONF = load("mbpfan_conf.py")


class SetFanModeTest(unittest.TestCase):
    def test_profiles_match_the_reader(self):
        self.assertEqual(MODE.PROFILES["max"], CONF.PROFILES["max"])
        self.assertEqual(MODE.PROFILES["normal"], CONF.PROFILES["normal"])
        self.assertEqual(READER._PROFILES["max"], CONF.PROFILES["max"])

    def test_preserves_existing_fan_bounds_and_polling(self):
        existing = (
            "[general]\n"
            "min_fan1_speed = 1800\n"
            "max_fan1_speed = 5800\n"
            "min_fan2_speed = 1900\n"
            "max_fan2_speed = 6100\n"
            "low_temp = 40\n"
            "high_temp = 50\n"
            "max_temp = 80\n"
            "polling_interval = 2\n"
        )
        rendered = MODE.render_conf("max", existing_conf=existing)
        self.assertIn("min_fan1_speed = 1800\n", rendered)
        self.assertIn("max_fan1_speed = 5800\n", rendered)
        self.assertIn("min_fan2_speed = 1900\n", rendered)
        self.assertIn("max_fan2_speed = 6100\n", rendered)
        self.assertIn("low_temp = 30\n", rendered)
        self.assertIn("high_temp = 30\n", rendered)
        self.assertIn("max_temp = 50\n", rendered)
        self.assertIn("polling_interval = 2\n", rendered)

        normal = MODE.render_conf("normal", existing_conf=existing)
        self.assertIn("low_temp = 55\n", normal)
        self.assertIn("high_temp = 55\n", normal)
        self.assertIn("max_temp = 90\n", normal)
        self.assertIn("max_fan1_speed = 5800\n", normal)
        self.assertNotIn("<", normal)

    def test_works_for_single_fan_and_missing_bounds(self):
        single = "min_fan1_speed = 2000\nmax_fan1_speed = 6200\n"
        rendered = MODE.render_conf("normal", existing_conf=single)
        self.assertIn("min_fan1_speed = 2000\n", rendered)
        self.assertIn("max_fan1_speed = 6200\n", rendered)
        self.assertNotIn("fan2", rendered)

        empty = MODE.render_conf("max", existing_conf=None)
        self.assertNotIn("min_fan", empty)
        self.assertIn("max_temp = 50\n", empty)
        self.assertIn("polling_interval = 1\n", empty)

        with self.assertRaises(ValueError):
            MODE.render_conf('<img src="https://example.invalid/tracker">')

    def test_probes_hardware_limits_when_conf_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chip = root / "hwmon2"
            chip.mkdir()
            (chip / "name").write_text("applesmc\n", encoding="utf-8")
            (chip / "fan1_min").write_text("1250\n", encoding="utf-8")
            (chip / "fan1_max").write_text("6000\n", encoding="utf-8")
            (chip / "fan2_min").write_text("1350\n", encoding="utf-8")
            (chip / "fan2_max").write_text("6400\n", encoding="utf-8")
            self.assertEqual(
                MODE.probe_hardware_fans(str(root)),
                [(1, 1250, 6000), (2, 1350, 6400)],
            )

    def test_normal_rises_with_temperature_and_stays_under_max(self):
        normal = MODE.PROFILES["normal"]
        hottest = MODE.PROFILES["max"]
        previous = -1
        for temp in (56, 60, 70, 80, 85, 89):
            speed = MODE.rising_rpm(temp, 1250, 5000, normal["high"], normal["max"])
            self.assertGreater(speed, previous)
            self.assertLess(speed, 5000)
            previous = speed
        self.assertEqual(MODE.rising_rpm(55, 1250, 5000, normal["high"], normal["max"]), 1250)
        self.assertEqual(MODE.rising_rpm(90, 1250, 5000, normal["high"], normal["max"]), 5000)
        self.assertEqual(MODE.rising_rpm(80, 1250, 5000, hottest["high"], hottest["max"]), 5000)

    def test_refuses_unreadable_existing_conf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mbpfan.conf"
            path.symlink_to("/etc/passwd")
            with self.assertRaises(PermissionError):
                MODE.read_existing_conf(str(path))

    def test_refuses_to_write_without_root_or_a_known_mode(self):
        self.assertNotEqual(os.geteuid(), 0)
        self.assertEqual(MODE.main(["set_fan_mode.py", "normal"]), 1)
        self.assertEqual(MODE.main(["set_fan_mode.py", "turbo"]), 2)
        self.assertEqual(MODE.main(["set_fan_mode.py"]), 2)

    def test_writes_only_the_rendered_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mbpfan.conf"
            text = MODE.render_conf("normal", fans=[(1, 1250, 5000)])
            MODE.write_conf(text, str(path))
            self.assertEqual(path.read_text(encoding="utf-8"), text)
            self.assertEqual(path.stat().st_mode & 0o777, 0o644)
        with self.assertRaises(ValueError):
            MODE.write_conf(text, "/tmp/../etc/mbpfan.conf")


if __name__ == "__main__":
    unittest.main()
