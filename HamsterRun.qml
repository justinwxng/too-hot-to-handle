import QtQuick
import QtQuick.Shapes

// Mochi and Sora share a trail and clock scale, but run at independent fan speeds.
Item {
  id: run

  property real rate: 0
  property bool spinning: true
  property bool second: false
  property bool windy: false
  property bool externalClock: false
  property real cornerRadius: 0
  property color frameColor: "transparent"
  property int transitionDuration: 1100

  // Continuous blend factor: 0.0 = pure summer, 1.0 = pure winter ski windstorm.
  property real winterMix: windy ? 1.0 : 0.0
  Behavior on winterMix {
    enabled: run.visible
    NumberAnimation {
      duration: run.transitionDuration
      easing.type: Easing.InOutCubic
    }
  }

  readonly property int frames: 12
  property real clock: 0
  readonly property int pose: Math.floor(clock) % frames
  // Walk, diagonal trot, then bound. Keep the same stride phase across rows.
  readonly property int gaitRow: rate < 0.45 ? 0 : rate < 0.75 ? 1 : 2
  readonly property real loopAngle: clock * 2 * Math.PI / 576

  // Every layer completes an integer number of repeats in 576 clock units.
  readonly property real farFrac: ((clock / 288) % 1 + 1) % 1
  readonly property real nearFrac: (clock / 144) % 1
  readonly property real twilightMix: 4.0 * winterMix * (1.0 - winterMix)
  readonly property real tileW: Math.max(run.width, run.height * 2)

  Item {
    id: scene
    anchors.fill: parent
    clip: true

    // 1. Pastel volumetric summer sky + soft sun glow + scrolling 3D clouds.
    Item {
      anchors.fill: parent
      opacity: 1.0 - run.winterMix
      visible: opacity > 0.001

      Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("assets/summer-sky.png")
        fillMode: Image.PreserveAspectCrop
        smooth: true
        mipmap: true
        cache: true
        asynchronous: true
      }

      // Soft concentric atmospheric sun halo
      Rectangle {
        width: parent.height * 0.36
        height: width
        radius: width / 2
        x: parent.width * 0.72 - width / 2
        y: parent.height * (0.20 + 0.14 * run.winterMix) - height / 2
        color: "#FFF4CC"
        opacity: 0.16
      }
      Rectangle {
        width: parent.height * 0.24
        height: width
        radius: width / 2
        x: parent.width * 0.72 - width / 2
        y: parent.height * (0.20 + 0.14 * run.winterMix) - height / 2
        color: "#FFF8DC"
        opacity: 0.26
      }
      Rectangle {
        width: parent.height * 0.16
        height: width
        radius: width / 2
        x: parent.width * 0.72 - width / 2
        y: parent.height * (0.20 + 0.14 * run.winterMix) - height / 2
        gradient: Gradient {
          GradientStop { position: 0.0; color: "#FFFFFF" }
          GradientStop { position: 1.0; color: "#FFE596" }
        }
      }

      ScrollingTile {
        anchors.fill: parent
        tileW: run.tileW
        offsetX: (run.clock / 576) * run.tileW
        source: Qt.resolvedUrl("assets/summer-clouds.png")
      }
    }

    // 2. Twilight sapphire winter sky + luminous moon + gentle stars.
    Item {
      anchors.fill: parent
      opacity: run.winterMix
      visible: opacity > 0.001

      Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("assets/winter-sky.png")
        fillMode: Image.PreserveAspectCrop
        smooth: true
        mipmap: true
        cache: true
        asynchronous: true
      }

      Rectangle {
        width: parent.height * 0.34
        height: width
        radius: width / 2
        x: parent.width * 0.74 - width / 2
        y: parent.height * (0.19 + 0.12 * (1.0 - run.winterMix)) - height / 2
        color: "#A8D5FA"
        opacity: 0.12
      }
      Rectangle {
        width: parent.height * 0.22
        height: width
        radius: width / 2
        x: parent.width * 0.74 - width / 2
        y: parent.height * (0.19 + 0.12 * (1.0 - run.winterMix)) - height / 2
        color: "#D8EEFF"
        opacity: 0.22
      }
      Rectangle {
        width: parent.height * 0.14
        height: width
        radius: width / 2
        x: parent.width * 0.74 - width / 2
        y: parent.height * (0.19 + 0.12 * (1.0 - run.winterMix)) - height / 2
        gradient: Gradient {
          GradientStop { position: 0.0; color: "#FFFFFF" }
          GradientStop { position: 1.0; color: "#CFE8FF" }
        }
      }

      Repeater {
        model: [
          { x: 0.16, y: 0.13, sz: 3.0, ph: 0.2 },
          { x: 0.34, y: 0.22, sz: 2.2, ph: 1.5 },
          { x: 0.50, y: 0.11, sz: 2.8, ph: 2.8 },
          { x: 0.86, y: 0.15, sz: 2.4, ph: 4.5 }
        ]
        delegate: Rectangle {
          required property var modelData
          width: modelData.sz
          height: modelData.sz
          radius: width / 2
          color: "#F2F8FF"
          x: scene.width * modelData.x - width / 2
          y: scene.height * modelData.y - height / 2
          opacity: 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(run.loopAngle * 12 + modelData.ph))
        }
      }
    }

    // 3. Soft peach-lavender dusk/dawn wash peaking halfway between seasons.
    Rectangle {
      anchors.fill: parent
      opacity: 0.46 * run.twilightMix
      visible: opacity > 0.01
      gradient: Gradient {
        GradientStop { position: 0.0; color: "#4D4F8A" }
        GradientStop { position: 0.48; color: "#B884A4" }
        GradientStop { position: 1.0; color: "#F7CBA0" }
      }
    }

    // 4. Distant mountains move at half the foreground speed.
    Item {
      id: farMountains
      anchors.fill: parent
      readonly property real offsetX: run.farFrac * run.tileW

      ScrollingTile {
        anchors.fill: parent
        opacity: 1.0 - run.winterMix
        visible: opacity > 0.001
        tileW: run.tileW
        offsetX: farMountains.offsetX
        source: Qt.resolvedUrl("assets/summer-mountains.png")
      }

      ScrollingTile {
        anchors.fill: parent
        opacity: run.winterMix
        visible: opacity > 0.001
        tileW: run.tileW
        offsetX: farMountains.offsetX
        source: Qt.resolvedUrl("assets/winter-mountains.png")
      }
    }

    // 5. Midground 3D plush trees, meadow/snowfield & sandy/ski trail parallax.
    Item {
      id: nearTrees
      anchors.fill: parent
      readonly property real offsetX: run.nearFrac * run.tileW

      ScrollingTile {
        anchors.fill: parent
        opacity: 1.0 - run.winterMix
        visible: opacity > 0.001
        tileW: run.tileW
        offsetX: nearTrees.offsetX
        source: Qt.resolvedUrl("assets/summer-trees.png")
      }

      ScrollingTile {
        anchors.fill: parent
        opacity: run.winterMix
        visible: opacity > 0.001
        tileW: run.tileW
        offsetX: nearTrees.offsetX
        source: Qt.resolvedUrl("assets/winter-trees.png")
      }
    }

    // 6. Pulsing icy gale slipstream aura + BIG GPU-scrolled back wind ribbons.
    Item {
      id: windAura
      anchors.fill: parent
      opacity: run.winterMix
      visible: opacity > 0.01

      readonly property real pulse: 0.5 + 0.5 * Math.sin(run.loopAngle * 16)

      Rectangle {
        anchors.centerIn: parent
        width: parent.width * (0.98 + 0.05 * windAura.pulse)
        height: width
        radius: width / 2
        color: "#38BDF8"
        opacity: 0.14 + 0.06 * windAura.pulse
      }
      Rectangle {
        anchors.centerIn: parent
        width: parent.width * (0.72 + 0.04 * windAura.pulse)
        height: width * 0.80
        radius: width / 2
        color: "#BAE6FD"
        opacity: 0.16 + 0.05 * windAura.pulse
      }
    }

    Item {
      id: windLayer
      anchors.fill: parent
      opacity: run.winterMix
      visible: opacity > 0.01
      readonly property real offsetX: (((run.clock / 28.8) % 1 + 1) % 1) * run.tileW

      ScrollingTile {
        anchors.fill: parent
        tileW: run.tileW
        offsetX: windLayer.offsetX
        source: Qt.resolvedUrl("assets/winter-wind.png")
      }
    }

    // 7. Change outfits at twilight, keeping a single opaque silhouette.
    Item {
      id: actor
      width: Math.round(Math.min(scene.width, scene.height) * 0.65)
      height: width
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.bottom: parent.bottom
      // Keep the contact line (178 of 200 sprite pixels) on the trail.
      anchors.bottomMargin: Math.round(scene.height * 0.10 - height * 0.11)
      clip: true

      Image {
        id: summerSheet
        width: actor.width * run.frames
        height: actor.height * 3
        x: -run.pose * actor.width
        y: -run.gaitRow * actor.height
        visible: run.winterMix < 0.5 || winterSheet.status !== Image.Ready
        source: run.second
          ? Qt.resolvedUrl("assets/sora-runner-sheet.png")
          : Qt.resolvedUrl("assets/mochi-runner-sheet.png")
        fillMode: Image.Stretch
        smooth: true
        mipmap: true
        cache: true
        asynchronous: true
      }

      Image {
        id: winterSheet
        width: actor.width * run.frames
        height: actor.height
        x: -run.pose * actor.width
        y: 0
        visible: !summerSheet.visible
        source: run.second
          ? Qt.resolvedUrl("assets/sora-overdrive-sheet.png")
          : Qt.resolvedUrl("assets/mochi-overdrive-sheet.png")
        fillMode: Image.Stretch
        smooth: true
        mipmap: true
        cache: true
        asynchronous: true
      }
    }

    // 8. Fast foreground gale blast layer whipping right across the ski hamster!
    Item {
      id: windFrontLayer
      anchors.fill: parent
      opacity: 0.33 * run.winterMix
      visible: opacity > 0.01
      readonly property real offsetX: (((run.clock / 18) % 1 + 1) % 1) * run.tileW

      ScrollingTile {
        anchors.fill: parent
        tileW: run.tileW
        offsetX: windFrontLayer.offsetX
        source: Qt.resolvedUrl("assets/winter-wind-front.png")
      }
    }

    // 9. Keep foreground snow above the eyes or below the skiers.
    Item {
      id: windFront
      anchors.fill: parent
      opacity: run.winterMix
      visible: opacity > 0.01

      Repeater {
        model: [
          { y0: 0.08, w: 0.12, h: 0.010, cycles: 38, ph: 0.04 },
          { y0: 0.24, w: 0.02, h: 0.020, cycles: 24, ph: 0.31 },
          { y0: 0.77, w: 0.02, h: 0.020, cycles: 28, ph: 0.77 },
          { y0: 0.94, w: 0.16, h: 0.012, cycles: 46, ph: 0.52 }
        ]
        delegate: Rectangle {
          required property var modelData
          readonly property real life: (run.clock / 576 * modelData.cycles + modelData.ph) % 1
          width: windFront.width * modelData.w
          height: Math.max(1.8, windFront.height * modelData.h)
          radius: height / 2
          color: "#F8FCFF"
          opacity: 0.68 * Math.sin(life * Math.PI)
          x: -width + life * (windFront.width + width * 2)
          y: windFront.height * (modelData.y0 + 0.03 * Math.sin(life * 6.5 + modelData.ph * 6))
        }
      }
    }
  }

  // Zero-FBO rounded-corner bezel: masks the 4 exterior corners cleanly on
  // every QtQuick backend (offscreen, software, OpenGL, Vulkan, Quickshell).
  Shape {
    id: cornerBezel
    anchors.fill: parent
    visible: run.cornerRadius > 0 && run.frameColor.a > 0
    preferredRendererType: Shape.CurveRenderer

    readonly property real r: Math.max(0, Math.min(run.cornerRadius, width / 2, height / 2))

    ShapePath {
      fillRule: ShapePath.OddEvenFill
      fillColor: run.frameColor
      strokeColor: "transparent"
      strokeWidth: 0

      startX: -1
      startY: -1
      PathLine { x: cornerBezel.width + 1; y: -1 }
      PathLine { x: cornerBezel.width + 1; y: cornerBezel.height + 1 }
      PathLine { x: -1; y: cornerBezel.height + 1 }
      PathLine { x: -1; y: -1 }

      PathMove { x: cornerBezel.r; y: 0 }
      PathLine { x: cornerBezel.width - cornerBezel.r; y: 0 }
      PathArc { x: cornerBezel.width; y: cornerBezel.r; radiusX: cornerBezel.r; radiusY: cornerBezel.r }
      PathLine { x: cornerBezel.width; y: cornerBezel.height - cornerBezel.r }
      PathArc { x: cornerBezel.width - cornerBezel.r; y: cornerBezel.height; radiusX: cornerBezel.r; radiusY: cornerBezel.r }
      PathLine { x: cornerBezel.r; y: cornerBezel.height }
      PathArc { x: 0; y: cornerBezel.height - cornerBezel.r; radiusX: cornerBezel.r; radiusY: cornerBezel.r }
      PathLine { x: 0; y: cornerBezel.r }
      PathArc { x: cornerBezel.r; y: 0; radiusX: cornerBezel.r; radiusY: cornerBezel.r }
    }
  }

  // Fallback internal timer for standalone previews; Panel.qml drives both
  // cards from a single shared 30 FPS timer (externalClock: true).
  Timer {
    id: runTimer
    property double lastTick: 0
    interval: 33
    repeat: true
    running: !run.externalClock && run.visible && run.spinning && run.rate > 0
    onRunningChanged: {
      if (!running) lastTick = 0
    }
    onTriggered: {
      var now = Date.now()
      var dt = lastTick > 0 ? Math.min(0.1, Math.max(0, (now - lastTick) / 1000)) : interval / 1000
      lastTick = now
      run.clock = (run.clock + dt * run.frames * run.rate * 2) % 576
    }
  }
}
