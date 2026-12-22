import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Keys.js" as Board
import "Looks.js" as Looks
import "Motions.js" as Motions

// Pick a look by seeing it: the keyboard as it is now, and every other look under it. What the
// pointer is on plays on the drawn keyboard first, and nothing is sent until it is clicked.
Item {
  id: root

  property var status: null
  property string busy: ""
  property string error: ""
  property int battery: -1               // percent over 2.4 GHz, -1 unknown
  property bool live: true               // the panel is open
  signal run(var args)

  // Where to start; a render sets these.
  property string shelf: "looks"         // looks | motion | music
  property bool editing: false
  property string tool: "key"            // key | group | all | fade
  property string brush: ""
  property int stop: 0
  property bool renaming: false
  property bool deleting: false

  // The panel was closed: the next visit starts at the looks.
  function closed() {
    done()
    renaming = false; deleting = false
    dwell.stop(); peek = null
    if (!music.on) shelf = "looks"
  }

  implicitWidth: Style.space(640)
  implicitHeight: page.implicitHeight

  // ---- what is shown: the status, with choices still on their way laid over it ----

  property var ahead: ({})
  readonly property var shown: Object.assign({}, status || {}, ahead)
  readonly property var theme: shown.theme || { name: "", roles: {} }
  readonly property var roles: theme.roles || {}
  readonly property var look: shown.look || { kind: "solid", color: "accent" }
  readonly property string lookId: shown.lookId || ""
  readonly property string lookName: shown.lookName || "your look"
  readonly property string effect: shown.effect || "static"
  readonly property bool rainbow: shown.rainbow === true
  readonly property var devices: shown.devices || []
  readonly property bool connected: devices.length > 0
  readonly property bool wired: devices.indexOf("wired") >= 0
  readonly property var music: shown.music || { on: false, bars: "rainbow", background: "off", keys: [] }
  readonly property var looks: shown.looks || []
  readonly property var entry: looks.find(function(l) { return l.id === lookId }) || null
  readonly property bool own: entry !== null && !entry.builtin
  readonly property bool hidden: rainbow || (effect !== "static" && !Looks.uniform(shown.keys || [""]))

  function capital(text) { return text.charAt(0).toUpperCase() + text.slice(1) }
  function expect(fields) { ahead = Object.assign({}, ahead, fields) }

  // An answer that says what was expected settles it; one for an older click changes nothing.
  onStatusChanged: {
    keepReplaced()
    var left = {}
    for (var k in ahead) if (busy !== "" && JSON.stringify(ahead[k]) !== JSON.stringify(status[k])) left[k] = ahead[k]
    ahead = left
    if (unsaved && status && status.looks && status.looks.some(function(l) { return Looks.same(l.look, root.unsaved.look) })) unsaved = null
    if (status && status.music && status.music.on) { done(); shelf = "music" }    // it locks the looks
  }
  // It names the look on the keys: a question about the last one no longer holds.
  onLookIdChanged: { renaming = false; deleting = false }
  onBusyChanged: if (busy === "") Qt.callLater(function() { if (root.busy === "") root.ahead = ({}) })
  onErrorChanged: if (error !== "") { ahead = ({}); discarding = false }

  readonly property var keysNow: editing && work ? Looks.render(work, roles)
    : music.on ? (ahead.music ? Looks.bars(music.bars, music.background, shown.main) : music.keys)
    : rainbow ? Looks.rainbow()
    : effect === "single-on" ? Looks.fill("#000000")
    : effect !== "static" ? Looks.fill(shown.main)
    : shown.keys || []

  // ---- what the drawn keyboard plays ----

  property var peek: null                // under the pointer: {item} or what a shelf says
  property var aim: null
  property bool leaving: false           // just off a preview: a short way back
  property bool sweeps: true             // false after a look sent as it is, which comes at once
  readonly property bool resting: effect === "static" && !rainbow
  readonly property string style: wired && resting ? shown.transition || "none" : "none"

  // on: the pointer came onto it, else it left. The next thing can report first, and leaving
  // the one before must not end its preview.
  function lookAt(what, on) {
    if (!on && what && (!aim || nameOf(aim) !== nameOf(what))) return
    aim = on ? what : null
    dwell.restart()
  }
  // It was clicked: from here on the drawing shows the keys, whatever changes them next.
  function taken() { dwell.stop(); aim = null; peek = null }
  function nameOf(what) { return what.item ? "look " + what.item.id : JSON.stringify(what) }
  Timer {
    id: dwell                            // passing over a tile on the way to another shows nothing
    interval: root.aim ? 110 : 160
    onTriggered: {
      if (root.peek && !root.aim) { root.leaving = true; back.restart() }
      root.peek = root.aim
    }
  }
  Timer { id: back; interval: 350; onTriggered: root.leaving = false }
  onEditingChanged: { dwell.stop(); peek = null }
  onShelfChanged: { dwell.stop(); peek = null }

  function sceneOf(look, keys, main, effect, rainbow, speed, style) {
    if (effect !== "static") return { motion: effect, speed: speed, colour: main, rainbow: rainbow }
    if (rainbow) return { keys: Looks.rainbow() }
    return { keys: keys, look: look, style: style }
  }
  function barScene(bars, background) { return { bars: bars, background: background, colour: shown.main || "#000000" } }

  readonly property var sceneNow: editing && work ? { keys: keysNow }
    : music.on ? barScene(music.bars, music.background)
    : sceneOf(look, shown.keys || [], shown.main || "#000000", effect, rainbow, shown.speed,
              leaving ? "fade" : sweeps && lookId !== "" ? style : "none")

  readonly property var scene: {
    var p = peek
    if (!p || editing || !connected) return sceneNow
    if (p.item) {                        // the same rules as pick()
      var i = p.item, moves = i.effect ? i.effect : Looks.uniform(i.keys) ? effect : "static"
      return sceneOf(i.look, i.keys, Looks.mainColour(i.look, roles), moves, i.rainbow === true,
                     i.speed >= 0 ? i.speed : shown.speed, i.id === "" ? "none" : style)
    }
    if (p.effect !== undefined) return sceneOf(look, shown.keys, shown.main, p.effect, rainbow, shown.speed, "none")
    if (p.rainbow !== undefined) return sceneOf(look, shown.keys, shown.main, effect, p.rainbow, shown.speed, "none")
    if (p.style !== undefined) {         // the way in, shown with a look that has a direction
      var demo = looks.find(function(l) { return l.id === (root.lookId === "sunset" ? "candy" : "sunset") })
      return demo ? { keys: demo.keys, look: demo.look, style: p.style, start: shown.keys } : sceneNow
    }
    return barScene(p.bars || music.bars, p.background || music.background)
  }
  readonly property bool previewing: peek !== null && !editing && JSON.stringify([scene.keys, scene.motion, scene.rainbow, scene.bars, scene.background, scene.start])
    !== JSON.stringify([sceneNow.keys, sceneNow.motion, sceneNow.rainbow, sceneNow.bars, sceneNow.background, sceneNow.start])

  Player {
    id: player
    live: root.live && root.connected
    scene: root.scene
    seconds: root.leaving ? 0.25 : root.shown.transitionTime || 1
  }

  readonly property string motionName: Looks.label(effect) + (Motions.MANY.indexOf(effect) >= 0 ? "" : rainbow ? " in rainbow" : hidden ? " in one colour" : "")
  readonly property string peekTitle: !peek ? ""
    : peek.item ? peek.item.name
    : peek.effect !== undefined ? Looks.label(peek.effect)
    : peek.rainbow !== undefined ? (peek.rainbow ? "Rainbow" : resting || effect === "static" ? quotedName : "One colour")
    : peek.style !== undefined ? "Going to “" + (lookId === "sunset" ? "Candy" : "Sunset") + "”"
    : "Music"
  readonly property string peekLine: !peek ? ""
    : peek.effect !== undefined && Motions.TAPPED.indexOf(peek.effect) >= 0 ? "Preview with made-up key presses. It reacts to yours. Click to use it."
    : peek.style === "wave" ? "Preview. A change runs the way the new look does."
    : peek.style !== undefined ? "Preview of how one look turns into the next."
    : "Preview. Click to put it on the keys."
  readonly property string quotedName: lookId === "" ? "Your look" : lookName

  readonly property string title: !connected ? "Keyboard not connected"
    : editing ? "Changing " + quoted
    : previewing ? peekTitle
    : music.on ? "Music"
    : rainbow && effect === "static" ? "Rainbow"
    : rainbow || hidden ? motionName
    : lookId === "" ? "Your look" : lookName
  readonly property string quoted: lookId === "" && !(editing && snapshot && snapshot.lookId !== "") ? "your look" : "“" + (editing && snapshot ? snapshot.lookName : lookName) + "”"
  readonly property string line: error !== "" ? capital(error)
    : !connected ? "Plug in the cable or the 2.4 GHz dongle."
    : editing ? (tool === "fade" ? "Pick a direction, then a colour for each step."
                 : tool === "all" ? "Pick a colour."
                 : tool === "group" ? "Pick a colour, then click a group of keys." : "Pick a colour, then click or drag over keys.")
    : previewing ? peekLine
    : music.on ? "Bars follow the sound. " + capital(quoted) + " comes back when it stops."
    : hidden ? capital(quoted) + " is kept, and shows when this is off."
    : effect === "single-off" ? "Keys go out as you press them."
    : Motions.TAPPED.indexOf(effect) >= 0 ? "Lights up as you press keys."
    : [Looks.followsTheme(look) ? "Changes with the theme" : "Same on every theme",
       effect !== "static" ? Looks.label(effect) : "", lookId === "" ? "not saved" : ""].filter(String).join(" · ")

  // ---- choosing ----

  property var unsaved: null             // the last look of your own that isn't saved, for this session

  property var seen: null                // the status before this one
  property bool discarding: false        // Cancel is on its way to the old look

  // Another look has replaced one that wasn't saved, from here, the bar, a terminal or a key.
  function keepReplaced() {
    var before = seen
    seen = status
    if (!status || !status.lookId || !before || before.lookId) return
    var kept = (status.looks || []).some(function(l) { return Looks.same(l.look, before.look) })
    var undone = editing && Looks.same(status.look, work)
    if (!discarding && !kept && !undone) unsaved = { look: before.look, keys: before.keys }
    discarding = false
  }
  function keepUnsaved() { if (lookId === "" && status) unsaved = { look: look, keys: shown.keys } }

  function pick(item) {
    keepUnsaved()
    deleting = false; renaming = false
    var patterned = !Looks.uniform(item.keys), moves = { rainbow: item.rainbow === true }
    if (item.effect) moves.effect = item.effect
    else if (patterned) moves.effect = "static"
    if (item.speed >= 0) moves.speed = item.speed
    expect(Object.assign(moves, { look: item.look, lookId: item.id, lookName: item.id === "" ? "" : item.name,
                                  keys: item.keys, main: Looks.mainColour(item.look, roles) }))
    taken()
    if (item.id === "") sendLook(item.look)
    else { sweeps = true; run(["look", item.id]) }
  }

  // With an id: this saved or built-in look, without the motion saved with it.
  function sendLook(value, id) { sweeps = false; run(["look", JSON.stringify(value)].concat(id ? [id] : [])) }

  function showLook() {                  // out of the motion or rainbow that covers it
    expect({ rainbow: false, effect: Looks.uniform(shown.keys) ? effect : "static" })
    sendLook(look, lookId)
  }

  function setEffect(name) { expect({ effect: name }); taken(); run(["effect", name, String(shown.speed)]) }
  function setSpeed(n) { expect({ speed: n }); run(["speed", String(n)]) }
  function setRainbow(on) { expect({ rainbow: on }); taken(); run(["rainbow", on ? "on" : "off"]) }
  function setTransition(style) { expect({ transition: style }); run(["transition", style]) }
  function setBrightness(n) {
    n = Math.max(1, Math.min(5, Math.round(n)))
    if (n === shown.brightness) return
    expect({ brightness: n })
    run(["brightness", String(n)])
  }
  function setMusic(on, bars, background) {
    expect({ music: { on: on, bars: bars, background: background, keys: music.keys } })
    taken()
    run(on ? ["music", "start", "--bars", bars, "--background", background] : ["music", "stop"])
  }

  function rename(name) {
    renaming = false
    name = name.trim()
    if (name === "" || name === lookName) return
    expect({ lookName: name })
    run(["rename", lookId, name])
  }
  function remove() {
    var id = lookId
    deleting = false
    expect({ looks: looks.filter(function(l) { return l.id !== id }), lookId: "", lookName: "" })
    run(["delete", id])
  }

  // ---- making your own ----

  property var work: null                // the look being changed
  property var past: []                  // what Undo goes back to
  property var snapshot: null            // what Cancel goes back to
  property bool touched: false

  function edit() {
    snapshot = { lookId: lookId, lookName: lookName, look: look, keys: shown.keys, main: shown.main,
                 effect: effect, speed: shown.speed, rainbow: rainbow }
    work = Looks.copy(look)
    past = []
    touched = false
    discarding = false
    stop = 0
    if (brush === "") {
      var used = Looks.colours(look)
      brush = !Looks.followsTheme(look) ? (used.indexOf("#FFFFFF") < 0 ? "#FFFFFF" : "#FF2D95")
        : used.indexOf("second") < 0 ? "second" : used.indexOf("third") < 0 ? "third" : "#FFFFFF"
    }
    deleting = false; renaming = false
    editing = true
  }

  function change(next, silent) {        // silent: part of a stroke, sent when it ends
    if (Looks.same(next, work)) return
    if (!silent) past = past.concat([work])
    work = next
    if (!silent) sendWork()
  }
  function sendWork() {
    touched = true
    if (effect !== "static") setEffect("static")
    expect({ look: work, lookId: "", lookName: "", keys: Looks.render(work, roles), main: Looks.mainColour(work, roles), rainbow: false })
    sendLook(work)
  }
  function undo() {
    if (past.length === 0) return
    work = past[past.length - 1]
    past = past.slice(0, -1)
    stop = 0
    sendWork()
  }

  function painted(names, value) {
    if (tool === "all") return value === "" ? Looks.withKeys(work, names, "") : { kind: "solid", color: value }
    if (tool === "key") return Looks.withKeys(work, names, value)
    var next = work
    Looks.GROUPS.forEach(function(g) { if (names.indexOf(Looks.namesIn(g)[0]) >= 0) next = Looks.withGroup(next, g, value) })
    return next
  }

  property var beforeBrush: null         // the look when the pointer went down in the colour field

  function withBrush(value) {            // the look with this colour, for tools that apply it at once
    if (tool === "all") return painted(Board.KEYS.map(function(k) { return k.name }), value)
    var stops = Looks.fadeStops(work)
    stops[Math.min(stop, stops.length - 1)] = value
    return Looks.withFade(work, stops, work.kind === "gradient" ? work.direction : "right")
  }

  function previewBrush(value) {
    if (tool !== "fade") brush = value
    if (tool !== "fade" && tool !== "all") return
    if (!beforeBrush) beforeBrush = work
    work = withBrush(value)
  }

  function useBrush(value) {
    if (beforeBrush) { work = beforeBrush; beforeBrush = null }
    if (tool === "fade" && value === "") return
    if (tool !== "fade") brush = value
    if (tool === "fade" || tool === "all") change(withBrush(value))
  }

  function useTool(name) {
    tool = name
    stop = 0
    if ((name === "all" || name === "group") && brush === "") brush = Looks.followsTheme(work) ? "accent" : "#FFFFFF"
  }

  function save(name) {
    if (!touched) sendLook(work)         // save takes the look on the keys
    run(["save", name])
    expect({ lookName: name })
    editing = false
    work = null
    shelf = "looks"
  }

  function cancel() {
    var back = snapshot
    editing = false
    work = null
    if (!touched) return
    discarding = back.lookId !== ""
    expect(back)
    sendLook(back.look, back.lookId)
    if (back.effect !== "static") run(["effect", back.effect, String(back.speed)])
    if (back.rainbow) run(["rainbow", "on"])
  }

  function freeName() {
    var taken = looks.map(function(l) { return Looks.nameKey(l.name) })
    function free(name) { return taken.indexOf(Looks.nameKey(name)) < 0 }
    var from = snapshot && snapshot.lookId !== "" ? snapshot : null
    var saved = from && looks.some(function(l) { return l.id === from.lookId && !l.builtin })
    if (saved) return from.lookName
    var base = from ? from.lookName : "My look", n = from ? 2 : 1
    if (n === 1 && free(base)) return base
    for (n = 2; !free(base + " " + n); n++);
    return base + " " + n
  }

  function done() {                      // out of the editor; the keys keep what was painted
    if (!editing) return
    editing = false
    beforeBrush = null
    work = null
  }

  // Escape: one step back. false when there is nothing left to leave but the panel. It never
  // throws painting away; the Cancel button does that.
  function back() {
    if (editing) done()
    else if (renaming || deleting) { renaming = false; deleting = false }
    else if (shelf !== "looks") shelf = "looks"
    else return false
    return true
  }
  readonly property bool typing: renaming || editing && editor.typing
  function nextShelf(direction) {
    var names = ["looks", "motion", "music"]
    if (!editing) shelf = names[(names.indexOf(shelf) + direction + names.length) % names.length]
  }
  function key(text) {
    if (!connected) return
    if (text === "u" && editing) undo()
    else if (editing) return
    else if (text === "m" && (wired || music.on)) setMusic(!music.on, music.bars, music.background)
    else if (music.on) return
    else if (text === "+" || text === "=") setBrightness(shown.brightness + 1)
    else if (text === "-") setBrightness(shown.brightness - 1)
    else if (text === "e" && plain) edit()
  }
  function moveCursor(dx, dy) { if (!editing && shelf === "looks") gallery.moveCursor(dx, dy) }
  function activateCursor() { if (!editing && shelf === "looks" && connected && !music.on) gallery.activateCursor() }

  Component.onCompleted: {
    if (editing) edit()
    if (music.on) shelf = "music"
  }

  readonly property QtObject tone: QtObject {
    property color foreground: Commons.Color.popups.text
    property color background: Commons.Color.popups.background
  }

  // ---- the page ----

  Column {
    id: page
    width: parent.width
    spacing: Style.space(9)

    Item {
      width: parent.width
      height: Style.space(34)

      Column {
        anchors.left: parent.left
        anchors.right: actions.left
        anchors.rightMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Label {
          visible: !root.renaming
          width: parent.width
          text: root.title
          font.pixelSize: Style.font.heading
          font.bold: true
        }
        TextField {
          visible: root.renaming
          width: Style.space(240)
          foreground: Commons.Color.popups.text
          maximumLength: 40
          verticalPadding: Style.space(2)
          text: root.lookName
          onVisibleChanged: if (visible) { text = root.lookName; forceActiveFocus(); selectAll() }
          onAccepted: root.rename(text)
          Keys.onEscapePressed: root.renaming = false
        }
        Label {
          width: parent.width
          text: root.line
          quiet: root.error === ""
          color: root.error !== "" ? Commons.Color.urgent : Qt.tint(Commons.Color.popups.text, Util.alpha(Commons.Color.popups.background, 0.36))
          font.pixelSize: Style.font.bodySmall
        }
      }

      Row {
        id: actions
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)

        Label {
          visible: root.connected && !root.editing && !root.deleting
          anchors.verticalCenter: parent.verticalCenter
          quiet: true
          font.pixelSize: Style.font.bodySmall
          text: root.wired ? "Cable" : "Wireless" + (root.battery >= 0 ? " " + root.battery + "%" : "")
          rightPadding: Style.space(6)
        }
        Label { visible: root.deleting; anchors.verticalCenter: parent.verticalCenter; text: "Delete it for good?" }
        Button {
          visible: root.deleting
          text: "Delete"; bordered: true; foreground: Commons.Color.urgent
          onClicked: root.remove()
        }
        Button {
          visible: root.deleting
          text: "Keep"; bordered: true; foreground: Commons.Color.popups.text
          onClicked: root.deleting = false
        }
        Button {
          visible: root.own && root.plain && !root.deleting
          iconText: "󰏫"; tooltipText: "Rename"; foreground: Commons.Color.popups.text
          onClicked: root.renaming = !root.renaming
        }
        Button {
          visible: root.own && root.plain && !root.deleting
          iconText: "󰆴"; tooltipText: "Delete"; foreground: Commons.Color.popups.text
          onClicked: root.deleting = true
        }
        Button {
          visible: root.plain && root.lookId === ""
          text: "Save"; bordered: true; foreground: Commons.Color.popups.text
          onClicked: { root.edit(); editor.focusName() }
        }
        Button {
          visible: root.plain && !root.deleting
          text: "Change this look"; bordered: true; foreground: Commons.Color.popups.text
          onClicked: root.edit()
        }
        Button {
          visible: root.connected && !root.editing && !root.music.on && root.hidden
          text: "Back to " + root.quoted.replace(/[<>&]/g, "");    // 4.0's Button reads markup
          bordered: true; foreground: Commons.Color.popups.text
          width: Math.min(implicitWidth, Style.space(240))
          onClicked: root.showLook()
        }
        Button {
          visible: root.connected && root.music.on && root.shelf !== "music"
          text: "Stop the music"; bordered: true; foreground: Commons.Color.popups.text
          onClicked: root.setMusic(false, root.music.bars, root.music.background)
        }
      }
    }

    Keyboard {
      id: keyboard
      width: parent.width
      colors: player.colors
      clickable: root.plain
      onClicked: root.edit()
      screenIcon: !root.connected ? "" : root.music.on ? "󰝚" : root.wired ? "󰕓" : "󰖩"
      screenText: root.connected && !root.wired && !root.music.on && root.battery >= 0 ? root.battery + "%" : ""
      lit: root.connected
      level: root.editing ? 5 : root.shown.brightness || 5
      paintable: root.editing && root.tool !== "fade"
      scope: root.tool === "group" ? "group" : root.tool === "all" ? "all" : "key"
      property var before: null
      onStrokeStarted: before = root.work
      onStroked: function(names) { root.change(root.painted(names, root.brush), true) }
      onStrokeEnded: {
        if (before && !Looks.same(before, root.work)) {
          root.past = root.past.concat([before])
          root.sendWork()
        }
        before = null
      }
    }

    // What there is under the keyboard: three tabs, or the tools while you paint.
    Item {
      width: parent.width
      height: Style.space(28)
      enabled: root.connected
      opacity: enabled ? 1 : 0.45

      Row {
        visible: !root.editing
        height: parent.height
        spacing: Style.space(6)
        Tab { text: "Looks"; name: "looks" }
        Tab { text: "Motion"; badge: root.music.on ? "" : root.effect !== "static" ? Looks.label(root.effect) : root.rainbow ? "Rainbow" : ""; name: "motion" }
        Tab { text: "Music"; badge: root.music.on ? "On" : ""; name: "music" }
      }

      Row {
        visible: !root.editing
        anchors.right: parent.right
        height: parent.height
        spacing: Style.space(6)
        enabled: !root.music.on
        opacity: !root.music.on ? 1 : 0.45
        Label { anchors.verticalCenter: parent.verticalCenter; text: "󰃠"; font.pixelSize: Style.font.icon; quiet: true }
        PanelSlider {
          anchors.verticalCenter: parent.verticalCenter
          width: Style.space(130)
          bar: root.tone
          minimum: 1; maximum: 5; step: 1; integer: true; tickCount: 5
          value: root.shown.brightness || 5
          onReleased: function(v) { root.setBrightness(v) }
        }
      }

      ButtonGroup {
        visible: root.editing
        anchors.verticalCenter: parent.verticalCenter
        foreground: Commons.Color.popups.text
        options: [{ value: "key", label: "Single keys" }, { value: "group", label: "Groups" },
                  { value: "all", label: "Whole keyboard" }, { value: "fade", label: "Fade" }]
        value: root.tool
        onChanged: function(v) { root.useTool(v) }
      }
      Button {
        visible: root.editing
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        text: "Undo"; iconText: "󰕌"; iconSize: Style.font.body; bordered: true; width: Math.round(implicitWidth)
        enabled: root.past.length > 0
        opacity: enabled ? 1 : 0.45
        foreground: Commons.Color.popups.text
        onClicked: root.undo()
      }
    }

    Item {
      width: parent.width
      height: Style.space(274)
      enabled: root.connected
      opacity: enabled ? 1 : 0.45
      HoverHandler { onHoveredChanged: if (!hovered && root.aim) root.lookAt(null, false) }

      Gallery {
        id: gallery
        anchors.fill: parent
        anchors.margins: -edge
        visible: !root.editing && root.shelf === "looks"
        enabled: !root.music.on
        opacity: !root.music.on ? 1 : 0.45
        looks: root.looks
        roles: root.roles
        themeName: root.theme.name
        currentId: root.lookId
        hidden: root.hidden
        unsaved: root.lookId === "" && root.status ? { look: root.look, keys: root.shown.keys } : root.unsaved
        onPicked: function(item) { root.pick(item) }
        onLooked: function(item, on) { root.lookAt({ item: item }, on) }
        onMakeOwn: root.edit()
      }
      MotionShelf {
        width: parent.width
        visible: !root.editing && root.shelf === "motion"
        enabled: !root.music.on
        opacity: !root.music.on ? 1 : 0.45
        effects: root.shown.choices ? root.shown.choices.effects : []
        effect: root.effect
        speed: root.shown.speed === undefined ? 3 : root.shown.speed
        rainbow: root.rainbow
        transition: root.shown.transition || "none"
        wired: root.wired
        lookName: root.lookName
        lookKeys: root.shown.keys || []
        mainColour: root.shown.main || "#000000"
        tone: root.tone
        onEffectPicked: function(name) { root.setEffect(name) }
        onSpeedPicked: function(n) { root.setSpeed(n) }
        onRainbowPicked: function(on) { root.setRainbow(on) }
        onLooked: function(what, on) { root.lookAt(what, on) }
        onTransitionPicked: function(style) { root.setTransition(style) }
      }
      MusicShelf {
        width: parent.width
        visible: !root.editing && root.shelf === "music"
        on: root.music.on
        wired: root.wired
        bars: root.music.bars
        background: root.music.background
        barChoices: root.shown.choices ? root.shown.choices.bars : []
        backgroundChoices: root.shown.choices ? root.shown.choices.backgrounds : []
        mainColour: root.shown.main || "#000000"
        onToggled: root.setMusic(!root.music.on, root.music.bars, root.music.background)
        onPicked: function(bars, background) { root.setMusic(true, bars, background) }
        onLooked: function(what, on) { root.lookAt(what, on) }
      }
      Editor {
        id: editor
        width: parent.width
        height: parent.height
        visible: root.editing
        look: root.work
        roles: root.roles
        themeName: root.theme.name
        tool: root.tool
        brush: root.brush
        stop: root.stop
        suggestedName: root.editing ? root.freeName() : ""
        savedNames: root.looks.filter(function(l) { return !l.builtin }).map(function(l) { return l.name })
        onBrushPicked: function(value) { root.useBrush(value) }
        onBrushPreviewed: function(value) { root.previewBrush(value) }
        onGroupPicked: function(group) { root.change(Looks.withGroup(root.work, group, root.brush)) }
        onStopPicked: function(i) { root.stop = i }
        onFadePicked: function(stops, direction) { root.change(Looks.withFade(root.work, stops, direction)) }
        onCleared: root.change(Looks.withKeys(root.work, Board.KEYS.map(function(k) { return k.name }), ""))
        onSaved: function(name) { root.save(name) }
        onCancelled: root.cancel()
      }
    }
  }

  // the header's own buttons belong to a look that is really on the keys
  readonly property bool plain: connected && !editing && !music.on && !hidden

  // One of the three tabs: a button of its own, all of it lit under the pointer. The badge says
  // what is running now, and is there only while something is.
  component Tab: BorderSurface {
    id: tab
    property string text: ""
    property string badge: ""
    property string name: ""
    readonly property bool current: root.shelf === name
    readonly property bool hot: tabMouse.containsMouse
    height: parent.height
    width: words.implicitWidth + 2 * Style.space(12)
    radius: Style.cornerRadius
    color: tabMouse.pressed ? Style.pressedFillFor(Commons.Color.popups.text, Commons.Color.accent)
      : hot ? Style.hoverFillFor(Commons.Color.popups.text, Commons.Color.accent)
      : current ? Style.selectedFillFor(Commons.Color.popups.text, Commons.Color.accent) : "transparent"
    borderSpec: Border.controlSpec(hot ? "hover-cursor" : "normal", Commons.Color.popups.text, Commons.Color.accent)
    Row {
      id: words
      anchors.centerIn: parent
      spacing: Style.space(8)
      Label { text: tab.text; font.bold: tab.current; quiet: !tab.current && !tab.hot; anchors.verticalCenter: parent.verticalCenter }
      Rectangle {
        visible: tab.badge !== ""
        anchors.verticalCenter: parent.verticalCenter
        width: badgeText.implicitWidth + Style.space(10)
        height: Style.space(17)
        radius: Style.cornerRadius > 0 ? height / 2 : 0
        color: Commons.Color.popups.text
        Label { id: badgeText; anchors.centerIn: parent; text: tab.badge; color: Commons.Color.popups.background; font.pixelSize: Style.font.caption; font.bold: true }
      }
    }
    MouseArea {
      id: tabMouse
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: root.shelf = tab.name
    }
  }
}
