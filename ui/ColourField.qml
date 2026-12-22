import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Looks.js" as Looks

// Every hue across, full colour at the bottom to white at the top: all an LED can show at full
// light. Dimmer colours are typed as a hex.
Item {
  id: root
  property string value: "#FF0000"
  property color foreground: Commons.Color.popups.text
  readonly property var at: Looks.toHue(value)
  property bool marked: true
  signal moved(string colour)
  signal released(string colour)

  Rectangle {
    anchors.fill: parent
    gradient: Gradient {
      orientation: Gradient.Horizontal
      GradientStop { position: 0; color: "#FF0000" }
      GradientStop { position: 1 / 6; color: "#FFFF00" }
      GradientStop { position: 2 / 6; color: "#00FF00" }
      GradientStop { position: 3 / 6; color: "#00FFFF" }
      GradientStop { position: 4 / 6; color: "#0000FF" }
      GradientStop { position: 5 / 6; color: "#FF00FF" }
      GradientStop { position: 1; color: "#FF0000" }
    }
  }
  Rectangle {
    anchors.fill: parent
    gradient: Gradient {
      GradientStop { position: 0; color: "#FFFFFFFF" }
      GradientStop { position: 0.92; color: "#00FFFFFF" }
      GradientStop { position: 1; color: "#00FFFFFF" }
    }
  }
  Rectangle { anchors.fill: parent; color: "transparent"; border.width: 1; border.color: Util.alpha(root.foreground, 0.28) }
  Rectangle {
    visible: root.marked
    width: Style.space(13); height: width; radius: width / 2
    x: Math.round(root.at.h * (root.width - 1) - width / 2)
    y: Math.round(Math.max(0, Math.min(1, root.at.s)) * 0.92 * root.height - height / 2)
    color: root.value; border.width: 2; border.color: "#FFFFFF"
    Rectangle { anchors.fill: parent; anchors.margins: -1; radius: width / 2; color: "transparent"; border.width: 1; border.color: "#99000000" }
  }
  function colourAt(x, y) {
    return Looks.fromHue(Math.max(0, Math.min(0.9999, x / width)), Math.max(0, Math.min(1, y / height / 0.92)))
  }
  MouseArea {
    anchors.fill: parent
    preventStealing: true
    cursorShape: Qt.CrossCursor
    onPressed: function(m) { root.moved(root.colourAt(m.x, m.y)) }
    onPositionChanged: function(m) { root.moved(root.colourAt(m.x, m.y)) }
    onReleased: function(m) { root.released(root.colourAt(m.x, m.y)) }
    onCanceled: root.released(root.value)
  }
}
