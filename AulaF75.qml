import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Bar widget for the AULA F75 Max: the keyboard's colour, brightness, effect and music.
// The bar shows a fixed keyboard icon in the bar's colour; left-click opens the panel, right-click
// returns the keyboard to the theme colour.
//
// Every choice applies at once, except the hex field, which waits for Apply. All
// keyboard access goes through bin/aula-f75, which prints one line of JSON per
// command; commands run one at a time from a queue.
Panel {
  id: root

  moduleName: "beyond.aula-f75"
  ipcTarget: moduleName
  manageIpc: false

  // From the helper's status command.
  property string themeHex: ""
  property string keyboardHex: ""
  property bool matches: false
  property bool pinned: false
  property int brightness: 5
  property string effect: "static"
  property bool rainbow: false        // the firmware's rainbow flag on the current effect
  property int speed: 3
  property string transition: "wave"  // how the keys change colour over the cable
  property var devices: []
  property bool musicOn: false
  property int battery: -1           // percent over 2.4 GHz, -1 when unknown

  // Panel state.
  property var palette: []           // [{source, target}] from the theme
  property string previewHex: ""      // what the keys would show for the hex field
  property string musicBackground: "off"
  property string musicBars: "rainbow"
  // Option lists: these defaults hold until the helper's `choices` reply replaces them.
  property var musicBarOptions: root.barOptionsFrom(["green-yellow-red", "rainbow", "reverse-rainbow",
    "gradient", "spectrum-cycle", "white", "red", "orange", "yellow", "green", "cyan", "blue", "purple"])
  property var musicBackgroundOptions: root.backgroundOptionsFrom(["off", "theme", "spectrum-cycle",
    "white", "red", "orange", "yellow", "green", "cyan", "blue", "purple"])

  function barOptionsFrom(names) {
    return names.map(function(n) { return { value: n, label: root.displayName(n) } })
  }

  function backgroundOptionsFrom(names) {
    return names.map(function(n) { return { value: n, label: root.displayName(n) } })
  }

  // The readable label for an option value: "single-on" -> "Single on". A colour sequence
  // keeps its hyphens, and the dark background is stored as "off".
  function displayName(value) {
    var text = String(value)
    if (text === "off") return "Dark"
    if (text !== "green-yellow-red") text = text.replace(/-/g, " ")
    return text.charAt(0).toUpperCase() + text.slice(1)
  }

  function optionLabel(options, value) {
    for (let i = 0; i < options.length; i++)
      if (options[i].value === value) return options[i].label
    return value
  }
  property bool batteryWanted: false  // read the battery once the next status is in
  property string message: ""
  property bool failed: false
  property bool devicesFileSeen: false  // the first read of the devices file is startup, not a change
  property real wheelPending: 0       // wheel delta not yet turned into a brightness step

  readonly property string helperPath: String(Qt.resolvedUrl("bin/aula-f75")).replace(/^file:\/\//, "")
  readonly property var brights: ["#FF0000", "#FF8000", "#FFD000", "#00C853", "#00A0FF", "#8839EF", "#FF2D95"]
  property var effects: ["static", "breath", "pulsating", "glittering", "falling",
    "single-on", "single-off", "ripples", "outward", "explode", "launch", "scrolling", "rolling",
    "rotating", "flowing", "tilt", "shuttle", "colourful", "spectrum"]
  readonly property int dropdownWidth: Style.space(170)   // one width for every dropdown
  // The keys show the theme colour: one strip instead of the two boxes.
  readonly property bool sameColour: matches && !rainbow
  readonly property bool wired: devices.indexOf("wired") >= 0
  readonly property bool wireless: devices.indexOf("wireless") >= 0
  readonly property color fg: bar ? bar.foreground : "#cacccc"
  readonly property color bg: bar ? bar.background : "#101315"
  readonly property color dim: Qt.darker(fg, 1.4)
  readonly property string family: bar ? bar.fontFamily : "monospace"
  readonly property bool connected: devices.length > 0
  // Setting from the widget's shell.json entry, injected by the bar into `settings`.
  readonly property bool hideWhenDisconnected: root.setting("hideWhenDisconnected", false) === true
  readonly property bool shown: connected || !hideWhenDisconnected
  // Written by every `f75ctl theme apply`, which udev runs on each plug and unplug.
  readonly property string devicesPath: Quickshell.env("HOME") + "/.local/state/omarchy/aula-f75/devices"
  readonly property string tooltipText: devices.length === 0
    ? "Keyboard not connected"
    : "Keyboard " + (rainbow ? "rainbow" : keyboardHex || "—") + " · " + displayName(effect) + " · " + brightness + "/5 · "
      + (wired ? "cable" : "2.4G") + (musicOn ? " · music on" : "") + (pinned ? " · pinned" : "")

  // Hidden, the bar slot takes no space: it sizes itself from a visible item only.
  visible: shown
  implicitWidth: shown ? button.implicitWidth : 0
  implicitHeight: shown ? button.implicitHeight : 0
  onShownChanged: if (!shown) root.close()

  // The status line keeps a fixed height so the panel never resizes while it changes.
  FontMetrics {
    id: lineMetrics
    font.family: root.family
    font.pixelSize: Style.font.caption
  }

  // ---- helpers ------------------------------------------------------------

  function normalize(text) {
    var value = String(text || "").trim().replace(/^#/, "")
    return /^[0-9a-fA-F]{6}$/.test(value) ? "#" + value.toUpperCase() : ""
  }

  // ---- command queue ------------------------------------------------------
  // One helper process at a time. A queued entry with the same key as a new one is
  // replaced, so rapid clicks (brightness, speed, typing) only send the latest value.

  property var queue: []

  function enqueue(args, key, handler) {
    var pending = root.queue.filter(function(item) { return key === "" || item.key !== key })
    pending.push({ args: args, key: key, handler: handler })
    root.queue = pending
    root.pump()
  }

  // The entry being run lives in helperProcess.current, so its handler is still known when
  // the output arrives. The queue advances only after that result is handled.
  function pump() {
    if (helperProcess.running || helperProcess.current || root.queue.length === 0) return
    var next = root.queue[0]
    root.queue = root.queue.slice(1)
    helperProcess.handled = false
    helperProcess.current = next
    helperProcess.command = [root.helperPath].concat(next.args)
    helperProcess.running = true
  }

  // Run the current entry's handler once, with the helper's result.
  function handleResult(result) {
    var entry = helperProcess.current
    if (!entry || helperProcess.handled) return
    helperProcess.handled = true
    if (entry.handler) entry.handler(result)
  }

  // The process has exited: if it printed nothing, report that, then take the next entry.
  function finishCurrent() {
    if (helperProcess.running) return
    root.handleResult({ ok: false, error: "helper failed" })
    helperProcess.current = null
    root.pump()
  }

  // A brightness step still waiting or running: a status read now would carry the
  // old level and undo the steps the wheel has already shown.
  function brightnessPending() {
    var entry = helperProcess.current
    if (entry && !helperProcess.handled && entry.key === "brightness") return true
    return root.queue.some(function(item) { return item.key === "brightness" })
  }

  function parse(text) {
    if (text === "") return { ok: false, error: "helper failed" }
    try {
      return JSON.parse(text)
    } catch (error) {
      return { ok: false, error: "unexpected helper output" }
    }
  }

  Process {
    id: helperProcess
    property var current: null
    property bool handled: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.handleResult(root.parse(text.trim()))
    }
    onRunningChanged: {
      if (!running) Qt.callLater(root.finishCurrent)
    }
  }

  // ---- actions ------------------------------------------------------------

  function report(result, success) {
    root.failed = !result.ok
    root.message = result.ok ? success : (result.error || "failed")
  }

  // Run a helper command that changes the keyboard, report it, then re-read state.
  function act(args, key, busy, done) {
    root.message = busy
    root.failed = false
    root.enqueue(args, key, function(result) {
      root.report(result, done)
      Qt.callLater(root.refresh)
    })
  }

  function refresh() {
    root.enqueue(["status"], "status", function(result) {
      if (!result.ok) {
        root.report(result, "")
        return
      }
      root.themeHex = String(result.theme).toUpperCase()
      root.keyboardHex = String(result.keyboard || "").toUpperCase()
      root.matches = result.matches === true
      root.pinned = result.pinned === true
      if (!root.brightnessPending())
        root.brightness = Math.max(1, Math.min(5, Number(result.brightness) || 5))
      root.effect = String(result.effect || "static")
      root.rainbow = result.rainbow === true
      root.speed = Number(result.speed)
      root.transition = String(result.transition || "wave")
      root.devices = result.devices || []
      root.musicOn = result.music === true
      if (root.musicOn && result.musicBackground) root.musicBackground = String(result.musicBackground)
      if (root.musicOn && result.musicBars) root.musicBars = String(result.musicBars)
      // the battery check needs the connection this status just reported
      if (root.batteryWanted) {
        root.batteryWanted = false
        root.loadBattery()
      }
    })
  }

  function loadPalette() {
    root.enqueue(["palette"], "palette", function(result) {
      if (result.ok) root.palette = result.colors || []
    })
  }

  // The option lists come from the helper; the defaults stay if it is older or fails.
  function loadChoices() {
    root.enqueue(["choices"], "choices", function(result) {
      if (!result.ok) return
      if (Array.isArray(result.effects) && result.effects.length > 0)
        root.effects = result.effects.map(String)
      if (Array.isArray(result.bars) && result.bars.length > 0)
        root.musicBarOptions = root.barOptionsFrom(result.bars.map(String))
      if (Array.isArray(result.backgrounds) && result.backgrounds.length > 0)
        root.musicBackgroundOptions = root.backgroundOptionsFrom(result.backgrounds.map(String))
    })
  }

  function loadBattery() {
    root.battery = -1
    if (root.wired || !root.wireless) return
    root.enqueue(["battery"], "battery", function(result) {
      root.battery = result.ok ? Number(result.percent) : -1
    })
  }

  function requestPreview(text) {
    var hex = root.normalize(text)
    if (hex === "") {
      root.previewHex = ""
      return
    }
    root.enqueue(["preview", "--exact", hex], "preview", function(result) {
      root.previewHex = result.ok ? String(result.keyboard).toUpperCase() : ""
    })
  }

  // Colours are sent as shown: swatches already show what the keys get. While a colour
  // is pinned, a new one replaces the pin.
  function setColour(hex) {
    root.rainbow = false
    root.act(["apply", "--exact"].concat(root.pinned ? ["--pin"] : [], [hex]), "colour",
             "Applying " + hex + "…", "Applied " + hex)
  }

  function applyHex() {
    var hex = root.normalize(hexInput.text)
    if (hex === "") {
      root.failed = true
      root.message = "Enter a 6-digit hex colour"
      return
    }
    root.setColour(hex)
  }

  // While the visualiser holds the keyboard a command would wait 15 s for it and hold up the
  // ones behind it, "music stop" included. The panel locks these controls; the icon's wheel and
  // right-click and the key bindings come through here.
  function musicBlocks() {
    if (!root.musicOn) return false
    root.failed = true
    root.message = "Music is driving the keys"
    return true
  }

  function resetToTheme() {
    if (root.musicBlocks()) return
    root.rainbow = false
    root.previewHex = ""
    root.act(["reset"], "colour", "Returning to the theme colour…", "Back on the theme colour")
  }

  // Keep shows whether the colour is pinned: on pins the colour the keys have now, off
  // releases it so the next theme change sets the theme colour.
  function setKeep(on) {
    if (root.keyboardHex === "") return
    root.pinned = on
    root.act(["apply", "--exact"].concat(on ? ["--pin"] : [], [root.keyboardHex]), "colour",
             on ? "Pinning " + root.keyboardHex + "…" : "Unpinning…",
             on ? "Pinned " + root.keyboardHex : "Unpinned: the next theme change sets the theme colour")
  }

  function setBrightness(level) {
    if (root.musicBlocks()) return
    level = Math.max(1, Math.min(5, level))
    root.brightness = level
    root.act(["brightness", String(level)], "brightness", "Brightness " + level + "…",
             "Brightness " + level)
  }

  // One brightness step per wheel notch (120 units). A touchpad sends many small
  // deltas for one swipe, so they add up first. The queue keeps only the latest
  // level, so fast scrolling never piles up commands.
  function wheelStep(delta) {
    if (delta === 0 || !root.connected) return
    root.wheelPending += delta
    while (Math.abs(root.wheelPending) >= 120) {
      var step = root.wheelPending > 0 ? 1 : -1
      root.wheelPending -= step * 120
      var level = Math.max(1, Math.min(5, root.brightness + step))
      if (level !== root.brightness) root.setBrightness(level)
    }
  }

  // The rainbow is a flag on the current effect, not an effect of its own. Speed changes
  // while it is on go through here too, so they keep it.
  // Its own queue key: an effect click after it must not replace it, and a newer rainbow
  // command (a speed change) replaces an older one, so the latest value wins.
  function setRainbow(on, speed) {
    root.rainbow = on
    if (speed !== undefined) root.speed = speed
    root.act(["rainbow", on ? "on" : "off"].concat(speed === undefined ? [] : [String(speed)]),
             "rainbow", on ? "Rainbow…" : "Rainbow off…", on ? "Rainbow" : "Rainbow off")
  }

  function setEffect(name, speed) {
    root.effect = name
    root.speed = speed
    root.act(["effect", name, String(speed)], "effect", "Switching to " + name + "…",
             "Effect: " + name)
  }

  // Saved for the next colour change; nothing changes on the keys now.
  function setTransition(style) {
    root.transition = style
    root.act(["transition", style], "transition", "Transition: " + style + "…",
             style === "none" ? "Colours change at once" : "Colours change with a " + style)
  }

  function setMusic(on) {
    root.act(on ? ["music", "start", "--bars", root.musicBars, "--background", root.musicBackground]
                : ["music", "stop"], "music",
             on ? "Starting the music visualiser…" : "Stopping the music visualiser…",
             on ? "Music on: bars follow the sound" : "Music off, back on the theme colour")
  }

  // The value one step from `current` in `values` (direction -1 or 1), stopping at the ends.
  function neighbour(values, current, direction) {
    var i = values.indexOf(current)
    return values[Math.max(0, Math.min(values.length - 1, i + direction))]
  }

  // A dropdown change: remembered always, sent only while the music runs (it restarts).
  function setMusicColours(bars, background) {
    root.musicBars = bars
    root.musicBackground = background
    if (root.musicOn) root.setMusic(true)
  }

  onOpenedChanged: {
    if (!opened) return
    root.batteryWanted = true
    root.refresh()
    root.loadPalette()
    hexInput.text = ""
    root.previewHex = ""
    root.message = ""
  }

  Component.onCompleted: {
    Qt.callLater(root.refresh)
    Qt.callLater(root.loadChoices)
  }

  // ---- connection -----------------------------------------------------------
  // The devices file changes on every plug and unplug, so the widget follows the
  // connection without polling. Until it exists, the status command is all there is.

  function applyDevicesFile(text) {
    var names = String(text || "").trim().split(",").map(function(name) { return name.trim() })
    root.devices = names.filter(function(name) { return name === "wired" || name === "wireless" })
  }

  FileView {
    path: root.devicesPath
    watchChanges: true
    printErrors: false
    onLoaded: {
      root.applyDevicesFile(text())
      if (root.devicesFileSeen) root.refresh()
      root.devicesFileSeen = true
    }
    onLoadFailed: root.devicesFileSeen = true
    onFileChanged: reload()
  }

  // state.json is rewritten after every change to the keyboard, whoever made it: the widget on
  // another monitor, f75ctl in a terminal, or the theme hook. Read it back so all copies agree.
  property bool stateFileSeen: false

  FileView {
    path: Quickshell.env("HOME") + "/.local/state/omarchy/aula-f75/state.json"
    watchChanges: true
    printErrors: false
    onLoaded: {
      if (root.stateFileSeen) stateTimer.restart()
      root.stateFileSeen = true
    }
    onLoadFailed: root.stateFileSeen = true
    onFileChanged: reload()
  }

  // Waits out this widget's own commands: a status read between two of them would briefly
  // show the older value.
  Timer {
    id: stateTimer
    interval: 300
    onTriggered: {
      if (helperProcess.current || root.queue.length > 0) stateTimer.restart()
      else root.refresh()
    }
  }

  // The theme change moves the keyboard colour. The hook applies it a moment later,
  // so wait for that before reading state back.
  Connections {
    target: Commons.Color

    function onAccentChanged() {
      settleTimer.restart()
    }
  }

  Timer {
    id: settleTimer
    interval: 2500
    onTriggered: {
      root.refresh()
      if (root.opened) root.loadPalette()
    }
  }

  // Every monitor's bar builds a copy of this widget: the first answers, and the next takes over
  // when it goes. Omarchy 4.5 has ShellIpc for this, but 4.0 doesn't, and the widget must load there.
  IpcHandler {
    target: root.moduleName

    function open(): void { root.open() }
    function close(): void { root.close() }
    function toggle(): void { root.toggle() }
    function refresh(): void { root.refresh() }
    function reset(): void { root.resetToTheme() }
    function music(): void { root.setMusic(!root.musicOn) }
    function brightness(level: int): void { root.setBrightness(level) }
    function brighter(): void { root.setBrightness(root.brightness + 1) }
    function dimmer(): void { root.setBrightness(root.brightness - 1) }
  }

  // ---- bar icon -------------------------------------------------------------

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰧹"
    useActiveColor: false
    dimmed: !root.connected
    tooltipText: root.tooltipText
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) root.resetToTheme()
      else root.toggle()
    }
    onWheelMoved: function(delta) { root.wheelStep(delta) }
  }

  // ---- panel ----------------------------------------------------------------

  // Dropdown that opens upward (the panel sits at the bottom of the screen).
  // The mouse wheel steps to the neighbouring option, clamped at the ends.
  component OptionDropdown: Item {
    id: dd
    property var options: []          // [{ value, label }]
    property string value: ""         // the selected value
    property int fieldWidth: Style.space(170)
    property real turn: 0             // wheel delta not yet turned into a step
    signal picked(string value)

    width: fieldWidth
    height: Style.spacing.controlHeight

    Rectangle {
      id: trigger
      anchors.fill: parent
      radius: Style.cornerRadius
      color: mouse.containsMouse ? Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.10) : "transparent"
      border.width: Style.space(1)
      border.color: popup.opened || mouse.containsMouse ? root.fg : Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.45)

      Text {
        anchors.left: parent.left
        anchors.right: chevron.left
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Style.spacing.controlPaddingX
        anchors.rightMargin: Style.spacing.md
        text: root.optionLabel(dd.options, dd.value)
        color: root.fg
        font.family: root.family
        font.pixelSize: Style.font.body
        elide: Text.ElideRight
      }

      Text {
        id: chevron
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.rightMargin: Style.spacing.controlGap
        text: "\udb80\udd40"
        color: Qt.darker(root.fg, 1.2)
        font.family: root.family
        font.pixelSize: Style.font.body
      }

      MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: popup.opened ? popup.close() : popup.open()
        // a wheel notch steps to the neighbouring option; a touchpad's small steps add up
        onWheel: function(wheel) {
          dd.turn += wheel.angleDelta.y
          if (Math.abs(dd.turn) < 120) return
          var values = dd.options.map(function(o) { return o.value })
          var next = root.neighbour(values, dd.value, dd.turn > 0 ? -1 : 1)
          dd.turn = 0
          if (next !== dd.value) dd.picked(next)
        }
      }

      Popup {
        id: popup
        parent: trigger
        x: 0
        y: -height - Style.space(4)
        width: trigger.width
        padding: Style.space(1)
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        height: Math.min(column.height, Style.space(240)) + 2 * padding

        background: Rectangle {
          color: Commons.Color.popups.background
          radius: Style.cornerRadius
          border.width: Style.space(1)
          border.color: Commons.Color.popups.border
        }

        contentItem: Flickable {
          clip: true
          contentWidth: width
          contentHeight: column.height
          boundsBehavior: Flickable.StopAtBounds

          Column {
            id: column
            width: parent.width

            Repeater {
              model: dd.options
              delegate: Rectangle {
                required property var modelData
                readonly property bool current: modelData.value === dd.value
                width: column.width
                height: Style.spacing.controlHeight
                color: current ? Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.22)
                               : (optMouse.containsMouse ? Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.10) : "transparent")

                Text {
                  anchors.left: parent.left
                  anchors.right: parent.right
                  anchors.verticalCenter: parent.verticalCenter
                  anchors.leftMargin: Style.spacing.controlPaddingX
                  text: modelData.label
                  color: root.fg
                  font.family: root.family
                  font.pixelSize: Style.font.body
                  font.bold: parent.current
                  elide: Text.ElideRight
                }

                MouseArea {
                  id: optMouse
                  anchors.fill: parent
                  hoverEnabled: true
                  cursorShape: Qt.PointingHandCursor
                  onClicked: {
                    popup.close()
                    if (!current) dd.picked(modelData.value)
                  }
                }
              }
            }
          }
        }
      }
    }
  }

  // Swatch row: theme palette or bright presets.
  component SwatchRow: Flow {
    id: row
    property var colors: []           // hex strings
    property bool withRainbow: false  // a first swatch that toggles the rainbow
    width: parent ? parent.width : 0
    spacing: Style.space(8)

    Rectangle {
      visible: row.withRainbow
      width: Style.space(26)
      height: width
      radius: width / 2
      color: "transparent"
      border.width: root.rainbow ? Style.space(2) : Math.max(1, Style.space(1))
      border.color: root.rainbow ? root.fg : Qt.darker(root.fg, 2.0)

      // Canvas needs no extra import; a conical gradient sweeps the hues round the circle.
      Canvas {
        anchors.fill: parent
        anchors.margins: parent.border.width
        onWidthChanged: requestPaint()
        onPaint: {
          var ctx = getContext("2d")
          ctx.clearRect(0, 0, width, height)
          var gradient = ctx.createConicalGradient(width / 2, height / 2, 0)
          for (var i = 0; i <= 6; i++)
            gradient.addColorStop(i / 6, Qt.hsla(i / 6, 1.0, 0.5, 1.0))
          ctx.fillStyle = gradient
          ctx.beginPath()
          ctx.arc(width / 2, height / 2, width / 2, 0, 2 * Math.PI)
          ctx.fill()
        }
      }

      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.setRainbow(!root.rainbow)
      }
    }

    Repeater {
      model: row.colors

      Rectangle {
        required property string modelData
        width: Style.space(26)
        height: width
        radius: width / 2
        color: modelData
        // while the rainbow is on, only the rainbow swatch is the keys' colour
        readonly property bool current: !root.rainbow && root.normalize(modelData) === root.keyboardHex
        border.width: current ? Style.space(2) : Math.max(1, Style.space(1))
        border.color: current ? root.fg : Qt.darker(root.fg, 2.0)

        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.setColour(root.normalize(modelData))
        }
      }
    }
  }

  // A labelled row: caption on the left, control on the right.
  component LabelledRow: Item {
    id: lrow
    property string label: ""
    default property alias content: slot.data
    width: parent ? parent.width : 0
    implicitHeight: Math.max(caption.implicitHeight, slot.childrenRect.height)

    Text {
      id: caption
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      text: lrow.label
      color: root.fg
      font.family: root.family
      font.pixelSize: Style.font.caption
    }

    Item {
      id: slot
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      width: childrenRect.width
      height: childrenRect.height
    }
  }

  // Small dim caption line.
  component Caption: Text {
    width: parent ? parent.width : implicitWidth
    color: root.dim
    font.family: root.family
    font.pixelSize: Style.font.caption
    elide: Text.ElideRight
  }

  readonly property bool statusShown: root.message !== "" && (root.busyMessage || root.failed)
  readonly property bool busyMessage: /…$/.test(root.message)
  readonly property bool lowBattery: root.battery >= 0 && root.battery < 20
  // Title: what the keys show. Pill: the effect. Meta line: how that relates to the theme.
  readonly property string heroTitle: {
    if (!root.connected) return "Not connected"
    if (root.musicOn) return "Music"
    var colour = root.rainbow ? "Rainbow" : root.sameColour ? "Theme colour" : (root.keyboardHex || "—")
    return (root.pinned ? "󰐃 " : "") + colour
  }
  readonly property string heroDetail: !root.connected ? ""
    : root.musicOn ? root.displayName(root.musicBars) : root.displayName(root.effect)
  readonly property string heroMeta: !root.connected ? "Plug in cable or dongle"
    : root.musicOn ? "Bars over " + root.displayName(root.musicBackground).toLowerCase()
    : root.sameColour ? (root.pinned ? "Kept · matches the theme" : "Matches the theme")
    : (root.pinned ? "Kept · theme " : "Theme ") + root.themeHex

  // The hero's colour chip: the keys' colour, the rainbow bar, or grey.
  Component {
    id: heroChip
    Rectangle {
      width: Style.space(20)
      height: Style.space(20)
      radius: Style.space(5)
      color: !root.connected ? Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.25)
        : root.musicOn || root.rainbow ? "transparent"
        : (root.keyboardHex !== "" ? root.keyboardHex : "transparent")
      border.width: Math.max(1, Style.space(1))
      border.color: Qt.darker(root.fg, 1.8)

      Rectangle {
        visible: root.connected && root.rainbow && !root.musicOn
        anchors.fill: parent
        anchors.margins: parent.border.width
        radius: Math.max(0, parent.radius - parent.border.width)
        gradient: Gradient {
          orientation: Gradient.Horizontal
          GradientStop { position: 0.0; color: "#FF0000" }
          GradientStop { position: 0.17; color: "#FF8000" }
          GradientStop { position: 0.33; color: "#FFE000" }
          GradientStop { position: 0.5; color: "#00D040" }
          GradientStop { position: 0.67; color: "#00A0FF" }
          GradientStop { position: 0.83; color: "#8030FF" }
          GradientStop { position: 1.0; color: "#FF2D95" }
        }
      }

      // music drives the keys: a note instead of a colour
      Text {
        visible: root.connected && root.musicOn
        anchors.centerIn: parent
        text: "󰝚"
        color: root.fg
        font.family: root.family
        font.pixelSize: Style.space(13)
      }
    }
  }

  Component {
    id: resetControl
    Button {
      text: "Reset"
      bordered: true
      foreground: root.fg
      fontFamily: root.family
      fontSize: Style.font.caption
      onClicked: root.resetToTheme()
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(320))
    // no cap: the panel grows with its content, up to the screen's height
    contentHeight: panel.fittedContentHeight(panelColumn.implicitHeight)

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onCloseRequested: root.close()

      Column {
        id: panelColumn
        width: parent.width
        spacing: Style.space(10)

        // Title and connection.
        Item {
          width: parent.width
          implicitHeight: titleText.implicitHeight

          Text {
            id: titleText
            text: "AULA F75 Max"
            color: root.fg
            font.family: root.family
            font.pixelSize: Style.font.title
            font.bold: true
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
          }

          Row {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter

            Text {
              text: root.wired ? "CABLE" : root.wireless ? "2.4G" : "OFFLINE"
              color: root.dim
              font.family: root.family
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1.2
            }

            Text {
              visible: !root.wired && root.wireless && root.battery >= 0
              text: " · " + root.battery + "%"
              color: root.lowBattery ? Commons.Color.urgent : root.dim
              font.family: root.family
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1.2
            }
          }
        }

        // State at a glance: colour chip, colour and effect, theme relation, reset.
        PanelHero {
          foreground: root.fg
          fontFamily: root.family
          iconComponent: heroChip
          title: root.heroTitle
          detail: root.heroDetail
          meta: root.heroMeta
          trailingControl: root.connected && !root.sameColour && !root.musicOn ? resetControl : null
        }

        // Everything below needs a keyboard.
        Column {
          visible: root.connected
          width: parent.width
          spacing: Style.space(10)

          PanelSeparator { foreground: root.fg }

          // ---- colour ----
          Column {
            width: parent.width
            spacing: Style.space(8)
            enabled: !root.musicOn
            opacity: root.musicOn ? 0.45 : 1

            PanelSectionHeader {
              text: "COLOUR"
              foreground: root.fg
              fontFamily: root.family
            }

            Caption {
              visible: root.musicOn
              text: "Music is driving the keys"
            }

            Caption {
              visible: root.palette.length > 0
              text: "Theme"
            }

            SwatchRow {
              visible: root.palette.length > 0
              colors: root.palette.map(function(c) { return c.target })
            }

            Caption { text: "Presets" }

            SwatchRow {
              withRainbow: true
              colors: root.brights
            }

            Row {
              width: parent.width
              spacing: Style.space(8)

              Rectangle {
                width: parent.width - applyButton.width - Style.space(8)
                height: Style.space(30)
                radius: Style.space(4)
                color: "transparent"
                border.width: Math.max(1, Style.space(1))
                border.color: Qt.darker(root.fg, 1.8)

                TextInput {
                  id: hexInput
                  anchors.fill: parent
                  anchors.leftMargin: Style.space(10)
                  anchors.rightMargin: Style.space(10) + previewDot.width
                  verticalAlignment: TextInput.AlignVCenter
                  maximumLength: 7
                  color: root.fg
                  selectionColor: root.fg
                  selectedTextColor: root.bg
                  font.family: root.family
                  font.pixelSize: Style.font.caption
                  onTextEdited: root.requestPreview(text)
                  Keys.onReturnPressed: root.applyHex()
                  Keys.onEnterPressed: root.applyHex()
                }

                Text {
                  anchors.left: parent.left
                  anchors.leftMargin: Style.space(10)
                  anchors.verticalCenter: parent.verticalCenter
                  visible: hexInput.text === ""
                  text: "#RRGGBB"
                  color: Qt.darker(root.fg, 1.8)
                  font.family: root.family
                  font.pixelSize: Style.font.caption
                }

                Rectangle {
                  id: previewDot
                  anchors.right: parent.right
                  anchors.rightMargin: Style.space(8)
                  anchors.verticalCenter: parent.verticalCenter
                  width: Style.space(14)
                  height: width
                  radius: width / 2
                  visible: root.previewHex !== ""
                  color: root.previewHex !== "" ? root.previewHex : "transparent"
                  border.width: Math.max(1, Style.space(1))
                  border.color: Qt.darker(root.fg, 1.8)
                }
              }

              Button {
                id: applyButton
                text: "Apply"
                bordered: true
                foreground: root.fg
                fontFamily: root.family
                fontSize: Style.font.caption
                onClicked: root.applyHex()
              }
            }

            LabelledRow {
              label: "Keep when the theme changes"
              ToggleSwitch {
                checked: root.pinned
                foreground: root.fg
                onToggled: root.setKeep(!root.pinned)
              }
            }
          }

          PanelSeparator { foreground: root.fg }

          // ---- light ----
          Column {
            width: parent.width
            spacing: Style.space(8)
            enabled: !root.musicOn
            opacity: root.musicOn ? 0.45 : 1

            PanelSectionHeader {
              text: "LIGHT"
              foreground: root.fg
              fontFamily: root.family
            }

            LabelledRow {
              label: "Brightness"
              // Sends on release, like speed; the queue keeps only the latest level.
              PanelSlider {
                width: Style.space(170)
                bar: root.bar
                minimum: 1
                maximum: 5
                step: 1
                integer: true
                tickCount: 5
                value: root.brightness
                onReleased: function(value) { root.setBrightness(Math.round(value)) }
              }
            }

            LabelledRow {
              label: "Effect"
              OptionDropdown {
                fieldWidth: root.dropdownWidth
                options: root.effects.map(function(n) { return { value: n, label: root.displayName(n) } })
                value: root.effect
                onPicked: function(v) { if (v !== root.effect) root.setEffect(v, root.speed) }
              }
            }

            LabelledRow {
              visible: root.effect !== "static"
              label: "Speed"
              PanelSlider {
                width: Style.space(170)
                bar: root.bar
                minimum: 0
                maximum: 5
                step: 1
                integer: true
                tickCount: 6
                value: root.speed
                onReleased: function(value) {
                  if (root.rainbow) root.setRainbow(true, Math.round(value))
                  else root.setEffect(root.effect, Math.round(value))
                }
              }
            }

            // Only a static-to-static colour change over the cable uses it.
            LabelledRow {
              visible: root.effect === "static" && !root.rainbow && root.wired
              label: "Colour change"
              ButtonGroup {
                options: [{ value: "none", label: "None" }, { value: "fade", label: "Fade" },
                          { value: "wave", label: "Wave" }, { value: "explode", label: "Burst" }]
                value: root.transition
                foreground: root.fg
                fontFamily: root.family
                fontSize: Style.font.caption
                onChanged: function(value) { root.setTransition(value) }
              }
            }
          }

          PanelSeparator { foreground: root.fg }

          // ---- music ----
          Column {
            width: parent.width
            spacing: Style.space(8)

            Item {
              width: parent.width
              implicitHeight: Math.max(musicHeader.implicitHeight, musicSwitch.implicitHeight)

              PanelSectionHeader {
                id: musicHeader
                text: "MUSIC"
                foreground: root.fg
                fontFamily: root.family
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
              }

              ToggleSwitch {
                id: musicSwitch
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                trackHeight: Style.space(18)
                cursorPad: Style.space(3)
                enabled: root.wired || root.musicOn    // music can always be stopped
                opacity: root.wired ? 1 : 0.5
                checked: root.musicOn
                foreground: root.fg
                onToggled: root.setMusic(!root.musicOn)
              }
            }

            Caption {
              visible: !root.wired
              text: "Needs the USB cable"
            }

            LabelledRow {
              visible: root.wired
              label: "Bars"
              OptionDropdown {
                fieldWidth: root.dropdownWidth
                // dimmed while the music is off: the choice is only stored until it starts
                opacity: root.musicOn ? 1 : 0.5
                options: root.musicBarOptions
                value: root.musicBars
                onPicked: function(v) { root.setMusicColours(v, root.musicBackground) }
              }
            }

            LabelledRow {
              visible: root.wired
              label: "Behind the bars"
              OptionDropdown {
                fieldWidth: root.dropdownWidth
                opacity: root.musicOn ? 1 : 0.5
                options: root.musicBackgroundOptions
                value: root.musicBackground
                onPicked: function(v) { root.setMusicColours(root.musicBars, v) }
              }
            }
          }
        }

        // Fixed-height status line: text only while busy or on an error.
        Text {
          width: parent.width
          height: lineMetrics.height
          textFormat: Text.PlainText
          text: root.statusShown ? root.message : " "
          maximumLineCount: 1
          elide: Text.ElideRight
          color: root.failed ? Commons.Color.urgent : root.dim
          font.family: root.family
          font.pixelSize: Style.font.caption
        }
      }
    }
  }
}
