import QtQuick
import qs.Commons as Commons
import qs.Ui
import "FanModel.js" as FanModel

Rectangle {
  id: fanCard

  required property var strings
  required property var body
  required property bool panelOpen
  required property bool panelVisible
  required property bool overdrive
  required property bool isLight
  required property var modelData
  required property int cardWidth
  required property int fanCount
  required property real clock
  required property var fanLabelFn

  readonly property real pace: FanModel.runRateForFan(modelData)
  readonly property int pacePercent: Math.round(pace * 100)
  readonly property color meterColor: FanModel.isOverdrive(modelData.rpm)
    ? "#7BB8E0"
    : (pace >= 0.8 ? body.semanticHot : body.accent)

  width: cardWidth
  implicitHeight: fanCardCol.implicitHeight + Style.space(24)
  radius: Style.space(16)
  color: body.surfaceCard
  border.width: 1
  border.color: overdrive
    ? Qt.rgba(165 / 255, 220 / 255, 255 / 255, 0.36)
    : body.hairline
  clip: true

  Behavior on color {
    enabled: panelOpen
    ColorAnimation {
      duration: Style.duration(900)
      easing.type: Easing.InOutCubic
    }
  }
  Behavior on border.color {
    enabled: panelOpen
    ColorAnimation {
      duration: Style.duration(900)
      easing.type: Easing.InOutCubic
    }
  }

  Rectangle {
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.bottom: parent.bottom
    height: parent.height * 0.38
    radius: parent.radius
    opacity: FanModel.isOverdrive(modelData.rpm) ? 1.0 : 0.0
    visible: opacity > 0.01
    gradient: Gradient {
      GradientStop { position: 0.0; color: "#005EB4F0" }
      GradientStop { position: 0.62; color: "#1C5EB4F0" }
      GradientStop { position: 1.0; color: "#348ED0FC" }
    }

    Behavior on opacity {
      enabled: panelOpen
      NumberAnimation {
        duration: Style.duration(900)
        easing.type: Easing.InOutCubic
      }
    }
  }

  Column {
    id: fanCardCol
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.top: parent.top
    anchors.margins: Style.space(12)
    spacing: Style.space(12)

    Item {
      width: parent.width
      height: fanCount === 1 ? Style.space(160) : width

      HamsterRun {
        anchors.fill: parent
        cornerRadius: Style.space(12)
        frameColor: fanCard.color
        transitionDuration: Style.duration(1100)
        externalClock: true
        clock: fanCard.clock
        spinning: panelOpen && panelVisible
        rate: fanCard.pace
        second: modelData.index === 2
        windy: FanModel.isOverdrive(modelData.rpm)
      }

      Rectangle {
        anchors.fill: parent
        radius: Style.space(12)
        color: "transparent"
        border.width: 1
        border.color: overdrive
          ? Qt.rgba(165 / 255, 220 / 255, 255 / 255, 0.36)
          : (isLight ? Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.55) : Qt.rgba(255 / 255, 255 / 255, 255 / 255, 0.14))

        Behavior on border.color {
          enabled: panelOpen
          ColorAnimation {
            duration: Style.duration(900)
            easing.type: Easing.InOutCubic
          }
        }
      }
    }

    Column {
      width: parent.width
      spacing: Style.space(8)

      Column {
        width: parent.width
        spacing: Style.space(2)

        Item {
          width: parent.width
          height: fanNameText.implicitHeight

          Text {
            textFormat: Text.PlainText
            id: fanNameText
            anchors.left: parent.left
            anchors.right: fanPctText.left
            anchors.rightMargin: Style.space(4)
            elide: Text.ElideRight
            text: fanLabelFn(modelData)
            color: body.textSecondary
            font.family: body.uiFont
            font.pixelSize: Style.space(12)
            font.weight: Font.Normal

            Behavior on color {
              enabled: panelOpen
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }
          }

          Text {
            textFormat: Text.PlainText
            id: fanPctText
            anchors.right: parent.right
            anchors.baseline: fanNameText.baseline
            text: strings.t("fan.percent").arg(Commons.I18n.formatNumber(fanCard.pacePercent))
            color: body.textMuted
            font.family: body.monoFont
            font.pixelSize: Style.space(11)
            font.weight: Font.Normal

            Behavior on color {
              enabled: panelOpen
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }
          }
        }

        Row {
          width: parent.width
          spacing: Style.space(4)

          Text {
            textFormat: Text.PlainText
            id: fanRpmText
            text: Commons.I18n.formatNumber(modelData.rpm)
            color: body.textPrimary
            font.family: body.monoFont
            font.pixelSize: Style.space(20)
            font.weight: Font.Medium

            Behavior on color {
              enabled: panelOpen
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }
          }

          Text {
            textFormat: Text.PlainText
            anchors.baseline: fanRpmText.baseline
            text: strings.t("fan.unit")
            color: body.textMuted
            font.family: body.monoFont
            font.pixelSize: Style.space(11)
            font.weight: Font.Normal

            Behavior on color {
              enabled: panelOpen
              ColorAnimation {
                duration: Style.duration(900)
                easing.type: Easing.InOutCubic
              }
            }
          }
        }
      }

      Rectangle {
        width: parent.width
        height: Style.space(6)
        radius: height / 2
        color: body.surfaceTrack
        clip: true

        Behavior on color {
          enabled: panelOpen
          ColorAnimation {
            duration: Style.duration(900)
            easing.type: Easing.InOutCubic
          }
        }

        Rectangle {
          anchors.left: parent.left
          width: parent.width * Math.max(0, Math.min(1, fanCard.pace))
          height: parent.height
          radius: Math.min(parent.radius, width / 2)
          color: fanCard.meterColor

          Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: parent.height * 0.45
            radius: parent.radius
            color: "#55FFFFFF"
          }

          Behavior on width {
            enabled: panelOpen
            NumberAnimation {
              duration: Style.duration(220)
              easing.type: Easing.Bezier
              easing.bezierCurve: Style.easeOut
            }
          }
          Behavior on color {
            enabled: panelOpen
            ColorAnimation {
              duration: Style.duration(650)
              easing.type: Easing.InOutCubic
            }
          }
        }
      }
    }
  }
}