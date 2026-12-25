import QtQuick
import qs.Commons
import qs.Ui

Rectangle {
  id: seg

  required property var strings
  required property var body
  required property bool panelOpen
  required property bool modeBusy
  required property string mode
  required property string pendingMode
  required property string modeName
  required property string switchHint
  required property string activeDetail

  readonly property bool active: mode === modeName
  readonly property bool pending: pendingMode === modeName

  signal choose()

  Accessible.role: Accessible.Button
  Accessible.name: strings.t(modeName === "normal" ? "mode.normal" : "mode.max")
  Accessible.checkable: true
  Accessible.checked: active
  Accessible.onPressAction: seg.choose()

  signal pressed()

  width: parent ? (parent.width - Style.space(4)) / 2 : Style.space(80)
  height: parent ? parent.height : Style.space(28)
  radius: height / 2
  color: !active && area.containsMouse ? body.surfaceHover : "transparent"
  scale: !active && area.pressed ? 0.97 : 1.0
  clip: true

  Behavior on color {
    enabled: panelOpen
    ColorAnimation {
      duration: Style.duration(150)
      easing.type: Easing.OutCubic
    }
  }
  Behavior on scale {
    enabled: panelOpen
    NumberAnimation {
      duration: Style.duration(120)
      easing.type: Easing.OutCubic
    }
  }

  Row {
    anchors.centerIn: parent
    spacing: Style.space(6)

    Rectangle {
      visible: seg.active || seg.pending
      width: Style.space(6)
      height: width
      radius: width / 2
      anchors.verticalCenter: parent.verticalCenter
      color: seg.active ? body.accent : "transparent"
      border.width: seg.active ? 0 : 1
      border.color: body.accent
    }

    Text {
      textFormat: Text.PlainText
      anchors.verticalCenter: parent.verticalCenter
      text: strings.t(modeName === "normal" ? "mode.normal" : "mode.max")
      color: seg.active ? body.textPrimary : body.textSecondary
      font.family: body.uiFont
      font.pixelSize: Style.space(13)
      font.weight: seg.active ? Font.Medium : Font.Normal

      Behavior on color {
        enabled: panelOpen
        ColorAnimation {
          duration: Style.duration(150)
          easing.type: Easing.OutCubic
        }
      }
    }
  }

  MouseArea {
    id: area
    anchors.fill: parent
    hoverEnabled: true
    enabled: !modeBusy
    cursorShape: seg.active ? Qt.ArrowCursor : Qt.PointingHandCursor
    onClicked: seg.choose()

    PanelToolTip {
      visible: panelOpen && area.containsMouse && text !== ""
      text: seg.active ? seg.activeDetail : seg.switchHint
      panelBackground: body.surfaceRaised
      panelForeground: body.textPrimary
      panelBorder: body.hairlineStrong
      fontFamily: body.uiFont
    }
  }
}