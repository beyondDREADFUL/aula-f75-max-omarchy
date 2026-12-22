import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Looks.js" as Looks

// The paint box under the keyboard: a colour, what one press covers, and saving.
Column {
  id: root

  property var look: null
  property var roles: ({})
  property string themeName: ""
  property string tool: "key"           // key | group | all | fade
  property string brush: "accent"       // a colour, a theme role, or "" for the eraser
  property int stop: 0
  property string suggestedName: ""
  property var savedNames: []

  signal brushPicked(string value)
  signal brushPreviewed(string value)   // while the pointer is still down in the colour field
  signal groupPicked(string group)
  signal stopPicked(int index)
  signal fadePicked(var stops, string direction)
  signal cleared()
  signal saved(string name)
  signal cancelled()

  readonly property var stops: look ? Looks.fadeStops(look) : []
  readonly property string direction: look && look.kind === "gradient" ? look.direction : ""
  readonly property real labelWidth: Style.space(116)
  readonly property var themeColours: ["accent", "second", "third", "soft", "dim"]
  readonly property var ownColours: ["#FFFFFF", "#FF2020", "#FF7A00", "#FFC800", "#20E060", "#00D8FF", "#2050FF", "#9030FF", "#FF2D95", "off"]
  readonly property string chosen: tool === "fade" ? (stops[stop] || "") : brush
  readonly property bool typing: nameField.activeFocus || hexField.activeFocus
  function focusName() { nameField.forceActiveFocus(); nameField.selectAll() }

  spacing: Style.space(12)

  component Line: Item {
    property alias title: lineTitle.text
    property string hint: ""
    default property alias content: slot.data
    width: root.width
    height: Style.space(28)
    Label { id: lineTitle; width: root.labelWidth; anchors.verticalCenter: parent.verticalCenter; quiet: true }
    Row { id: slot; x: root.labelWidth; height: parent.height; spacing: Style.space(10) }
    Label {
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      text: parent.hint; quiet: true; font.pixelSize: Style.font.bodySmall
    }
  }

  topPadding: Style.space(6)

  Column {
    width: parent.width
    spacing: Style.space(11)
    Item {
      width: root.width
      height: Style.space(44)
      Label { width: root.labelWidth; height: Style.space(28); verticalAlignment: Text.AlignVCenter; quiet: true; text: "Theme colours" }
      Row {
        x: root.labelWidth
        spacing: Style.space(10)
        Repeater {
          model: root.themeColours
          Column {
            id: roleColumn
            required property var modelData
            spacing: Style.space(5)
            Swatch {
              value: roleColumn.modelData
              width: Style.space(48)
              height: Style.space(28)
              shown: Looks.resolve(roleColumn.modelData, root.roles)
              selected: root.chosen === roleColumn.modelData
              onClicked: root.brushPicked(roleColumn.modelData)
            }
            Label {
              text: ({ accent: "Main", second: "Second", third: "Third", soft: "Soft", dim: "Dim" })[roleColumn.modelData]
              quiet: root.chosen !== roleColumn.modelData
              font.pixelSize: Style.font.caption
            }
          }
        }
      }
      Label {
        anchors.right: parent.right
        height: Style.space(28); verticalAlignment: Text.AlignVCenter
        text: "change with the theme"; quiet: true; font.pixelSize: Style.font.bodySmall
      }
    }
    Line {
      title: "Fixed colours"
      Repeater {
        model: root.ownColours
        Swatch {
          required property var modelData
          anchors.verticalCenter: parent.verticalCenter
          value: modelData
          shown: Looks.resolve(modelData, root.roles)
          selected: root.chosen === modelData
          onClicked: root.brushPicked(modelData)
        }
      }
    }
    Line {
      title: "Any colour"
      ColourField {
        id: field
        width: root.width - root.labelWidth - hexField.width - Style.space(10)
        height: parent.height
        value: Looks.resolve(root.chosen, root.roles)
        marked: root.chosen !== "" && root.chosen !== "off"
        onMoved: function(colour) { root.brushPreviewed(colour) }
        onReleased: function(colour) { root.brushPicked(colour) }
      }
      TextField {
        id: hexField
        readonly property bool good: /^#?[0-9a-fA-F]{6}$/.test(text.trim())
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(92)
        verticalPadding: Style.space(5)
        foreground: Commons.Color.popups.text
        placeholderText: "#RRGGBB"
        maximumLength: 7
        text: root.chosen.charAt(0) === "#" ? root.chosen : ""
        onTextEdited: if (good) root.brushPicked("#" + text.trim().replace("#", "").toUpperCase())
        Keys.onEscapePressed: focus = false
      }
    }
  }

  // What belongs to the tool in hand. One height for all, so nothing below it moves.
  Item {
    width: parent.width
    height: Style.space(66)

    Line {
      readonly property int count: root.look ? Object.keys(Looks.painted(root.look)).length : 0
      visible: root.tool === "key" || root.tool === "group" && !!root.look && root.look.kind === "gradient"
      title: "Painted keys"
      hint: count === 0 ? "none yet" : count === 1 ? "1 key" : count + " keys"
      Button {
        text: "Eraser"
        iconText: "󰇾"
        bordered: true
        selected: root.brush === ""
        foreground: Commons.Color.popups.text
        anchors.verticalCenter: parent.verticalCenter
        iconSize: Style.font.body
        onClicked: root.brushPicked("")
      }
      Button {
        visible: parent.parent.count > 0
        text: "Clear all"
        bordered: true
        foreground: Commons.Color.popups.text
        anchors.verticalCenter: parent.verticalCenter
        onClicked: root.cleared()
      }
    }

    Grid {
      visible: root.tool === "group" && !!root.look && root.look.kind !== "gradient"
      columns: 3
      width: parent.width
      columnSpacing: Style.space(8)
      rowSpacing: Style.space(8)
      Repeater {
        model: Looks.GROUPS
        Button {
          id: groupButton
          required property var modelData
          width: (root.width - 2 * Style.space(8)) / 3
          text: Looks.GROUP_NAMES[modelData]
          leftAlign: true
          bordered: true
          foreground: Commons.Color.popups.text
          leftPadding: Style.space(30)
          onClicked: root.groupPicked(modelData)
          Rectangle {
            x: Style.space(9)
            anchors.verticalCenter: parent.verticalCenter
            width: Style.space(13); height: width
            color: root.look ? Looks.resolve(Looks.groupColour(root.look, groupButton.modelData), root.roles) : "#000000"
            border.width: 1
            border.color: Util.alpha(Commons.Color.popups.text, 0.3)
          }
        }
      }
    }

    Line {
      visible: root.tool === "all"
      title: "Every key"
      Label { anchors.verticalCenter: parent.verticalCenter; text: "A colour covers everything, painted keys too." }
    }

    Item {
      visible: root.tool === "fade"
      anchors.fill: parent
      Label { width: root.labelWidth; height: Style.space(28); verticalAlignment: Text.AlignVCenter; quiet: true; text: "Fade between" }
      Row {
        id: stopRow
        x: root.labelWidth
        height: Style.space(28)
        spacing: Style.space(10)
        Repeater {
          model: root.stops
          Swatch {
            required property var modelData
            required property int index
            anchors.verticalCenter: parent.verticalCenter
            shown: Looks.resolve(modelData, root.roles)
            selected: root.stop === index
            onClicked: root.stopPicked(index)
          }
        }
      }
      Row {
        x: root.labelWidth
        y: Style.space(38)
        spacing: Style.space(6)
        Button {
          text: "Add"; iconText: "󰐕"; fontSize: Style.font.bodySmall; iconSize: Style.font.bodySmall; bordered: true
          visible: root.stops.length < Looks.MAX_STOPS
          foreground: Commons.Color.popups.text
          onClicked: {
            root.fadePicked(root.stops.concat(["#FF2D95"]), root.direction || "right")
            root.stopPicked(root.stops.length - 1)
          }
        }
        Button {
          text: "Remove"; fontSize: Style.font.bodySmall; bordered: true
          visible: root.stops.length > 2
          foreground: Commons.Color.popups.text
          onClicked: {
            root.fadePicked(root.stops.filter(function(c, i) { return i !== root.stop }), root.direction || "right")
            root.stopPicked(Math.max(0, root.stop - 1))
          }
        }
      }
      Row {
        anchors.right: parent.right
        spacing: Style.space(10)
        Repeater {
          model: Looks.DIRECTIONS
          Tile {
            required property var modelData
            room: Style.space(69)
            colors: root.look ? Looks.render(Looks.withFade({ kind: "solid", color: "accent" }, root.stops, modelData), root.roles) : []
            name: ({ right: "Across", down: "Down", diagonal: "Slanted", out: "Outwards" })[modelData]
            selected: root.direction === modelData
            onClicked: root.fadePicked(root.stops, modelData)
          }
        }
      }
    }
  }

  Item { width: 1; height: Math.max(0, root.height - Style.space(44 + 11 + 28 + 11 + 28 + 66 + 30 + 4 * 12 + 6) - 1) }

  PanelSeparator { foreground: Commons.Color.popups.text }

  Item {
    width: parent.width
    height: Style.space(30)
    readonly property bool replaces: root.savedNames.some(function(n) { return Looks.nameKey(n) === Looks.nameKey(nameField.text) })
    Label { width: root.labelWidth; anchors.verticalCenter: parent.verticalCenter; quiet: true; text: "Name" }
    TextField {
      id: nameField
      x: root.labelWidth
      width: Style.space(200)
      anchors.verticalCenter: parent.verticalCenter
      foreground: Commons.Color.popups.text
      maximumLength: 40
      text: root.suggestedName
      onAccepted: if (text.trim() !== "") root.saved(text.trim())
      Keys.onEscapePressed: focus = false
    }
    Button {
      x: root.labelWidth + nameField.width + Style.space(8)
      anchors.verticalCenter: parent.verticalCenter
      text: !parent.replaces ? "Save to yours"
        : Looks.nameKey(nameField.text) === Looks.nameKey(root.suggestedName) ? "Save changes" : "Replace that look"
      active: true
      bordered: true
      foreground: Commons.Color.popups.text
      onClicked: if (nameField.text.trim() !== "") root.saved(nameField.text.trim())
    }
    Button {
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      text: "Cancel"
      width: Math.round(implicitWidth)
      bordered: true
      foreground: Commons.Color.popups.text
      onClicked: root.cancelled()
    }
  }
}
