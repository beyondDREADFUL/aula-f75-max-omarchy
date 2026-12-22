import QtQuick
import QtQuick.Window
import qs.Commons
import qs.Commons as Commons
import "Keys.js" as Board

// The same keyboard at about 100 px: only light, on a pitch of whole pixels so every key and
// gap comes out equally wide.
Rectangle {
  id: root

  property var colors: []
  property real room: Style.space(100)          // the width to fit into

  readonly property real dpr: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
  readonly property real pad: Style.space(2)
  readonly property real pitch: Math.max(4, Math.floor((room - 2 * pad) / 16 * dpr) / dpr)
  function at(v) { return Math.round(v / 39.1 * pitch * dpr) / dpr }

  implicitWidth: at(Board.WIDTH + 3) + 2 * pad
  implicitHeight: at(20) + 6 * pitch - 1 + 2 * pad
  radius: Style.space(3)
  color: "#121316"
  border.width: 1
  border.color: Util.alpha(Commons.Color.popups.text, 0.22)

  // black keys stay visible as unlit caps
  function show(value) {
    var c = Qt.color(value ? "#" + String(value).replace("#", "") : "#000000")
    return Qt.rgba(1 - (1 - c.r) * 0.835, 1 - (1 - c.g) * 0.825, 1 - (1 - c.b) * 0.80, 1)
  }

  Repeater {
    model: Board.KEYS
    Rectangle {
      required property var modelData
      required property int index
      x: root.pad + root.at(modelData.x)
      y: root.pad + (modelData.row === 0 ? 0 : root.at(20) + modelData.row * root.pitch)
      width: root.at(modelData.end) - root.at(modelData.x) - 1
      height: root.pitch - 1
      radius: 1
      color: root.show(root.colors[index])
    }
  }
  Rectangle {
    x: root.pad + root.at(Board.SCREEN.x); y: root.pad
    width: root.at(37); height: width
    radius: 1
    color: "#3a3d43"
  }
  Rectangle {
    x: root.pad + root.at(Board.KNOB.x); y: root.pad
    width: root.at(38); height: width
    radius: width / 2
    color: "#6a6e76"
  }
}
