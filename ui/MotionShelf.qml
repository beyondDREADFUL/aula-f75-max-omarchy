import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Looks.js" as Looks

// Motion by name, since the real keys show it as you click; its colour by picture.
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

  readonly property bool still: effect === "static"
  spacing: Style.space(20)

  Column {
    width: parent.width
    spacing: Style.space(7)
    Label { text: "Click one and the keys show it."; quiet: true; font.pixelSize: Style.font.bodySmall }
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
      Row {
        spacing: Style.space(16)
        Tile {
          colors: root.still ? root.lookKeys : Looks.fill(root.mainColour)
          name: root.still ? root.lookName : "One colour"
          selected: !root.rainbow
          onClicked: root.rainbowPicked(false)
        }
        Tile {
          colors: Looks.rainbow()
          name: "Rainbow"
          selected: root.rainbow
          onClicked: root.rainbowPicked(true)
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
        options: [{ value: "none", label: "At once" }, { value: "fade", label: "Fade" },
                  { value: "wave", label: "Wave" }, { value: "explode", label: "Burst" }]
        value: root.transition
        onChanged: function(v) { root.transitionPicked(v) }
      }
      Label { visible: root.still && !root.wired; quiet: true; text: "At once. Sweeps need the cable." }
    }
  }
}
