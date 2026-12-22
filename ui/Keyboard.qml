import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Keys.js" as Board
import "Looks.js" as Looks

// The keyboard, large: caps on a dark plate with the light coming out around them.
Rectangle {
  id: root

  property var colors: []                // 80 colours in Board.KEYS order
  property bool lit: true                // false: not connected
  property int level: 5                  // brightness 1-5, seen as how far the light spills

  // Painting. scope: what one press covers: "key", "group" or "all".
  property bool paintable: false
  property string scope: "key"
  property var marked: ({})              // key names that a press would cover

  // Not painting: a click asks for it.
  property bool clickable: false
  property string screenIcon: ""         // what the drawn LCD says
  property string screenText: ""

  signal clicked()
  signal strokeStarted()
  signal stroked(var names)
  signal strokeEnded()

  readonly property real pad: Style.space(14)
  readonly property real unit: (width - 2 * pad) / Board.WIDTH
  readonly property color plate: "#121316"

  function at(v) { return Math.round(v * unit) }

  implicitHeight: Math.round(243 * unit + 2 * pad)
  color: plate
  radius: Style.space(9)
  border.width: 1
  border.color: Util.alpha(Commons.Color.popups.text, 0.22)

  // The four colours of every key, worked out once per frame and in plain numbers: a motion
  // changes them 20 times a second.
  readonly property var faces: {
    var out = [], haze = 0.02 + 0.022 * level
    for (var i = 0; i < Board.KEYS.length; i++) {
      var c = lit && colors[i] ? Looks.rgb(colors[i]) : [0, 0, 0]
      var r = c[0] / 255, g = c[1] / 255, b = c[2] / 255
      var strong = Math.max(r, g, b), pale = Math.min(r, g, b) * strong
      // white light turns the whole cap pale, a colour only tints it
      var tint = (0.5 + 0.3 * pale) * Math.sqrt(strong)
      out.push({
        glow: Qt.rgba(r, g, b, haze),
        skirt: Qt.rgba(1 - 0.894 * (1 - r), 1 - 0.886 * (1 - g), 1 - 0.871 * (1 - b), 1),      // light added to #1b1d21
        cap: Qt.rgba(0.149 + (r - 0.149) * tint, 0.157 + (g - 0.157) * tint, 0.176 + (b - 0.176) * tint, 1),  // #26282d
        label: pale > 0.6 ? "#14161a"      // from #7d828a to the light, nearly white
          : Qt.rgba(0.49 + (0.2 * r + 0.8 - 0.49) * strong, 0.51 + (0.2 * g + 0.8 - 0.51) * strong, 0.541 + (0.2 * b + 0.8 - 0.541) * strong, 1)
      })
    }
    return out
  }

  Item {
    id: field
    x: root.pad
    y: root.pad + root.at(4)
    width: root.at(Board.WIDTH)
    height: root.at(239)

    // The light on the plate: three soft steps under every cap, so neighbours run together.
    Repeater {
      model: root.lit ? 3 * Board.KEYS.length : 0
      Rectangle {
        required property int index
        readonly property var key: Board.KEYS[index % Board.KEYS.length]
        readonly property int spread: Style.space([9, 6, 3][Math.floor(index / Board.KEYS.length)])
        x: root.at(key.x) - spread
        y: root.at(key.y) - spread
        width: root.at(key.x + key.w) - root.at(key.x) + 2 * spread
        height: root.at(key.y + key.h) - root.at(key.y) + 2 * spread
        radius: Style.space(4) + spread
        color: root.faces[index % Board.KEYS.length].glow
      }
    }

    Repeater {
      model: Board.KEYS
      Item {
        id: key
        required property var modelData
        required property int index
        readonly property var face: root.faces[index]

        x: root.at(modelData.x)
        y: root.at(modelData.y)
        width: root.at(modelData.x + modelData.w) - x
        height: root.at(modelData.y + modelData.h) - y

        // the lit skirt
        Rectangle {
          anchors.fill: parent
          radius: Style.space(4)
          color: key.face.skirt
        }
        // the cap, tinted by the light under it
        Rectangle {
          anchors.fill: parent
          anchors.leftMargin: Style.space(2)
          anchors.rightMargin: Style.space(2)
          anchors.topMargin: Style.space(1)
          anchors.bottomMargin: Style.space(4)
          radius: Style.space(3)
          color: key.face.cap
          Text {
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: key.modelData.label
            color: key.face.label
            font.family: Style.font.family
            font.pixelSize: Math.round(Style.font.caption * (key.modelData.label.length > 1 ? 0.9 : 1.1))
          }
        }
        Rectangle {
          visible: root.marked[key.modelData.name] === true
          anchors.fill: parent
          anchors.margins: -Style.space(2)
          radius: Style.space(5)
          color: "transparent"
          border.width: Style.space(2)
          border.color: "#ffffff"
        }
      }
    }

    // The LCD and the knob: dark glass and a cap without a light.
    Rectangle {
      x: root.at(Board.SCREEN.x); y: root.at(Board.SCREEN.y)
      width: root.at(Board.SCREEN.w); height: root.at(Board.SCREEN.h)
      radius: Style.space(4)
      color: "#050607"
      border.width: 1
      border.color: "#3a3d43"
      Column {
        anchors.centerIn: parent
        Text {
          anchors.horizontalCenter: parent.horizontalCenter
          textFormat: Text.PlainText
          text: root.screenIcon
          color: "#e6e6e6"
          font.family: Style.font.family
          font.pixelSize: Style.font.title
        }
        Text {
          anchors.horizontalCenter: parent.horizontalCenter
          visible: text !== ""
          textFormat: Text.PlainText
          text: root.screenText
          color: "#b8bcc4"
          font.family: Style.font.family
          font.pixelSize: Math.round(Style.font.caption * 0.8)
        }
      }
    }
    Rectangle {
      x: root.at(Board.KNOB.x); y: root.at(Board.KNOB.y)
      width: root.at(Board.KNOB.w); height: width
      radius: width / 2
      color: "#1d1f23"
      border.width: 1
      border.color: "#3a3d43"
      Rectangle {
        anchors.centerIn: parent
        width: Math.round(parent.width * 0.68); height: width
        radius: width / 2
        color: "#2b2e33"
        Rectangle {
          anchors.horizontalCenter: parent.horizontalCenter
          y: Style.space(3)
          width: Style.space(2); height: Style.space(6)
          radius: 1
          color: "#7d828a"
        }
      }
    }
  }

  // The keys within reach of a point: the gaps belong to the nearest key.
  function nameAt(px, py) {
    var x = (px - field.x) / unit, y = (py - field.y) / unit, best = "", near = 7
    for (var i = 0; i < Board.KEYS.length; i++) {
      var k = Board.KEYS[i]
      var dx = Math.max(k.x - x, 0, x - k.x - k.w), dy = Math.max(k.y - y, 0, y - k.y - k.h)
      var d = Math.max(dx, dy)
      if (d < near) { near = d; best = k.name }
    }
    return best
  }

  function covered(name) {
    if (name === "") return []
    if (scope === "all") return Board.KEYS.map(function(k) { return k.name })
    if (scope === "key") return [name]
    var key = Board.KEYS.find(function(k) { return k.name === name })
    return Looks.namesIn(key.group)
  }

  function mark(names) {
    var next = {}
    names.forEach(function(n) { next[n] = true })
    marked = next
  }

  onPaintableChanged: if (!paintable) marked = ({})

  MouseArea {
    anchors.fill: parent
    enabled: root.clickable && !root.paintable
    cursorShape: Qt.PointingHandCursor
    onClicked: root.clicked()
  }

  MouseArea {
    anchors.fill: parent
    enabled: root.paintable
    hoverEnabled: true
    preventStealing: true
    cursorShape: Qt.PointingHandCursor
    property real lastX: 0
    property real lastY: 0

    function stroke(x, y) {
      // every key on the way, so a fast drag leaves no holes
      var steps = Math.max(1, Math.ceil(Math.hypot(x - lastX, y - lastY) / (12 * root.unit))), names = []
      for (var i = 0; i <= steps; i++)
        root.covered(root.nameAt(lastX + (x - lastX) * i / steps, lastY + (y - lastY) * i / steps))
          .forEach(function(n) { if (names.indexOf(n) < 0) names.push(n) })
      lastX = x; lastY = y
      if (names.length > 0) root.stroked(names)
    }

    onPressed: function(mouse) {
      lastX = mouse.x; lastY = mouse.y
      root.strokeStarted()
      stroke(mouse.x, mouse.y)
    }
    onPositionChanged: function(mouse) {
      root.mark(root.covered(root.nameAt(mouse.x, mouse.y)))
      if (pressed) stroke(mouse.x, mouse.y)
    }
    onReleased: root.strokeEnded()
    onCanceled: root.strokeEnded()
    onExited: root.marked = ({})
  }
}
