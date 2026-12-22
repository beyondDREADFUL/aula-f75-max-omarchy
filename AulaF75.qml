import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "ui" as F75

// Bar widget for the AULA F75 Max: a keyboard icon, and the panel with the keyboard's looks.
// Left-click opens the panel, right-click returns to the theme colour, the wheel changes the
// brightness.
//
// ui/LooksPanel.qml is the panel. It shows `status` and asks for commands; this file runs them
// through bin/aula-f75, one at a time, and keeps `status` current.
Panel {
  id: root

  moduleName: "beyond.aula-f75"
  ipcTarget: moduleName
  manageIpc: false

  property var status: null              // the helper's last status
  property string error: ""
  property int battery: -1               // percent over 2.4 GHz, -1 when unknown
  property bool wasOpened: false         // builds the panel on the first open, then keeps it
  property real wheelPending: 0          // wheel delta not yet turned into a brightness step
  property int wantedBrightness: 0       // the level the wheel is on its way to, 0 for none

  readonly property string helper: String(Qt.resolvedUrl("bin/aula-f75")).replace(/^file:\/\//, "")
  readonly property string stateDir: Quickshell.env("HOME") + "/.local/state/omarchy/aula-f75"
  readonly property var devices: status ? status.devices || [] : []
  readonly property bool connected: devices.length > 0
  readonly property bool wired: devices.indexOf("wired") >= 0
  readonly property bool musicOn: !!(status && status.music && status.music.on)
  readonly property int brightness: wantedBrightness || (status ? status.brightness : 5)
  // Setting from the widget's shell.json entry, injected by the bar into `settings`.
  readonly property bool shown: connected || root.setting("hideWhenDisconnected", false) !== true
  readonly property string tooltipText: {
    if (!connected) return "Keyboard not connected"
    var parts = [musicOn ? "Music" : status.rainbow ? "Rainbow" : status.lookName || "Your look"]
    if (!musicOn && status.effect !== "static") parts.push(plain(status.effect))
    return parts.concat([brightness + "/5", wired ? "cable" : "2.4G"]).join(" · ")
  }

  // A saved look's name is the user's text, and the bar's tooltip may read markup.
  function plain(text) { return String(text).replace(/[<>&]/g, "").replace(/-/g, " ") }

  visible: shown
  implicitWidth: shown ? button.implicitWidth : 0
  implicitHeight: shown ? button.implicitHeight : 0
  onShownChanged: if (!shown) root.close()

  // ---- commands ---------------------------------------------------------------
  // One helper process at a time. A command that follows an unsent one of its kind replaces it,
  // so a fast wheel or a run of paint strokes sends only the newest.

  property var queue: []
  readonly property bool busy: helperProcess.running || queue.length > 0

  function send(args) {
    var kind = args[0], next = root.queue.slice(), last = next[next.length - 1]
    if (last && last[0] === kind && ["look", "brightness", "effect", "speed", "status"].indexOf(kind) >= 0) next.pop()
    next.push(args)
    root.queue = next
    root.pump()
  }

  function run(args) {
    root.error = ""
    // the panel is what remembers a look that isn't saved, so it must exist before that goes
    if (root.status && root.status.lookId === "") root.wasOpened = true
    root.send(args)
  }

  function refresh() { root.send(["status"]) }

  function pump() {
    if (helperProcess.running || root.queue.length === 0) return
    helperProcess.args = root.queue[0]
    helperProcess.command = [root.helper].concat(root.queue[0])
    helperProcess.running = true         // before the queue shrinks, so `busy` never drops between two
    root.queue = root.queue.slice(1)
  }

  function finish(text) {
    var result
    try { result = JSON.parse(text) } catch (e) { result = { ok: false, error: "the helper failed" } }
    var command = helperProcess.args[0]
    if (command === "battery") root.battery = result.ok ? Number(result.percent) : -1
    else if (result.ok) root.status = result
    else {
      root.error = String(result.error || "that failed")
      if (command !== "status") root.refresh()
    }
    if (command === "brightness" && !root.queue.some(function(a) { return a[0] === "brightness" })) root.wantedBrightness = 0
    if (command !== "battery" && root.opened && root.connected && !root.wired && root.battery < 0 && !root.batteryAsked) {
      root.batteryAsked = true
      root.send(["battery"])
    }
  }
  property bool batteryAsked: false

  Process {
    id: helperProcess
    property var args: [""]
    stdout: StdioCollector { id: answer; waitForEnd: true }
    onExited: {
      root.finish(answer.text.trim())
      Qt.callLater(root.pump)
    }
  }

  function reset() { root.run(["reset"]) }

  function setBrightness(level) {
    level = Math.max(1, Math.min(5, level))
    if (level === root.brightness || !root.connected || root.musicOn) return
    root.wantedBrightness = level
    root.run(["brightness", String(level)])
  }

  // One step per wheel notch (120 units); a touchpad's small deltas add up first.
  function wheelStep(delta) {
    root.wheelPending += delta
    var steps = root.wheelPending > 0 ? Math.floor(root.wheelPending / 120) : Math.ceil(root.wheelPending / 120)
    root.wheelPending -= steps * 120
    if (steps !== 0) root.setBrightness(root.brightness + steps)
  }

  // The look `step` places along in the gallery's order, going round.
  function stepLook(step) {
    if (!root.status || root.musicOn) return
    var ids = root.status.looks.map(function(l) { return l.id }), at = ids.indexOf(root.status.lookId)
    root.run(["look", ids[((at < 0 && step < 0 ? 0 : at) + step + ids.length) % ids.length]])
  }

  function toggleMusic() { root.run(["music", "toggle"]) }

  onOpenedChanged: {
    if (opened) {
      root.wasOpened = true
      root.error = ""
      root.battery = -1
      root.batteryAsked = false
      root.refresh()
    } else if (looks.item) looks.item.closed()
  }
  Component.onCompleted: Qt.callLater(root.refresh)

  // ---- staying current without polling ----------------------------------------
  // Every apply rewrites state.json, whoever ran it: the widget on another monitor, a terminal,
  // the theme hook. Every plug and unplug rewrites devices.

  component Watched: FileView {
    property bool seen: false            // the first read is startup, not a change
    watchChanges: true
    printErrors: false
    onLoaded: { if (seen) changed.restart(); seen = true }
    onLoadFailed: seen = true
    onFileChanged: reload()
  }
  Watched { path: root.stateDir + "/state.json" }
  Watched { path: root.stateDir + "/devices" }

  // Waits out this widget's own commands, whose answers carry the status anyway.
  Timer {
    id: changed
    interval: 300
    onTriggered: if (root.busy) restart(); else root.refresh()
  }

  // Every monitor's bar builds a copy of this widget: the first answers, and the next takes over
  // when it goes. Omarchy 4.5 has ShellIpc for this, but 4.0 doesn't, and the widget must load there.
  IpcHandler {
    target: root.moduleName

    function open(): void { root.open() }
    function close(): void { root.close() }
    function toggle(): void { root.toggle() }
    function refresh(): void { root.refresh() }
    function reset(): void { root.reset() }
    function music(): void { root.toggleMusic() }
    function look(id: string): void { root.run(["look", id]) }
    function nextLook(): void { root.stepLook(1) }
    function previousLook(): void { root.stepLook(-1) }
    function brightness(level: int): void { root.setBrightness(level) }
    function brighter(): void { root.setBrightness(root.brightness + 1) }
    function dimmer(): void { root.setBrightness(root.brightness - 1) }
  }

  // ---- bar icon and panel -------------------------------------------------------

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰧹"
    useActiveColor: false
    dimmed: !root.connected
    tooltipText: root.plain(root.tooltipText)
    onPressed: function(mouseButton) {
      if (mouseButton !== Qt.RightButton) root.toggle()
      else if (!root.musicOn) root.reset()
    }
    onWheelMoved: function(delta) { root.wheelStep(delta) }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keys
    contentWidth: panel.fittedContentWidth(Style.space(640) + 2 * panel.padding)
    contentHeight: panel.fittedContentHeight(looks.item ? looks.item.implicitHeight : Style.space(640))

    PanelKeyCatcher {
      id: keys
      anchors.fill: parent
      blocked: !!looks.item && looks.item.typing
      onCloseRequested: if (!looks.item || !looks.item.back()) root.close()
      onMoveRequested: function(dx, dy) { looks.item.moveCursor(dx, dy) }
      onActivateRequested: looks.item.activateCursor()
      onTabRequested: function(direction) { looks.item.nextShelf(direction) }
      onTextKey: function(text) { looks.item.key(text) }

      // A screen too low for the panel scrolls it.
      Flickable {
        anchors.fill: parent
        contentHeight: looks.item ? looks.item.implicitHeight : height
        interactive: contentHeight > height + 1
        clip: interactive
        boundsBehavior: Flickable.StopAtBounds

        Loader {
          id: looks
          width: parent.width
          active: root.wasOpened
          sourceComponent: F75.LooksPanel {
            status: root.status
            busy: root.busy ? "busy" : ""
            error: root.error
            battery: root.battery
            live: root.opened
            onRun: function(args) { root.run(args) }
            onTypingChanged: if (!typing && root.opened) keys.forceActiveFocus()
          }
        }
      }
    }
  }
}
