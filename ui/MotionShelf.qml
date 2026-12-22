import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Looks.js" as Looks
import "Motions.js" as Motions

// Motion by name, played on the drawn keyboard as you point at it; its colour by picture.
Column {
  id: root

  property var effects: []
  property string effect: "static"
  property int speed: 3
  property bool rainbow: false
  property string transition: "wave"
  property bool wired: true
  property string lookName: ""
  property var lookKeys: []
  property string mainColour: "#000000"
  property QtObject tone: null

  signal effectPicked(string name)
  signal speedPicked(int speed)
  signal rainbowPicked(bool on)
  signal transitionPicked(string style)
  signal looked(var what, bool on)      // {effect} | {rainbow} | {style}: the pointer came onto it, or left it

  readonly property bool still: effect === "static"
  readonly property bool many: Motions.MANY.indexOf(effect) >= 0
  spacing: Style.space(20)

  Column {
    width: parent.width
    spacing: Style.space(7)
    Label { text: "Point at one to see it above. Click it to put it on the keys."; quiet: true; font.pixelSize: Style.font.bodySmall }
    Grid {
      columns: 5
      width: parent.width
      columnSpacing: Style.space(6)
      rowSpacing: Style.space(4)
      Repeater {
        model: root.effects
        Button {
          required property var modelData
          width: (root.width - 4 * Style.space(6)) / 5
          text: Looks.label(modelData)
          selected: root.effect === modelData
          leftAlign: true
          foreground: Commons.Color.popups.text
          verticalPadding: Style.space(5)
          onClicked: root.effectPicked(modelData)
          onHovered: function(on) { root.looked({ effect: modelData }, on) }
        }
      }
    }
  }

  Row {
    width: parent.width
    Column {
      width: parent.width / 2
      spacing: Style.space(8)
      PanelSectionHeader { text: "Colour"; foreground: Commons.Color.popups.text; fontFamily: Style.font.family }
      Label { visible: root.many; quiet: true; text: "This one always runs through every colour." }
      Row {
        visible: !root.many
        spacing: Style.space(16)
        Tile {
          colors: root.still ? root.lookKeys : Looks.fill(root.mainColour)
          name: root.still ? root.lookName : "One colour"
          selected: !root.rainbow
          onClicked: root.rainbowPicked(false)
          onHoveredChanged: root.looked({ rainbow: false }, hovered)
        }
        Tile {
          colors: Looks.rainbow()
          name: "Rainbow"
          selected: root.rainbow
          onClicked: root.rainbowPicked(true)
          onHoveredChanged: root.looked({ rainbow: true }, hovered)
        }
      }
    }
    Column {
      width: parent.width / 2
      spacing: Style.space(8)
      PanelSectionHeader {
        text: root.still ? "Going from one look to the next" : "Speed"
        foreground: Commons.Color.popups.text; fontFamily: Style.font.family
      }
      PanelSlider {
        visible: !root.still
        width: parent.width
        bar: root.tone
        minimum: 0; maximum: 5; step: 1; integer: true; tickCount: 6
        value: root.speed
        onReleased: function(v) { root.speedPicked(Math.round(v)) }
      }
      ButtonGroup {
        visible: root.still && root.wired
        foreground: Commons.Color.popups.text
        readonly property var styles: ["wave", "fade", "explode", "none"]
        options: [{ value: "wave", label: "Sweep" }, { value: "fade", label: "Fade" },
                  { value: "explode", label: "Burst" }, { value: "none", label: "At once" }]
        value: root.transition
        onChanged: function(v) { root.transitionPicked(v) }
        onHovered: function(i, on) { root.looked({ style: styles[i] }, on) }
      }
      Label {
        visible: root.still
        quiet: true
        text: !root.wired ? "Animations need the cable."
          : ({ wave: "Follows the colours: Sunset runs down.", fade: "All keys blend at the same time.",
               explode: "Spreads out from the middle.", none: "No animation." })[root.transition] || ""
      }
    }
  }
}
