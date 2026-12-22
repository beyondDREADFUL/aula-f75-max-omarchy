import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Looks.js" as Looks

// The bars, each drawn as the keys draw them.
Column {
  id: root

  property bool on: false
  property bool wired: true
  property string bars: "rainbow"
  property string background: "off"
  property var barChoices: []
  property var backgroundChoices: []
  property string mainColour: "#000000"

  signal toggled()
  signal picked(string bars, string background)
  signal looked(var what, bool on)      // {bars} | {background}: the pointer came onto it, or left it

  spacing: Style.space(11)

  // the switch: all of the row is one button
  BorderSurface {
    id: card
    readonly property bool hot: root.wired && flip.containsMouse
    width: parent.width
    height: Style.space(46)
    radius: Style.cornerRadius
    color: !root.wired ? "transparent" : flip.pressed ? Style.pressedFillFor(Commons.Color.popups.text, Commons.Color.accent)
      : hot ? Style.hoverFillFor(Commons.Color.popups.text, Commons.Color.accent)
      : root.on ? Style.selectedFillFor(Commons.Color.popups.text, Commons.Color.accent) : "transparent"
    borderSpec: Border.controlSpec(hot ? "hover-cursor" : "normal", Commons.Color.popups.text, Commons.Color.accent)

    Label {
      id: note
      anchors.left: parent.left
      anchors.leftMargin: Style.space(12)
      anchors.verticalCenter: parent.verticalCenter
      text: "󰝚"
      font.pixelSize: Style.font.icon
      quiet: !root.on
    }
    Column {
      anchors.left: note.right
      anchors.leftMargin: Style.space(12)
      anchors.right: knob.left
      anchors.verticalCenter: parent.verticalCenter
      Label { text: "Music on the keys"; font.bold: root.on }
      Label {
        width: parent.width
        quiet: true
        font.pixelSize: Style.font.bodySmall
        text: !root.wired ? "Plug in the USB cable to use it."
          : root.on ? "The bars follow what this computer plays. Click to stop."
          : "Click to let the keys follow what this computer plays."
      }
    }
    ToggleSwitch {
      id: knob
      visible: root.wired
      anchors.right: parent.right
      anchors.rightMargin: Style.space(12)
      anchors.verticalCenter: parent.verticalCenter
      interactive: false
      foreground: Commons.Color.popups.text
      checked: root.on
    }
    MouseArea {
      id: flip
      anchors.fill: parent
      enabled: root.wired
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: root.toggled()
      onContainsMouseChanged: root.looked({ bars: root.bars }, containsMouse)
    }
  }

  Column {
    width: parent.width
    spacing: Style.space(7)
    enabled: root.wired
    opacity: enabled ? 1 : 0.45
    PanelSectionHeader { text: "Bars"; foreground: Commons.Color.popups.text; fontFamily: Style.font.family }
    Grid {
      id: grid
      columns: 7
      width: parent.width
      rowSpacing: Style.space(9)
      columnSpacing: (width - columns * probe.implicitWidth) / (columns - 1)
      Repeater {
        model: root.barChoices
        Tile {
          required property var modelData
          room: probe.room
          colors: Looks.bars(modelData, root.background, root.mainColour)
          name: ({ "green-yellow-red": "Level", "reverse-rainbow": "Reversed", "spectrum-cycle": "Cycling" })[modelData] || Looks.label(modelData)
          selected: root.bars === modelData
          onClicked: root.picked(modelData, root.background)
          onHoveredChanged: root.looked({ bars: modelData }, hovered)
        }
      }
    }
  }

  Column {
    width: parent.width
    spacing: Style.space(9)
    enabled: root.wired
    opacity: enabled ? 1 : 0.45
    PanelSectionHeader { text: "Behind the bars"; foreground: Commons.Color.popups.text; fontFamily: Style.font.family }
    Row {
      id: backs
      property string hovered: ""
      spacing: Style.space(10)
      Repeater {
        model: root.backgroundChoices
        Swatch {
          required property var modelData
          value: modelData
          size: Style.space(24)
          shown: modelData === "off" ? "#000000" : modelData === "theme" ? root.mainColour : Looks.SOLID[modelData] || "#FF0000"
          selected: root.background === modelData
          onClicked: root.picked(root.bars, modelData)
          onHoveredChanged: {
            if (hovered) backs.hovered = modelData; else if (backs.hovered === modelData) backs.hovered = ""
            root.looked({ background: modelData }, hovered)
          }
          Label {
            visible: ["off", "theme", "spectrum-cycle"].indexOf(parent.modelData) >= 0
            anchors.centerIn: parent
            text: ({ off: "󰖔", theme: "󰏘", "spectrum-cycle": "󰑖" })[parent.modelData] || ""
            color: "#ffffff"
          }
        }
      }
      Label {
        readonly property string which: backs.hovered || root.background
        anchors.verticalCenter: parent.verticalCenter
        leftPadding: Style.space(6)
        quiet: true
        text: ({ off: "Dark", theme: "The look's main colour", "spectrum-cycle": "Cycling" })[which] || Looks.label(which)
      }
    }
  }

  Mini { id: probe; visible: false; room: Style.space(85) }
}
