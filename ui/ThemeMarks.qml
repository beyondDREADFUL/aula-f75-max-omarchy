import QtQuick
import qs.Commons
import qs.Commons as Commons

// The theme's own colours, small: the sign for "changes with the theme".
Row {
  id: root
  property var colors: []
  property real size: Style.space(6)
  spacing: 1
  Repeater {
    model: root.colors
    Rectangle {
      required property var modelData
      width: root.size; height: root.size
      color: modelData
      border.width: 1
      border.color: Util.alpha(Commons.Color.popups.text, 0.25)
    }
  }
}
