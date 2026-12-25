import QtQuick
import "FanModel.js" as FanModel

// Pixel-art plush hamster running icon for the bar. Uses tiny decoded pixmaps
// (sourceSize 32x28) and a calm Wayland bar repaint cadence (~2-9 FPS),
// deferring off-season frame loading and smoothly crossfading at 5,000 RPM.
Item {
  id: mark

  property real rate: 0
  property bool spinning: true
  property bool windy: false
  property int transitionDuration: 900

  property real winterMix: windy ? 1.0 : 0.0
  Behavior on winterMix {
    enabled: mark.visible
    NumberAnimation {
      duration: mark.transitionDuration
      easing.type: Easing.InOutCubic
    }
  }

  readonly property int frames: 6
  readonly property int rawHold: spinning ? FanModel.frameHoldMs(rate) : 0
  readonly property int frameHold: rawHold > 0 ? Math.max(110, Math.round((rawHold * 2.2) / 25) * 25) : 0
  property int pose: 0

  clip: true

  Rectangle {
    anchors.fill: parent
    color: "transparent"
  }

  // Subtle frost-blue Liquid Glass glow behind the bar hamster when > 5000 RPM.
  Rectangle {
    anchors.fill: parent
    anchors.margins: 1
    opacity: mark.winterMix
    visible: opacity > 0.01
    radius: width / 2
    gradient: Gradient {
      GradientStop { position: 0.0; color: "#007CC4FA" }
      GradientStop { position: 0.48; color: "#4890D0FC" }
      GradientStop { position: 1.0; color: "#880EA5E9" }
    }
  }

  Image {
    id: summerRunner
    anchors.fill: parent
    opacity: 1.0 - mark.winterMix
    visible: opacity > 0.001
    source: opacity > 0.001 ? Qt.resolvedUrl("assets/bar-mark/0" + mark.pose + ".png") : ""
    sourceSize.width: 32
    sourceSize.height: 28
    fillMode: Image.PreserveAspectFit
    smooth: false
    mipmap: false
    cache: true
  }

  Image {
    id: winterRunner
    anchors.fill: parent
    opacity: mark.winterMix
    visible: opacity > 0.001
    source: opacity > 0.001 ? Qt.resolvedUrl("assets/bar-mark-winter/0" + mark.pose + ".png") : ""
    sourceSize.width: 32
    sourceSize.height: 28
    fillMode: Image.PreserveAspectFit
    smooth: false
    mipmap: false
    cache: true
  }

  Timer {
    interval: Math.max(110, mark.frameHold)
    repeat: true
    running: mark.visible && mark.frameHold > 0
    onTriggered: mark.pose = (mark.pose + 1) % mark.frames
  }
}
