#!/usr/bin/env python3
"""Static safety, privacy, and original-asset checks for Too Hot to Handle (omarchy-too-hot-to-handle)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML = [ROOT / "Panel.qml", ROOT / "HamsterRun.qml", ROOT / "PixelMark.qml"]
TEXT_FILES = QML + [
    ROOT / "FanModel.js",
    ROOT / "FanSceneCard.qml",
    ROOT / "ModeSegmentButton.qml",
    ROOT / "ScrollingTile.qml",
    ROOT / "read_fans.py",
    ROOT / "set_fan_mode.py",
    ROOT / "mbpfan_conf.py",
    ROOT / "mode_helper.py",
    ROOT / "manifest.json",
    ROOT / "i18n" / "en.json",
]


class QmlSafetyTest(unittest.TestCase):
    def test_every_text_item_is_plain_text(self):
        for path in QML:
            lines = path.read_text(encoding="utf-8").splitlines()
            seen = 0
            for index, line in enumerate(lines):
                if line.strip() != "Text {":
                    continue
                seen += 1
                self.assertLess(index + 1, len(lines), path.name)
                self.assertEqual(lines[index + 1].strip(), "textFormat: Text.PlainText", path.name)
            if path.name == "Panel.qml":
                self.assertGreaterEqual(seen, 5)

    def test_no_rich_text_or_shell_interpolation(self):
        banned = (
            "Text.AutoText",
            "Text.RichText",
            "Text.StyledText",
            "Text.MarkdownText",
            "showTooltip",
            "bar.run",
            "execDetached",
            "XMLHttpRequest",
            "eval(",
            "Function(",
            "sh -c",
            "bash -c",
        )
        for path in QML:
            text = path.read_text(encoding="utf-8")
            for token in banned:
                self.assertNotIn(token, text, f"{path.name} contains {token}")

    def test_no_copyrighted_references_or_network_urls(self):
        forbidden = ("hamtaro", "bijou", "pfwuvlwpslc", "youtube")
        for path in TEXT_FILES:
            text = path.read_text(encoding="utf-8").lower()
            for token in forbidden:
                self.assertNotIn(token, text, f"{path.name} contains {token}")
        for asset in (ROOT / "assets").rglob("*"):
            lower = asset.name.lower()
            for token in forbidden:
                self.assertNotIn(token, lower, f"asset {asset.name} contains {token}")
        for path in QML + [ROOT / "read_fans.py", ROOT / "set_fan_mode.py"]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("http://", text, path.name)
            self.assertNotIn("https://", text, path.name)

    def test_reader_and_mode_commands_are_fixed(self):
        text = (ROOT / "Panel.qml").read_text(encoding="utf-8")
        self.assertIn('command: ["/usr/bin/python3", "-I", "-B", root.readerPath(), "watch"]', text)
        self.assertNotIn("StdioCollector", text)
        self.assertNotIn("refreshFans", text)
        self.assertIn('readonly property string pluginDir:', text)
        self.assertIn('path.slice(-12) !== "read_fans.py"', text)
        self.assertIn('readonly property string modeHelperPath:', text)
        self.assertIn("/usr/local/libexec/too-hot-to-handle/set_fan_mode.py", text)
        self.assertNotIn("pluginDir + \"/set_fan_mode.py\"", text)
        self.assertIn("omarchy.polkit expect", text)
        self.assertIn("/usr/bin/pkexec /usr/bin/python3", text)
        self.assertNotIn("wheel-jazz.ogg", text)
        self.assertNotIn("wheel-rock.ogg", text)
        self.assertNotIn("mpv", text)
        self.assertNotIn('"/usr/bin/sudo"', text)
        self.assertIn('setMode("normal")', text)
        self.assertIn('setMode("max")', text)
        self.assertNotIn("setMode(root.mode)", text)
        self.assertNotIn("setMode(parsed", text)
        self.assertIn("paceForIndex", text)
        self.assertIn("fanByIndex", text)
        self.assertIn("readonly property bool vertical: !!(bar && bar.vertical)", text)
        self.assertIn("readonly property int barSize:", text)
        self.assertIn("implicitWidth: vertical ? barSize : button.implicitWidth", text)
        self.assertIn("implicitHeight: vertical ? button.implicitHeight : barSize", text)

    def test_appearance_toggle_writes_only_light_or_dark(self):
        text = (ROOT / "Panel.qml").read_text(encoding="utf-8")
        self.assertIn('if (next !== "light" && next !== "dark") return', text)
        self.assertIn("entry.appearance = next", text)
        self.assertIn("root.toggleAppearance()", text)
        self.assertIn("id: themeButton", text)
        self.assertIn("id: themeIcon", text)
        self.assertIn("if (chosen === \"light\") return true", text)
        self.assertIn("if (chosen === \"dark\") return false", text)
        self.assertIn("readonly property bool overdrive: FanModel.isOverdrive(peakRpm)", text)
        self.assertIn("readonly property bool isLight: !overdrive && preferredLight", text)
        self.assertIn("windy: root.overdrive", text)
        self.assertNotIn("appearance = parsed", text)
        self.assertNotIn("appearance = fan", text)
        catalog = json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog["theme.toLight"], "Light mode")
        self.assertEqual(catalog["theme.toDark"], "Dark mode")

    def test_tooltip_never_exposes_dynamic_labels(self):
        text = (ROOT / "Panel.qml").read_text(encoding="utf-8")
        self.assertIn("tooltipText: root.barTooltip", text)
        start = text.index("readonly property string barTooltip")
        block = text[start:text.index("\n  }\n", start)]
        self.assertNotIn("label", block)
        self.assertIn("formatNumber(fans[i].rpm)", block)
        self.assertNotIn("tooltipText: fan", text)
        self.assertNotIn("tooltipText: modelData", text)
        self.assertNotIn("text: settings", text)
        self.assertNotIn("text: root.settings", text)
        self.assertIn('strings.t("panel.temp")', text)

    def test_local_assets_and_audio_only(self):
        panel = (ROOT / "Panel.qml").read_text(encoding="utf-8")
        run = (ROOT / "HamsterRun.qml").read_text(encoding="utf-8")
        mark = (ROOT / "PixelMark.qml").read_text(encoding="utf-8")
        self.assertNotIn("wheel.png", run)
        self.assertIn('Qt.resolvedUrl("assets/summer-sky.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/summer-clouds.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/winter-sky.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/summer-mountains.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/summer-trees.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/winter-mountains.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/winter-trees.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/winter-wind.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/winter-wind-front.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/mochi-runner-sheet.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/sora-runner-sheet.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/mochi-overdrive-sheet.png")', run)
        self.assertIn('Qt.resolvedUrl("assets/sora-overdrive-sheet.png")', run)
        self.assertIn("property real winterMix:", run)
        self.assertIn("Behavior on winterMix", run)
        self.assertIn("id: sceneClock", panel)
        self.assertIn("FanSceneCard {", panel)
        self.assertIn("ModeSegmentButton {", panel)
        fan_card = (ROOT / "FanSceneCard.qml").read_text(encoding="utf-8")
        self.assertIn("externalClock: true", fan_card)
        self.assertIn("ScrollingTile {", run)
        self.assertIn('Qt.resolvedUrl("assets/bar-mark/0" + mark.pose + ".png")', mark)
        self.assertIn('Qt.resolvedUrl("assets/bar-mark-winter/0" + mark.pose + ".png")', mark)
        self.assertIn("sourceSize.width: 32", mark)
        self.assertIn("sourceSize.height: 28", mark)
        self.assertIn("property real winterMix:", mark)
        self.assertIn("Behavior on winterMix", mark)
        self.assertNotIn("AnimatedImage", mark)
        self.assertNotIn("Repeater", mark)
        self.assertNotIn("onFire", run)
        self.assertNotIn("fireBack", run)
        self.assertEqual(len(list((ROOT / "assets" / "bar-mark").glob("*.png"))), 6)
        self.assertEqual(len(list((ROOT / "assets" / "bar-mark-winter").glob("*.png"))), 6)
        self.assertIn("run.frames * run.rate", run)
        self.assertNotIn("rotation:", run)
        self.assertNotIn("Canvas {", panel)
        self.assertNotIn("mpv", panel)
        self.assertNotIn("wheel-jazz.ogg", panel)
        self.assertNotIn("wheel-rock.ogg", panel)
        self.assertFalse((ROOT / "assets" / "wheel.png").exists())
        self.assertFalse((ROOT / "assets" / "wheel-jazz.ogg").exists())
        self.assertFalse((ROOT / "assets" / "wheel-rock.ogg").exists())
        self.assertFalse((ROOT / "assets" / "wheel-theme.ogg").exists())
        for img in (
            "summer-sky.png",
            "summer-clouds.png",
            "winter-sky.png",
            "summer-mountains.png",
            "summer-trees.png",
            "winter-mountains.png",
            "winter-trees.png",
            "winter-wind.png",
            "winter-wind-front.png",
            "mochi-runner-sheet.png",
            "sora-runner-sheet.png",
            "mochi-overdrive-sheet.png",
            "sora-overdrive-sheet.png",
        ):
            self.assertTrue((ROOT / "assets" / img).is_file(), img)

    def test_fan_cards_survive_a_new_reading(self):
        text = (ROOT / "Panel.qml").read_text(encoding="utf-8")
        self.assertIn("model: root.fans.length", text)
        self.assertNotIn("model: root.fans\n", text)

    def test_mode_switch_waits_for_pkexec(self):
        text = (ROOT / "Panel.qml").read_text(encoding="utf-8")
        self.assertIn("if (modeBusy || next === mode) return", text)
        self.assertIn("onExited: function(exitCode, exitStatus)", text)
        self.assertIn("exitCode === 126", text)
        self.assertIn("exitCode === 127", text)
        self.assertIn('strings.t("mode.error")', text)
        self.assertIn('strings.t("mode.denied")', text)
        self.assertIn("modeHelperReady", text)


if __name__ == "__main__":
    unittest.main()
