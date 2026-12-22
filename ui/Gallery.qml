import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Looks.js" as Looks

// Every look there is, in three groups: the theme's, the fixed ones, and yours.
Flickable {
  id: root

  property var looks: []
  property var roles: ({})
  property string themeName: ""
  property string currentId: ""         // "" with unsaved below: the keys show the unsaved look
  property bool hidden: false           // a motion or the rainbow covers the look
  property var unsaved: null            // {look, keys}
  property int cursorSection: -1
  property int cursorIndex: 0

  signal picked(var entry)
  signal looked(var entry, bool on)     // the pointer or the cursor came onto it, or left it
  signal makeOwn()

  readonly property int columns: 6
  readonly property real room: (inner - (columns - 1) * Style.space(8)) / columns
  readonly property var themeMarks: ["accent", "second", "third"].map(function(r) { return root.roles[r] || "#000000" })
  readonly property var sections: {
    var yours = looks.filter(function(l) { return !l.builtin })
    if (unsaved) yours = [{ id: "", name: "Not saved", builtin: false, look: unsaved.look, keys: unsaved.keys,
                            followsTheme: Looks.followsTheme(unsaved.look), effect: "", speed: -1, rainbow: false }].concat(yours)
    return [
      { title: "Changes with the theme", entries: looks.filter(function(l) { return l.builtin && l.followsTheme }) },
      { title: "Same on every theme", entries: looks.filter(function(l) { return l.builtin && !l.followsTheme }) },
      { title: "Yours", entries: yours }]
  }

  // what the keys will show, which for a saved look with a motion is one colour
  function face(entry) {
    if (entry.rainbow) return Looks.rainbow()
    if (entry.effect && entry.effect !== "static") return Looks.fill(Looks.mainColour(entry.look, roles))
    return entry.keys
  }

  function moveCursor(dx, dy) {
    if (cursorSection < 0) { cursorSection = 0; cursorIndex = 0; looked(sections[0].entries[0], true); return }
    var list = sections[cursorSection].entries
    if (dx !== 0) cursorIndex = Math.max(0, Math.min(list.length - 1, cursorIndex + dx))
    if (dy !== 0) {
      var next = cursorIndex + dy * columns
      if (next >= 0 && next < list.length) cursorIndex = next
      else for (var s = cursorSection + dy; s >= 0 && s < sections.length; s += dy)
        if (sections[s].entries.length > 0) {
          cursorSection = s
          cursorIndex = Math.min(sections[s].entries.length - 1, cursorIndex % columns)
          break
        }
    }
    looked(sections[cursorSection].entries[cursorIndex], true)
    contentY = Math.max(0, Math.min(contentHeight - height, cursorSection * (contentHeight / 3) - Style.space(20)))
  }
  function activateCursor() {
    if (cursorSection >= 0) picked(sections[cursorSection].entries[cursorIndex])
  }

  contentHeight: content.implicitHeight + 2 * edge
  boundsBehavior: Flickable.StopAtBounds
  interactive: contentHeight > height
  clip: interactive

  // room for the ring around a tile at the edge
  readonly property real edge: Style.space(4)
  readonly property real inner: width - 2 * edge

  Column {
    id: content
    x: root.edge
    y: root.edge
    width: root.inner
    spacing: Style.space(9)

    Repeater {
      model: root.sections
      Column {
        id: section
        required property var modelData
        required property int index
        width: parent.width
        spacing: Style.space(7)

        Item {
          width: parent.width
          height: head.implicitHeight
          PanelSectionHeader { id: head; text: section.modelData.title; foreground: Commons.Color.popups.text; fontFamily: Style.font.family }
          Row {
            visible: section.index === 0
            anchors.right: parent.right
            anchors.verticalCenter: head.verticalCenter
            spacing: Style.space(6)
            Label { text: root.themeName; quiet: true; font.pixelSize: Style.font.caption }
            ThemeMarks { colors: root.themeMarks; size: Style.space(8); anchors.verticalCenter: parent.verticalCenter }
          }
        }

        Grid {
          columns: root.columns
          width: parent.width
          rowSpacing: Style.space(10)
          columnSpacing: (root.inner - root.columns * probe.implicitWidth) / (root.columns - 1)

          Repeater {
            model: section.modelData.entries
            Tile {
              required property var modelData
              required property int index
              readonly property bool current: modelData.id === root.currentId && (modelData.id !== "" || root.unsaved !== null)
              room: root.room
              colors: root.face(modelData)
              name: modelData.name
              note: modelData.rainbow || modelData.effect && modelData.effect !== "static" ? "󰥛" : ""
              marks: !modelData.builtin && modelData.followsTheme ? root.themeMarks : []
              selected: current && !root.hidden
              kept: current && root.hidden
              hasCursor: root.cursorSection === section.index && root.cursorIndex === index
              onClicked: root.picked(modelData)
              onHoveredChanged: root.looked(modelData, hovered)
            }
          }

          // the empty place your first look goes
          Item {
            visible: section.index === 2 && section.modelData.entries.length === 0
            width: probe.implicitWidth
            height: visible ? probe.implicitHeight + Style.space(18) : 0
            Rectangle {
              width: parent.width; height: probe.implicitHeight
              radius: Style.space(3)
              color: ghost.containsMouse ? Style.hoverFillFor(Commons.Color.popups.text, Commons.Color.accent) : "transparent"
              border.width: 1
              border.color: Util.alpha(Commons.Color.popups.text, 0.3)
              Label { anchors.centerIn: parent; text: "󰐕"; quiet: true; font.pixelSize: Style.font.icon }
            }
            Label { y: probe.implicitHeight + Style.space(5); text: "Make your own"; quiet: true; font.pixelSize: Style.font.bodySmall }
            MouseArea { id: ghost; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.makeOwn() }
          }
        }
      }
    }
  }

  Mini { id: probe; visible: false; room: root.room }

  Rectangle {
    visible: root.interactive
    parent: root
    anchors.right: parent.right
    anchors.rightMargin: -Style.space(5)
    y: root.contentY / root.contentHeight * root.height
    width: Style.space(3)
    height: root.height * root.height / Math.max(1, root.contentHeight)
    color: Util.alpha(Commons.Color.popups.text, 0.35)
  }
}
