import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "FanModel.js" as FanModel

// Mochi and Sora bound across a soft 3D summer valley diorama at or below
// 5,000 RPM, smoothly crossfading into a winter alpine ski windstorm above
// 5,000 RPM inside an Apple Liquid Glass popup. A single shared 30 FPS timer
// drives both cards while the popup is open, and a single gated watcher reads
// sysfs via cached fds with zero allocations on unchanged ticks.
Panel {
  id: root
  moduleName: "too-hot-to-handle.fans"
  ipcTarget: "too-hot-to-handle.fans"

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  property var fans: []
  property var tempC: null
  property string mode: ""
  property var lowTemp: null
  property var highTemp: null
  property var maxTemp: null
  property bool applyingMode: false
  // The curve asked for via pkexec, until it finishes. Keeps a second click
  // from starting a second authorization prompt.
  property string pendingMode: ""
  property string modeError: ""
  // False until the first reading arrives or the reader gives up, so the popup
  // says "Reading" instead of flashing "not available".
  property bool loaded: false
  property string lastPayload: ""
  property int readerFailures: 0
  property bool modeHelperReady: false

  readonly property string modeHelperPath: "/usr/local/libexec/too-hot-to-handle/set_fan_mode.py"

  readonly property bool vertical: !!(bar && bar.vertical)
  readonly property int barSize: bar && bar.barSize ? bar.barSize : Style.bar.sizeHorizontal
  readonly property string fixedEdge: "center"

  readonly property bool hasFans: fans.length > 0
  readonly property var topFan: paceFan()
  readonly property real topPace: FanModel.runRateForFan(topFan)
  readonly property int peakRpm: {
    var best = 0
    for (var i = 0; i < fans.length; i++) {
      if (fans[i].rpm > best) best = fans[i].rpm
    }
    return best
  }
  readonly property bool overdrive: FanModel.isOverdrive(peakRpm)
  readonly property bool modeBusy: applyingMode || pendingMode !== ""

  // The bar tooltip carries the numbers, so hovering answers "how hot, how
  // fast" without opening the popup. Only numbers reach it, never labels.
  readonly property string barTooltip: {
    if (!loaded) return strings.t("bar.tooltip")
    if (!hasFans) return strings.t("bar.tooltip.unavailable")
    var speeds = []
    for (var i = 0; i < fans.length; i++) speeds.push(Commons.I18n.formatNumber(fans[i].rpm))
    var line = strings.t("bar.tooltip.rpm").arg(speeds.join(" · "))
    if (tempC !== null) line = strings.t("bar.tooltip.temp").arg(line).arg(Commons.I18n.formatNumber(tempC))
    return line
  }

  function channelLuminance(value) {
    var c = Number(value)
    if (!isFinite(c)) return 0
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)
  }

  // "light" and "dark" pin the panel. Anything else, including a missing
  // key, follows the shell. The value is never drawn as text. Above 5000 RPM
  // (overdrive), the panel MUST switch to dark mode without erasing the user's
  // saved preference, restoring it once the fans cool back down.
  readonly property bool preferredLight: {
    var chosen = ""
    if (settings && settings.appearance !== undefined && settings.appearance !== null)
      chosen = String(settings.appearance)
    if (chosen === "light") return true
    if (chosen === "dark") return false
    var bg = Commons.Color.background
    var lum = 0.2126 * channelLuminance(bg.r)
      + 0.7152 * channelLuminance(bg.g)
      + 0.0722 * channelLuminance(bg.b)
    return lum >= 0.4
  }
  readonly property bool isLight: !overdrive && preferredLight

  // The bar shows whichever fan is further through its range, so a single
  // hot fan makes the wheel pick up even if the other one is still jogging.
  function paceFan() {
    var best = null
    var bestT = -1
    for (var i = 0; i < fans.length; i++) {
      var t = FanModel.runRateForFan(fans[i])
      if (!best || t > bestT) {
        bestT = t
        best = fans[i]
      }
    }
    return best
  }

  // Resolve this plugin's directory dynamically so it works under any install
  // path or plugin folder name. Reject unsafe characters or parent segments.
  readonly property string pluginDir: {
    var raw = decodeURIComponent(String(Qt.resolvedUrl(".")).replace(/^(file|qs):\/\//, "")).replace(/\/+$/, "")
    if (/^[A-Za-z0-9._\/-]+$/.test(raw) && raw.charAt(0) === "/" && raw.indexOf("..") === -1)
      return raw
    var home = String(Quickshell.env("HOME") || "")
    if (!/^[A-Za-z0-9._\/-]+$/.test(home) || home.charAt(0) !== "/" || home.indexOf("..") !== -1) return ""
    return home + "/.config/omarchy/plugins/too-hot-to-handle.fans"
  }

  // The reader lives beside this widget and is passed as one argv element.
  function readerPath() {
    if (pluginDir === "") return ""
    var path = pluginDir + "/read_fans.py"
    if (path.slice(-12) !== "read_fans.py") return ""
    return path
  }

  // Each property is only written when it changed, so an unchanged
  // temperature or mode does not re-run every binding that reads it.
  function ingest(raw) {
    if (raw === null || raw === undefined) return
    var text = String(raw).replace(/^\s+|\s+$/g, "")
    if (text === "" || text === lastPayload) return
    var parsed = FanModel.parsePayload(text)
    if (!parsed) return
    lastPayload = text
    readerFailures = 0
    fans = parsed.fans
    if (tempC !== parsed.tempC) tempC = parsed.tempC
    if (mode !== parsed.mode) mode = parsed.mode
    if (lowTemp !== parsed.lowTemp) lowTemp = parsed.lowTemp
    if (highTemp !== parsed.highTemp) highTemp = parsed.highTemp
    if (maxTemp !== parsed.maxTemp) maxTemp = parsed.maxTemp
    loaded = true
  }

  function modeDetail() {
    if (pendingMode !== "")
      return strings.t("mode.pending")
    if (modeError !== "")
      return modeError
    if (mode === "normal" && lowTemp !== null && maxTemp !== null)
      return strings.t("mode.normal.detail").arg(Commons.I18n.formatNumber(lowTemp)).arg(Commons.I18n.formatNumber(maxTemp))
    if (mode === "max" && maxTemp !== null)
      return strings.t("mode.max.detail").arg(Commons.I18n.formatNumber(maxTemp))
    if (mode === "custom")
      return strings.t("mode.custom.detail")
    return ""
  }

  function checkModeHelper() {
    if (pluginDir === "" || helperCheck.running) return
    helperCheck.command = ["/usr/bin/python3", "-I", "-B", pluginDir + "/mode_helper.py", pluginDir]
    helperCheck.running = true
  }

  function setMode(next) {
    if (next !== "normal" && next !== "max") return
    if (modeBusy || next === mode) return
    if (!modeHelperReady) {
      modeError = strings.t("mode.helperMissing")
      checkModeHelper()
      return
    }
    var helper = modeHelperPath
    var reason = strings.t("mode.polkitReason")
    applyingMode = true
    pendingMode = next
    modeError = ""
    modeProc.command = ["/bin/bash", "-c",
      'omarchy-shell -q omarchy.polkit expect "/usr/bin/python3 -I -B $1 $2" "$3"\n' +
      'exec /usr/bin/pkexec /usr/bin/python3 -I -B "$1" "$2"',
      helper, next, reason]
    modeProc.running = true
  }

  function toggleAppearance() {
    if (overdrive) return
    persistAppearance(preferredLight ? "dark" : "light")
  }

  // Writes only the two fixed names back onto this widget's shell.json entry.
  function persistAppearance(next) {
    if (next !== "light" && next !== "dark") return
    var entry = { id: moduleName }
    var current = settings || {}
    for (var existing in current) {
      if (existing !== "id" && existing !== "appearance") entry[existing] = current[existing]
    }
    entry.appearance = next
    settings = entry
    if (bar && bar.shell && typeof bar.shell.updateEntryInline === "function")
      bar.shell.updateEntryInline(moduleName, entry)
  }

  // One long-lived reader replaces a python start every second. It is told
  // to read every second while the popup is open and every 5 seconds for
  // the bar alone, emitting JSON only when the reading changes.
  function setPace() {
    if (fanProc.running) fanProc.write(opened ? "fast\n" : "slow\n")
  }

  // Keep both cards on one timer, keyed by hardware fan index (1 / 2).
  property real fanClock1: 0
  property real fanClock2: 4

  function fanByIndex(index) {
    for (var i = 0; i < fans.length; i++) {
      if (fans[i].index === index) return fans[i]
    }
    return null
  }

  function paceForIndex(index) {
    return FanModel.runRateForFan(fanByIndex(index))
  }

  Timer {
    id: sceneClock
    property double lastTick: 0
    interval: 33
    repeat: true
    running: root.opened && root.visible && root.hasFans && root.topPace > 0
    onRunningChanged: {
      if (!running) lastTick = 0
    }
    onTriggered: {
      var now = Date.now()
      var dt = lastTick > 0 ? Math.min(0.1, Math.max(0, (now - lastTick) / 1000)) : interval / 1000
      lastTick = now
      root.fanClock1 = (root.fanClock1 + dt * 24 * root.paceForIndex(1)) % 576
      root.fanClock2 = (root.fanClock2 + dt * 24 * root.paceForIndex(2)) % 576
    }
  }

  function fanLabel(fan) {
    if (fan.label !== "") return fan.label
    return strings.t(fan.index === 2 ? "fan.fallback.2" : "fan.fallback.1")
  }

  // Left/right bars size the slot from the bar thickness; top/bottom bars
  // keep the icon slot. BarIconButton already swaps its own hit area.
  implicitWidth: vertical ? barSize : button.implicitWidth
  implicitHeight: vertical ? button.implicitHeight : barSize

  onOpenedChanged: {
    setPace()
    if (opened) {
      modeError = ""
      checkModeHelper()
    }
  }

  onVisibleChanged: {
    if (visible && !loaded && readerPath() === "") loaded = true
  }

  Timer {
    id: readerGrace
    interval: 6000
    repeat: false
    running: root.visible && !root.loaded && root.readerPath() !== "" && !fanProc.running
    onTriggered: root.loaded = true
  }

  Timer {
    id: readerStall
    interval: 8000
    repeat: false
    running: root.visible && !root.loaded && fanProc.running
    onTriggered: root.loaded = true
  }

  Process {
    id: fanProc
    stdinEnabled: true
    command: ["/usr/bin/python3", "-I", "-B", root.readerPath(), "watch"]
    running: root.bar !== null && root.visible && root.readerPath() !== "" && !readerRestart.running
    onRunningChanged: {
      if (running) {
        root.readerFailures = 0
        readerRestart.interval = 1000
        root.setPace()
      }
    }
    stdout: SplitParser {
      onRead: function(line) { root.ingest(line) }
    }
    onExited: {
      // Back off when it keeps failing: 1s, 2s, 4s ... up to a minute.
      root.readerFailures = Math.min(root.readerFailures + 1, 7)
      readerRestart.interval = Math.min(60000, 500 * Math.pow(2, root.readerFailures))
      readerRestart.restart()
    }
  }

  Timer {
    id: readerRestart
    interval: 1000
  }

  Process {
    id: helperCheck
    onExited: function(exitCode) {
      root.modeHelperReady = exitCode === 0
    }
  }

  Process {
    id: modeProc
    onExited: function(exitCode, exitStatus) {
      root.applyingMode = false
      root.pendingMode = ""
      if (exitCode === 0) {
        root.modeError = ""
        if (fanProc.running) fanProc.write("now\n")
      } else if (exitCode === 126) {
        // User dismissed the polkit prompt.
        root.modeError = ""
      } else if (exitCode === 127) {
        root.modeError = strings.t("mode.denied")
      } else {
        root.modeError = strings.t("mode.error")
      }
    }
  }

  Component.onCompleted: {
    if (root.readerPath() === "") root.loaded = true
    root.checkModeHelper()
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    tooltipText: root.barTooltip
    iconComponent: Component {
      PixelMark {
        spinning: root.hasFans
        rate: root.topPace
        windy: root.overdrive
        transitionDuration: Style.duration(900)
        opacity: root.hasFans ? 1 : 0.45
      }
    }
    onPressed: function(buttonCode) {
      if (buttonCode === Qt.LeftButton) root.toggle()
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: panel.loadedContent
    // The shell's themed popup frame stays hidden so the warm dark walnut
    // panel is the only box while this popup is open.
    padding: 0
    borderSpec: Border.none()
    contentWidth: panel.fittedContentWidth(Style.space(376))
    contentHeight: panel.fittedContentHeight(panel.loadedContentHeight, Style.space(536))

    content: PanelKeyCatcher {
      id: keyCatcher
      implicitHeight: body.implicitHeight
      anchors.fill: parent
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }
      // N and M pick the curve, T flips light/dark.
      onTextKey: function(text, modifiers) {
        if ((modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) !== 0) return
        var key = String(text).toLowerCase()
        if (key === "n") root.setMode("normal")
        else if (key === "m") root.setMode("max")
        else if (key === "t") root.toggleAppearance()
      }

      // KeyboardPanel paints its own BorderSurface with Style.cornerRadius
      // behind our content; make that backing surface transparent so body's
      // rounded corners show cleanly over the desktop.
      Component.onCompleted: {
        var holder = parent ? parent.parent : null
        var surface = holder ? holder.parent : null
        if (surface && surface.color !== undefined) {
          surface.color = "transparent"
        }
      }

      Rectangle {
        id: body
        anchors.fill: parent
        implicitHeight: card.implicitHeight + Style.space(32)
        radius: Style.space(22)
        color: body.surfaceBg
        border.width: 1
        border.color: body.glassBorder
        clip: true

        Behavior on color {
          enabled: root.opened
          ColorAnimation {
            duration: Style.duration(900)
            easing.type: Easing.InOutCubic
          }
        }
        Behavior on border.color {
          enabled: root.opened
          ColorAnimation {
            duration: Style.duration(900)
            easing.type: Easing.InOutCubic
          }
        }

        // Apple Liquid Glass curved top specular sheen
        Rectangle {
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.top: parent.top
          height: parent.height * 0.44
          radius: parent.radius
          gradient: Gradient {
            GradientStop { position: 0.0; color: root.isLight ? "#8CFFFFFF" : (root.overdrive ? "#28A8DCFF" : "#1CFFFFFF") }
            GradientStop { position: 0.42; color: root.isLight ? "#30FFFFFF" : "#08FFFFFF" }
            GradientStop { position: 1.0; color: "#00FFFFFF" }
          }
        }

        // Inner top glass rim highlight hairline
        Rectangle {
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.top: parent.top
          anchors.leftMargin: Style.space(22)
          anchors.rightMargin: Style.space(22)
          height: 1
          color: root.isLight ? "#BFFFFFFF" : (root.overdrive ? "#59B8E2FF" : "#33FFFFFF")
        }

        // Soft glacial sapphire mist along the bottom edge during winter overdrive.
        Rectangle {
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.bottom: parent.bottom
          height: parent.height * 0.40
          radius: parent.radius
          opacity: root.overdrive ? 1.0 : 0.0
          visible: opacity > 0.01
          gradient: Gradient {
            GradientStop { position: 0.0; color: "#005EB4F0" }
            GradientStop { position: 0.60; color: "#1C5EB4F0" }
            GradientStop { position: 1.0; color: "#368ED0FC" }
          }

          Behavior on opacity {
            enabled: root.opened
            NumberAnimation {
              duration: Style.duration(900)
              easing.type: Easing.InOutCubic
            }
          }
        }

        // Apple Liquid Glass translucent palette. Follows the shell unless Light
        // or Dark is pinned; shifts smoothly to sapphire-midnight frosted glass
        // in winter overdrive (>5000 RPM).
        readonly property bool light: root.isLight
        readonly property color surfaceBg: root.overdrive
          ? Qt.rgba(12 / 255, 20 / 255, 36 / 255, 0.84)
          : (light ? Qt.rgba(248 / 255, 251 / 255, 255 / 255, 0.80) : Qt.rgba(20 / 255, 24 / 255, 32 / 255, 0.80))
        readonly property color surfaceCard: root.overdrive
          ? Qt.rgba(18 / 255, 28 / 255, 46 / 255, 0.94)
          : (light ? Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.94) : Qt.rgba(26 / 255, 30 / 255, 38 / 255, 0.94))
        readonly property color surfaceRaised: root.overdrive
          ? Qt.rgba(40 / 255, 58 / 255, 88 / 255, 0.72)
          : (light ? Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.88) : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.14))
        readonly property color surfaceTrack: root.overdrive
          ? Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.10)
          : (light ? Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.08) : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.10))
        readonly property color surfaceHover: light
          ? Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.05)
          : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.08)
        readonly property color glassBorder: root.overdrive
          ? Qt.rgba(165 / 255, 220 / 255, 255 / 255, 0.42)
          : (light ? Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.72) : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.16))
        readonly property color hairline: root.overdrive
          ? Qt.rgba(165 / 255, 220 / 255, 255 / 255, 0.24)
          : (light ? Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.09) : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.11))
        readonly property color hairlineStrong: root.overdrive
          ? Qt.rgba(165 / 255, 220 / 255, 255 / 255, 0.36)
          : (light ? Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.85) : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.20))
        readonly property color topHighlight: light
          ? Qt.rgba(1, 1, 1, 0.90)
          : Qt.rgba(1, 1, 1, 0.22)
        readonly property color textPrimary: light ? "#111827" : "#F3F6FB"
        readonly property color textSecondary: light ? "#475569" : "#AEBACB"
        readonly property color textMuted: light ? "#64748B" : "#8A99AE"
        readonly property color accent: light ? "#D97706" : "#F59E0B"
        readonly property color semanticHot: light ? "#E11D48" : "#FB7185"
        readonly property color semanticCalm: light ? "#10B981" : "#34D399"

        readonly property string uiFont: "Adwaita Sans"
        readonly property string monoFont: Style.font.family

        readonly property color statusColor: {
          if (!root.hasFans) return textMuted
          if (root.topPace >= 0.8) return semanticHot
          if (root.topPace >= 0.45) return accent
          return semanticCalm
        }

        // The dot sits beside the temperature, so it reads the temperature
        // against the active curve: calm while the fans idle, amber while
        // mbpfan ramps them, red at or past full speed.
        readonly property color tempColor: {
          if (root.tempC === null) return textMuted
          if (root.maxTemp !== null && root.tempC >= root.maxTemp) return semanticHot
          if (root.highTemp !== null && root.tempC > root.highTemp) return accent
          if (root.highTemp !== null) return semanticCalm
          return statusColor
        }

        Column {
          id: card
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.top: parent.top
          anchors.margins: Style.space(16)
          spacing: Style.space(16)

          Item {
            width: parent.width
            height: Style.space(32)

            Rectangle {
              id: modeTrack
              anchors.left: parent.left
              anchors.right: headerControls.left
              anchors.rightMargin: Style.space(12)
              height: parent.height
              radius: height / 2
              color: body.surfaceTrack
              border.width: 1
              border.color: body.hairline
              opacity: root.modeBusy ? 0.55 : 1.0

              Behavior on color {
                enabled: root.opened
                ColorAnimation {
                  duration: Style.duration(900)
                  easing.type: Easing.InOutCubic
                }
              }
              Behavior on border.color {
                enabled: root.opened
                ColorAnimation {
                  duration: Style.duration(900)
                  easing.type: Easing.InOutCubic
                }
              }
              Behavior on opacity {
                enabled: root.opened
                NumberAnimation {
                  duration: Style.duration(160)
                  easing.type: Easing.OutCubic
                }
              }

              // Sliding Liquid Glass pill thumb behind active Normal / Max segment
              Rectangle {
                id: modeThumb
                readonly property bool showThumb: root.mode === "normal" || root.mode === "max"
                visible: showThumb
                y: Style.space(3)
                width: (modeTrack.width - Style.space(10)) / 2
                height: modeTrack.height - Style.space(6)
                x: root.mode === "max"
                  ? Style.space(3) + width + Style.space(4)
                  : Style.space(3)
                radius: height / 2
                color: body.surfaceRaised
                border.width: 1
                border.color: body.hairlineStrong
                clip: true

                Behavior on x {
                  enabled: root.opened
                  NumberAnimation {
                    duration: Style.duration(240)
                    easing.type: Easing.OutCubic
                  }
                }
                Behavior on color {
                  enabled: root.opened
                  ColorAnimation {
                    duration: Style.duration(900)
                    easing.type: Easing.InOutCubic
                  }
                }
              }

              Row {
                anchors.fill: parent
                anchors.margins: Style.space(3)
                spacing: Style.space(4)

                ModeSegmentButton {
                  strings: strings
                  body: body
                  panelOpen: root.opened
                  modeBusy: root.modeBusy
                  mode: root.mode
                  pendingMode: root.pendingMode
                  modeName: "normal"
                  switchHint: strings.t("mode.switchHint")
                  activeDetail: root.modeDetail()
                  onChoose: root.setMode("normal")
                }

                ModeSegmentButton {
                  strings: strings
                  body: body
                  panelOpen: root.opened
                  modeBusy: root.modeBusy
                  mode: root.mode
                  pendingMode: root.pendingMode
                  modeName: "max"
                  switchHint: strings.t("mode.switchHint")
                  activeDetail: root.modeDetail()
                  onChoose: root.setMode("max")
                }
              }
            }

            Row {
              id: headerControls
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              spacing: Style.space(8)

              Rectangle {
                visible: root.tempC !== null
                anchors.verticalCenter: parent.verticalCenter
                height: Style.space(28)
                width: tempRow.implicitWidth + Style.space(18)
                radius: height / 2
                color: body.surfaceTrack
                border.width: 1
                border.color: body.hairline

                Row {
                  id: tempRow
                  anchors.centerIn: parent
                  spacing: Style.space(6)

                  Rectangle {
                    width: Style.space(6)
                    height: width
                    radius: width / 2
                    anchors.verticalCenter: parent.verticalCenter
                    color: body.tempColor

                    Behavior on color {
                      enabled: root.opened
                      ColorAnimation {
                        duration: Style.duration(180)
                        easing.type: Easing.OutCubic
                      }
                    }
                  }

                  Text {
                    textFormat: Text.PlainText
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.tempC === null ? "" : strings.t("panel.temp").arg(Commons.I18n.formatNumber(root.tempC))
                    color: body.textPrimary
                    font.family: body.monoFont
                    font.pixelSize: Style.space(12)
                    font.weight: Font.Medium

                    Behavior on color {
                      enabled: root.opened
                      ColorAnimation {
                        duration: Style.duration(900)
                        easing.type: Easing.InOutCubic
                      }
                    }
                  }
                }
              }

              Rectangle {
                id: themeButton
                width: Style.space(28)
                height: Style.space(28)
                radius: height / 2
                color: themeArea.pressed
                  ? body.surfaceRaised
                  : (themeArea.containsMouse ? body.surfaceRaised : body.surfaceTrack)
                border.width: 1
                border.color: themeArea.containsMouse ? body.hairlineStrong : body.hairline
                scale: !root.overdrive && themeArea.pressed ? 0.94 : 1.0
                opacity: root.overdrive ? 0.38 : 1.0
                Behavior on opacity {
                  enabled: root.opened
                  NumberAnimation {
                    duration: Style.duration(900)
                    easing.type: Easing.InOutCubic
                  }
                }
                Accessible.role: Accessible.Button
                Accessible.name: root.overdrive
                  ? strings.t("theme.lockedOverdrive")
                  : (root.isLight ? strings.t("theme.toDark") : strings.t("theme.toLight"))
                Accessible.onPressAction: root.toggleAppearance()

                Behavior on color {
                  enabled: root.opened
                  ColorAnimation {
                    duration: Style.duration(140)
                    easing.type: Easing.OutCubic
                  }
                }
                Behavior on scale {
                  enabled: root.opened
                  NumberAnimation {
                    duration: Style.duration(120)
                    easing.type: Easing.OutCubic
                  }
                }

                Text {
                  textFormat: Text.PlainText
                  id: themeIcon
                  anchors.centerIn: parent
                  // md-weather_night and md-white_balance_sunny
                  text: root.isLight ? "\u{F0594}" : "\u{F0599}"
                  color: themeArea.containsMouse ? body.textPrimary : body.textMuted
                  font.family: body.monoFont
                  font.pixelSize: Style.space(15)

                  Behavior on color {
                    enabled: root.opened
                    ColorAnimation {
                      duration: Style.duration(140)
                      easing.type: Easing.OutCubic
                    }
                  }
                }

                MouseArea {
                  id: themeArea
                  anchors.fill: parent
                  hoverEnabled: true
                  enabled: true
                  cursorShape: root.overdrive ? Qt.ArrowCursor : Qt.PointingHandCursor
                  onClicked: root.toggleAppearance()

                  PanelToolTip {
                    visible: root.opened && themeArea.containsMouse
                    text: root.overdrive
                      ? strings.t("theme.lockedOverdrive")
                      : (root.isLight ? strings.t("theme.toDark") : strings.t("theme.toLight"))
                    panelBackground: body.surfaceRaised
                    panelForeground: body.textPrimary
                    panelBorder: body.hairlineStrong
                    fontFamily: body.uiFont
                  }
                }
              }

              Rectangle {
                id: closeButton
                width: Style.space(28)
                height: Style.space(28)
                radius: height / 2
                color: closeArea.pressed
                  ? body.surfaceRaised
                  : (closeArea.containsMouse ? body.surfaceRaised : body.surfaceTrack)
                border.width: 1
                border.color: closeArea.containsMouse ? body.hairlineStrong : body.hairline
                scale: closeArea.pressed ? 0.94 : 1.0
                Accessible.role: Accessible.Button
                Accessible.name: strings.t("panel.close")
                Accessible.onPressAction: root.close()

                Behavior on color {
                  enabled: root.opened
                  ColorAnimation {
                    duration: Style.duration(140)
                    easing.type: Easing.OutCubic
                  }
                }
                Behavior on scale {
                  enabled: root.opened
                  NumberAnimation {
                    duration: Style.duration(120)
                    easing.type: Easing.OutCubic
                  }
                }

                Text {
                  textFormat: Text.PlainText
                  id: closeIcon
                  anchors.centerIn: parent
                  // md-close
                  text: "\u{F0156}"
                  color: closeArea.containsMouse ? body.textPrimary : body.textMuted
                  font.family: body.monoFont
                  font.pixelSize: Style.space(15)

                  Behavior on color {
                    enabled: root.opened
                    ColorAnimation {
                      duration: Style.duration(140)
                      easing.type: Easing.OutCubic
                    }
                  }
                }

                MouseArea {
                  id: closeArea
                  anchors.fill: parent
                  hoverEnabled: true
                  cursorShape: Qt.PointingHandCursor
                  onClicked: root.close()

                  PanelToolTip {
                    visible: root.opened && closeArea.containsMouse
                    text: strings.t("panel.close")
                    panelBackground: body.surfaceRaised
                    panelForeground: body.textPrimary
                    panelBorder: body.hairlineStrong
                    fontFamily: body.uiFont
                  }
                }
              }
            }
          }

          // Unavailable empty state.
          Rectangle {
            visible: !root.hasFans
            width: parent.width
            implicitHeight: unavailableText.implicitHeight + Style.space(32)
            radius: Style.space(12)
            color: body.surfaceCard
            border.width: 1
            border.color: body.hairline

            Behavior on color {
              enabled: root.opened
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }
            Behavior on border.color {
              enabled: root.opened
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }

            Text {
              textFormat: Text.PlainText
              id: unavailableText
              anchors.left: parent.left
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              anchors.margins: Style.space(16)
              text: root.loaded ? strings.t("panel.unavailable") : strings.t("panel.loading")
              color: body.textSecondary
              font.family: body.uiFont
              font.pixelSize: Style.space(13)
              wrapMode: Text.WordWrap
              horizontalAlignment: Text.AlignHCenter
            }
          }

          // Hero moment: paired seasonal landscape viewports and live RPM instruments.
          Row {
            visible: root.hasFans
            width: parent.width
            spacing: Style.space(12)

            // A count, not the array: a fresh reading every second keeps the
            // same two cards (and their animated scenes) instead of tearing
            // them down and building them again, which reset the run.
            Repeater {
              model: root.fans.length
              delegate: FanSceneCard {
                required property int index
                readonly property int cards: Math.max(1, root.fans.length)
                readonly property var fanEntry: root.fans[index] || ({ index: index + 1, label: "", rpm: 0 })

                modelData: fanEntry
                strings: strings
                body: body
                panelOpen: root.opened
                panelVisible: root.visible
                overdrive: root.overdrive
                isLight: root.isLight
                fanCount: cards
                cardWidth: cards === 1 ? card.width : (card.width - Style.space(12)) / 2
                clock: modelData.index === 2 ? root.fanClock2 : root.fanClock1
                fanLabelFn: root.fanLabel
              }
            }
          }

          Text {
            textFormat: Text.PlainText
            visible: root.pendingMode !== "" || root.modeError !== "" || root.mode === "custom"
            width: parent.width
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            text: root.modeDetail()
            color: root.modeError !== "" ? body.semanticHot : body.textMuted
            font.family: body.uiFont
            font.pixelSize: Style.space(12)
            font.weight: Font.Normal

            Behavior on color {
              enabled: root.opened
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }
          }
        }
      }
    }
  }
}
