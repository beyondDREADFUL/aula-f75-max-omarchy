import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Keys.js" as Board

// One look to click: the miniature with its name under it.
Item {
  id: root

  property var colors: []
  property string name: ""
  property string note: ""              // a sign: this saved look brings a motion
  property var marks: []                // theme colours, on a saved look that follows the theme
  property bool selected: false         // on the keys now
  property bool kept: false             // chosen, but a motion or the rainbow hides it
  property bool hasCursor: false
  property real room: Style.space(100)

  signal clicked()
  readonly property alias hovered: mouse.containsMouse

  implicitWidth: mini.implicitWidth
  implicitHeight: mini.implicitHeight + Style.space(5) + label.implicitHeight

  Rectangle {
    anchors.fill: mini
    anchors.margins: -Style.space(3)
    radius: mini.radius + Style.space(2)
    visible: root.selected || root.kept || mouse.containsMouse || root.hasCursor
    color: "transparent"
    border.width: root.selected ? Style.space(2) : 1
    border.color: root.selected ? Commons.Color.popups.text : Util.alpha(Commons.Color.popups.text, 0.55)
  }
  Mini { id: mini; colors: root.colors; room: root.room }

  Row {
    id: label
    y: mini.height + Style.space(5)
    spacing: Style.space(4)
    Label {
      id: title
      text: root.name
      quiet: !root.selected && !mouse.containsMouse
      font.pixelSize: Style.font.bodySmall
      font.bold: root.selected
      width: Math.min(implicitWidth, mini.width - (marks.visible ? marks.width + label.spacing : 0)
                                     - (extra.visible ? extra.implicitWidth + label.spacing : 0))
    }
    ThemeMarks { id: marks; visible: root.marks.length > 0; colors: root.marks; anchors.verticalCenter: title.verticalCenter }
    Label {
      id: extra
      visible: root.note !== ""
      text: root.note
      quiet: true
      font.pixelSize: Style.font.body
      anchors.baseline: title.baseline
    }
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
