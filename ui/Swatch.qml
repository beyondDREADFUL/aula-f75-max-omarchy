import QtQuick
import qs.Commons
import qs.Commons as Commons

// A colour to pick, as the keys show it.
Item {
  id: root
  property string value: ""             // "#RRGGBB" or a theme role
  property color shown: "#000000"
  property bool selected: false
  property real size: Style.space(28)
  readonly property alias hovered: mouse.containsMouse
  signal clicked()

  implicitWidth: size
  implicitHeight: size

  Rectangle {
    anchors.fill: parent
    anchors.margins: -Style.space(3)
    visible: root.selected || mouse.containsMouse
    color: "transparent"
    radius: Style.cornerRadius > 0 ? Style.cornerRadius + Style.space(3) : 0
    border.width: root.selected ? Style.space(2) : 1
    border.color: root.selected ? Commons.Color.popups.text : Util.alpha(Commons.Color.popups.text, 0.55)
  }
  Rectangle {
    anchors.fill: parent
    radius: Style.cornerRadius
    color: root.shown
    border.width: 1
    border.color: Util.alpha(Commons.Color.popups.text, 0.3)
  }
  MouseArea {
    id: mouse
    anchors.fill: parent
    anchors.margins: -Style.space(3)
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    onClicked: root.clicked()
  }
}
