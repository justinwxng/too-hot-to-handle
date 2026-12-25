#!/usr/bin/env python3
"""Reader tests. Run with python3 -B so nothing writes bytecode into the plugin."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "read_fans.py"


def load_reader():
    spec = importlib.util.spec_from_file_location("too_hot_to_handle_read_fans", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load read_fans.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


READER = load_reader()


def unavailable(temp=None):
    return {
        "ok": False,
        "tempC": temp,
        "mode": "custom",
        "lowTemp": None,
        "highTemp": None,
        "maxTemp": None,
        "fans": [],
    }


def write_chip(root: Path, index: int, fans: dict, name: str = "applesmc") -> None:
    chip = root / f"hwmon{index}"
    chip.mkdir(parents=True)
    (chip / "name").write_text(name + "\n", encoding="utf-8")
    for fan_index, fields in fans.items():
        for key, value in fields.items():
            (chip / f"fan{fan_index}_{key}").write_text(str(value), encoding="utf-8")


class ReadFansTest(unittest.TestCase):
    def test_default_root_is_the_real_sysfs(self):
        self.assertEqual(READER.SYSFS_ROOT, "/sys/class/hwmon")

    def test_reads_two_fans_and_strips_markup_from_the_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 2, {
                1: {
                    "input": "4200",
                    "min": "1200",
                    "max": "6000",
                    "target": "4200",
                    "label": '<img src="https://example.invalid/tracker">',
                },
                2: {
                    "input": "3800",
                    "min": "1300",
                    "max": "6400",
                    "target": "3790",
                    "label": "Exhaust fan  ",
                },
            })
            (root / "hwmon0").mkdir()
            (root / "hwmon0" / "name").write_text("coretemp\n", encoding="utf-8")
            payload = READER.read_fans(str(root), str(root / "missing.conf"))
        self.assertTrue(payload["ok"])
        self.assertEqual([fan["index"] for fan in payload["fans"]], [1, 2])
        label = payload["fans"][0]["label"]
        self.assertNotIn("<", label)
        self.assertNotIn(">", label)
        self.assertNotIn('"', label)
        self.assertLessEqual(len(label), 32)
        self.assertEqual(payload["fans"][0]["rpm"], 4200)
        self.assertEqual(payload["fans"][0]["target"], 4200)
        self.assertEqual(payload["fans"][1]["label"], "Exhaust fan")
        self.assertEqual(payload["fans"][1]["rpm"], 3800)

    def test_ignores_a_symlink_and_a_non_numeric_speed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = Path(tmp) / "outside"
            outside.write_text("99999\n", encoding="utf-8")
            write_chip(root, 0, {
                1: {"input": "1000", "min": "1000", "max": "2000", "target": "1000", "label": "Intake"},
                2: {"min": "1000", "max": "2000", "target": "1500", "label": "Exhaust"},
            })
            leaked = root / "hwmon0" / "fan2_input"
            leaked.symlink_to(outside)
            (root / "hwmon0" / "fan1_input").write_text("not-a-number\n", encoding="utf-8")
            payload = READER.read_fans(str(root), str(root / "missing.conf"))
        self.assertEqual(payload, unavailable())
        self.assertNotIn("99999", json.dumps(payload))

    def test_does_not_read_past_hwmon31_or_a_directory_posing_as_a_fan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 32, {1: {"input": "1000", "label": "Too high"}})
            chip = root / "hwmon4"
            chip.mkdir()
            (chip / "name").write_text("applesmc\n", encoding="utf-8")
            (chip / "fan1_input").mkdir()
            payload = READER.read_fans(str(root), str(root / "missing.conf"))
        self.assertEqual(payload, unavailable())

    def test_uses_mbpfan_limits_and_ignores_a_symlink_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 0, {
                1: {"input": "4200", "min": "1200", "max": "6000", "target": "4200", "label": "Intake fan"},
            })
            conf = root / "mbpfan.conf"
            conf.write_text(
                "\n".join([
                    "[general]",
                    "min_fan1_speed = 1200",
                    "max_fan1_speed = 5000",
                    "min_fan2_speed = 1300",
                    'max_fan2_speed = <img src="https://example.invalid/tracker">',
                    "comment = <script>alert(1)</script>",
                ]) + "\n",
                encoding="utf-8",
            )
            payload = READER.read_fans(str(root), str(conf))
            linked = root / "linked.conf"
            linked.symlink_to("/etc/passwd")
            ignored = READER.read_mbpfan_limits(str(linked))
        self.assertEqual(payload["fans"][0]["scaleMin"], 1200)
        self.assertEqual(payload["fans"][0]["scaleMax"], 5000)
        self.assertEqual(ignored, {1: {"min": None, "max": None}, 2: {"min": None, "max": None}})
        self.assertNotIn("script", json.dumps(payload))
        self.assertNotIn("<", json.dumps(payload))

    def test_rejects_parent_segments_in_the_root(self):
        with self.assertRaises(ValueError):
            READER.read_fans("/tmp/hwmon/../../etc")

    def test_main_ignores_arguments_and_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 0, {
                1: {
                    "input": "2000",
                    "min": "1000",
                    "max": "4000",
                    "target": "1800",
                    "label": '<img src="https://example.invalid/tracker">',
                },
            })
            original_root = READER.SYSFS_ROOT
            original_argv = sys.argv
            try:
                READER.SYSFS_ROOT = str(root)
                sys.argv = ["read_fans.py", "/etc/passwd", "--fan", str(root / "secret")]
                os.environ["MBPFAN_ROOT"] = "/etc"
                os.environ["PYTHONPATH"] = str(root)
                stdout = sys.stdout
                sys.stdout = captured = _Capture()
                try:
                    self.assertEqual(READER.main(), 0)
                finally:
                    sys.stdout = stdout
            finally:
                READER.SYSFS_ROOT = original_root
                sys.argv = original_argv
        payload = json.loads(captured.getvalue())
        self.assertEqual(payload["fans"][0]["rpm"], 2000)
        self.assertNotIn("<", payload["fans"][0]["label"])
        self.assertNotIn("passwd", captured.getvalue())

    def test_reports_the_hottest_coretemp_in_celsius(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 0, {1: {"input": "2000", "label": "Intake"}})
            core = root / "hwmon1"
            core.mkdir()
            (core / "name").write_text("coretemp\n", encoding="utf-8")
            (core / "temp1_input").write_text("63000\n", encoding="utf-8")
            (core / "temp2_input").write_text("78500\n", encoding="utf-8")
            (core / "temp3_input").write_text(
                '<img src="https://example.invalid/tracker">\n', encoding="utf-8"
            )
            (core / "temp33_input").write_text("140000\n", encoding="utf-8")
            (core / "temp4_input").symlink_to("/etc/passwd")
            other = root / "hwmon2"
            other.mkdir()
            (other / "name").write_text("nvme\n", encoding="utf-8")
            (other / "temp1_input").write_text("120000\n", encoding="utf-8")
            payload = READER.read_fans(str(root), str(root / "missing.conf"))
        self.assertEqual(payload["tempC"], 78)
        self.assertEqual(payload["fans"][0]["rpm"], 2000)
        rendered = json.dumps(payload)
        self.assertNotIn("passwd", rendered)
        self.assertNotIn("<", rendered)

    def test_rejects_an_overlong_fan_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 0, {1: {"input": "1" * 80, "label": "Intake"}})
            payload = READER.read_fans(str(root), str(root / "missing.conf"))
        self.assertEqual(payload, unavailable())

    def test_names_the_saved_max_curve_and_the_normal_climb(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_chip(root, 0, {1: {"input": "2000", "label": "Intake"}})
            conf = root / "mbpfan.conf"
            conf.write_text(
                "\n".join([
                    "[general]",
                    "min_fan1_speed = 1200",
                    "max_fan1_speed = 5000",
                    "low_temp = 30",
                    "high_temp = 30",
                    "max_temp = 50",
                    "note = <img src=\"https://example.invalid/tracker\">",
                ]) + "\n",
                encoding="utf-8",
            )
            payload = READER.read_fans(str(root), str(conf))
            conf.write_text("low_temp = 55\nhigh_temp = 55\nmax_temp = 90\n", encoding="utf-8")
            normal = READER.read_mbpfan_profile(str(conf))
            conf.write_text("low_temp = <img src=\"x\">\n", encoding="utf-8")
            junk = READER.read_mbpfan_profile(str(conf))
        self.assertEqual(payload["mode"], "max")
        self.assertEqual(payload["lowTemp"], 30)
        self.assertEqual(payload["maxTemp"], 50)
        self.assertEqual(normal, {"mode": "normal", "low": 55, "high": 55, "max": 90})
        self.assertEqual(junk["mode"], "custom")
        self.assertNotIn("<", json.dumps(payload))


class _Capture:
    def __init__(self):
        self.parts = []

    def write(self, text):
        self.parts.append(text)
        return len(text)

    def getvalue(self):
        return "".join(self.parts)

    def flush(self):
        pass


def write_conf(path: Path, low: int, high: int, top: int) -> None:
    path.write_text(
        "min_fan1_speed = 1200\nmax_fan1_speed = 5000\n"
        f"low_temp = {low}\nhigh_temp = {high}\nmax_temp = {top}\n",
        encoding="utf-8",
    )


class WatcherTest(unittest.TestCase):
    def make_root(self, root: Path) -> None:
        write_chip(root, 3, {
            1: {"input": "2000", "min": "1200", "max": "6000", "target": "2000", "label": "<b>Intake</b>"},
            2: {"input": "2100", "min": "1300", "max": "6400", "target": "2100", "label": "Exhaust"},
        })
        core = root / "hwmon1"
        core.mkdir()
        (core / "name").write_text("coretemp\n", encoding="utf-8")
        (core / "temp1_input").write_text("50000\n", encoding="utf-8")
        (core / "temp2_input").write_text("61000\n", encoding="utf-8")

    def test_matches_the_one_shot_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            conf = root / "mbpfan.conf"
            write_conf(conf, 55, 55, 90)
            watcher = READER.Watcher(str(root), str(conf))
            try:
                self.assertEqual(watcher.read(now=100.0), READER.read_fans(str(root), str(conf)))
            finally:
                watcher.close()

    def test_rereads_open_files_and_notices_a_new_curve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            conf = root / "mbpfan.conf"
            write_conf(conf, 55, 55, 90)
            watcher = READER.Watcher(str(root), str(conf))
            try:
                first = watcher.read(now=100.0)
                (root / "hwmon3" / "fan1_input").write_text("4321\n", encoding="utf-8")
                (root / "hwmon1" / "temp1_input").write_text("88000\n", encoding="utf-8")
                write_conf(conf, 30, 30, 50)
                os.utime(conf, ns=(1, 1))
                second = watcher.read(now=101.0)
            finally:
                watcher.close()
        self.assertEqual(first["fans"][0]["rpm"], 2000)
        self.assertEqual(first["tempC"], 61)
        self.assertEqual(first["mode"], "normal")
        self.assertNotIn("<", first["fans"][0]["label"])
        self.assertEqual(second["fans"][0]["rpm"], 4321)
        self.assertEqual(second["tempC"], 88)
        self.assertEqual(second["mode"], "max")

    def test_looks_for_the_chip_again_when_it_disappears(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            watcher = READER.Watcher(str(root), str(root / "missing.conf"))
            try:
                self.assertTrue(watcher.read(now=100.0)["ok"])
                # Like sysfs after a resume: the old files stop answering and
                # the chip comes back under another hwmon number.
                for fan_index in (1, 2):
                    (root / "hwmon3" / f"fan{fan_index}_input").write_text("gone\n", encoding="utf-8")
                (root / "hwmon3").rename(root / "hwmon7")
                (root / "hwmon7" / "name").write_text("other\n", encoding="utf-8")
                write_chip(root, 0, {1: {"input": "1800", "label": "Intake"}})
                gone = watcher.read(now=101.0)
                back = watcher.read(now=131.0)
            finally:
                watcher.close()
        self.assertFalse(gone["ok"])
        self.assertTrue(back["ok"])
        self.assertEqual(back["fans"][0]["rpm"], 1800)

    def test_watch_prints_only_changes_and_stops_at_end_of_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            read_fd, write_fd = os.pipe()
            original = dict(READER.PACE)
            try:
                READER.PACE.update({"fast": 0.01, "slow": 0.01})
                os.write(write_fd, b"fast\nbogus\n")
                os.close(write_fd)
                captured = _Capture()
                code = READER.watch(read_fd, captured, str(root), str(root / "missing.conf"))
            finally:
                READER.PACE.clear()
                READER.PACE.update(original)
                os.close(read_fd)
        lines = captured.getvalue().splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["fans"][1]["rpm"], 2100)

    def test_watch_now_command_emits_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            read_fd, write_fd = os.pipe()
            original = dict(READER.PACE)
            try:
                READER.PACE.update({"fast": 5.0, "slow": 5.0})
                os.write(write_fd, b"now\n")
                os.close(write_fd)
                captured = _Capture()
                code = READER.watch(read_fd, captured, str(root), str(root / "missing.conf"))
            finally:
                READER.PACE.clear()
                READER.PACE.update(original)
                os.close(read_fd)
        lines = captured.getvalue().splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], lines[1])

    def test_only_the_word_watch_starts_watching(self):
        original = sys.argv
        called = []
        real_watch = READER.watch
        try:
            READER.watch = lambda *a, **k: called.append(True) or 0
            sys.argv = ["read_fans.py", "watch", "/etc"]
            stdout = sys.stdout
            sys.stdout = _Capture()
            try:
                READER.main()
            finally:
                sys.stdout = stdout
            self.assertEqual(called, [])
            sys.argv = ["read_fans.py", "watch"]
            READER.main()
            self.assertEqual(called, [True])
        finally:
            READER.watch = real_watch
            sys.argv = original


if __name__ == "__main__":
    unittest.main()
