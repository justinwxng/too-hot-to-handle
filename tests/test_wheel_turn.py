#!/usr/bin/env python3
"""Verify the hand-drawn landscape tiles, sprite sheets, and bar icons."""

from __future__ import annotations

import importlib.util
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def dims(path: Path) -> tuple[int, int]:
    out = subprocess.check_output(
        ["magick", "identify", "-format", "%w %h", str(path)]
    ).decode().strip()
    w, h = out.split()
    return int(w), int(h)


class WheelTurnTest(unittest.TestCase):
    def test_popup_plays_twelve_original_run_frames(self):
        text = (ROOT / "HamsterRun.qml").read_text(encoding="utf-8")
        self.assertIn("readonly property int frames: 12", text)
        self.assertNotIn("assets/wheel.png", text)
        self.assertFalse((ASSETS / "wheel.png").exists())
        self.assertIn("farFrac", text)
        self.assertIn("nearFrac", text)
        self.assertIn("winterMix", text)
        self.assertNotIn("rotation:", text)
        for sky in ("summer-sky.png", "winter-sky.png"):
            self.assertIn(f"assets/{sky}", text)
            self.assertEqual(dims(ASSETS / sky), (200, 200), sky)
        for tile in (
            "summer-clouds.png",
            "summer-mountains.png",
            "summer-trees.png",
            "winter-mountains.png",
            "winter-trees.png",
            "winter-wind.png",
            "winter-wind-front.png",
        ):
            self.assertIn(f"assets/{tile}", text)
            self.assertEqual(dims(ASSETS / tile), (400, 200), tile)
        for sheet in (
            "mochi-runner-sheet.png",
            "sora-runner-sheet.png",
            "mochi-overdrive-sheet.png",
            "sora-overdrive-sheet.png",
        ):
            self.assertIn(f"assets/{sheet}", text)
            w, h = dims(ASSETS / sheet)
            rows = 3 if "runner" in sheet else 1
            self.assertEqual((w, h), (12 * 200, rows * 200), sheet)

    def test_bar_mark_has_six_crisp_frames(self):
        for folder in ("bar-mark", "bar-mark-winter"):
            frames = sorted((ASSETS / folder).glob("*.png"))
            self.assertEqual([p.name for p in frames], [f"{i:02d}.png" for i in range(6)], folder)
            for frame in frames:
                self.assertEqual(dims(frame), (96, 80), f"{folder}/{frame.name}")

    def test_gait_tracks_trail_and_loops_without_slipping(self):
        script = ROOT / "scripts" / "generate_art.py"
        if not script.is_file():
            self.skipTest("scripts/generate_art.py not shipped in installed plugin")
        spec = importlib.util.spec_from_file_location("generate_art", script)
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        for gait in ("walk", "trot", "bound"):
            contacts = []
            for frame in range(12):
                planted = set()
                for paw in range(4):
                    x, lift = module.gait_offset(frame, gait, paw)
                    self.assertEqual((x, lift), module.gait_offset(frame + 12, gait, paw))
                    if lift == 0:
                        planted.add(paw)
                        next_x, next_lift = module.gait_offset(frame + 1, gait, paw)
                        if next_lift == 0:
                            self.assertAlmostEqual((next_x - x) * 0.65, 400 / 144)
                contacts.append(planted)
            if gait == "walk":
                self.assertTrue(all(len(paws) >= 2 for paws in contacts))
                strikes = [paws - contacts[i - 1] for i, paws in enumerate(contacts)]
                self.assertEqual([s for s in strikes if s], [{0}, {3}, {2}, {1}])
            elif gait == "trot":
                self.assertIn({0, 3}, contacts)
                self.assertIn({1, 2}, contacts)
                self.assertTrue(all(contacts))
            else:
                self.assertIn({0, 2}, contacts)
                self.assertIn({1, 3}, contacts)
                self.assertIn(set(), contacts)


if __name__ == "__main__":
    unittest.main()
