import QtQuick
import QtTest
import "../ui"
import "../ui/Looks.js" as Looks
import "../ui/Keys.js" as Keys

// Real mouse events on the panel, with the commands it sends written down, and the panel's own
// look engine against samples from theme/looks.py. Run by tests/test_panel.py.
Item {
  id: t
  implicitWidth: 640; implicitHeight: panel.implicitHeight + log.implicitHeight + 10
  property var sent: []
  property var out: []
  property bool finished: false
  property var fixtures: ({})
  LooksPanel { id: panel; width: 640; height: implicitHeight; status: Looks.copy(t.fixtures.zones); onRun: function(a) { t.sent = t.sent.concat([a]) } }
  Text { id: log; y: panel.height + 10; color: "white"; font.pixelSize: 9; width: 640; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
  TestEvent { id: ev }
  TestResult { id: clock }
  function settle() { clock.wait(30) }    // rows place their items on the next frame

  function walk(item, test) {
    if (!item || !item.visible) return null
    for (var i = item.children.length - 1; i >= 0; i--) { var r = walk(item.children[i], test); if (r) return r }
    return test(item) ? item : null
  }
  function named(text) { return walk(panel, function(i) { return i.text === text || i.name === text }) }
  function click(item) { if (!item) { out.push("NOT FOUND"); return } ev.mouseClick(item, item.width / 2, item.height / 2, Qt.LeftButton, Qt.NoModifier, 0); settle() }
  function key(name) { var k = Keys.KEYS.find(function(k) { return k.name === name }), b = board(); return { x: b.pad + (k.x + k.w / 2) * b.unit, y: b.pad + (4 + k.y + k.h / 2) * b.unit } }
  function board() { return walk(panel, function(i) { return i.nameAt !== undefined }) }
  function drag(a, b) {
    var k = board(), p = key(a), q = key(b)
    ev.mousePress(k, p.x, p.y, Qt.LeftButton, Qt.NoModifier, 0)
    ev.mouseMove(k, q.x, q.y, 0, Qt.LeftButton, Qt.NoModifier)       // one jump, as a fast hand does
    ev.mouseRelease(k, q.x, q.y, Qt.LeftButton, Qt.NoModifier, 0)
  }
  function check(name, ok, more) { out.push((ok ? "ok   " : "FAIL ") + name + (ok ? "" : "  " + JSON.stringify(more))) }
  function reset(fx) { panel.ahead = {}; panel.editing = false; panel.unsaved = null; panel.seen = null; panel.discarding = false; panel.shelf = "looks"; panel.tool = "key"; panel.brush = ""; panel.status = Looks.copy(t.fixtures[fx]); sent = []; settle() }
  function same(args, id) { return args.length === 3 && args[0] === "look" && args[2] === id && Looks.same(JSON.parse(args[1]), t.fixtures.zones.looks.find(function(l) { return l.id === id }).look) }
  function answer(id, change) {          // the helper's status once this look is on the keys
    var s = Looks.copy(panel.status), l = s.looks.find(function(l) { return l.id === id })
    panel.status = Object.assign(s, { lookId: id, lookName: l.name, look: l.look, keys: l.keys, effect: l.effect || "static", rainbow: l.rainbow }, change || {}); settle()
  }
  function stroke() { panel.status = Object.assign(Looks.copy(panel.status), { lookId: "", lookName: "", look: panel.work, keys: Looks.render(panel.work, panel.roles) }); settle() }
  function is(want) { return JSON.stringify(sent) === JSON.stringify(want) }

  function off(a, b) {
    var x = Looks.rgb(a), y = Looks.rgb(b)
    return Math.max(Math.abs(x[0] - y[0]), Math.abs(x[1] - y[1]), Math.abs(x[2] - y[2]))
  }
  function worst(a, b) { return Math.max.apply(null, a.map(function(c, i) { return off(c, b[i]) })) }
  function at(item) { if (!item) { out.push("NOT FOUND"); return } ev.mouseMove(item, item.width / 2, item.height / 2, 0, Qt.NoButton, Qt.NoModifier) }
  function off_() { ev.mouseMove(panel, 300, 40, 0, Qt.NoButton, Qt.NoModifier) }
  function until(test, ms) { for (var n = 0; n < ms && !test(); n += 20) clock.wait(20); return test() }
  function drawn(keys) { return worst(board().colors, keys) <= 1 }
  function look(id) { return panel.looks.find(function(l) { return l.id === id }) }

  function previews() {
    reset("zones"); off_(); clock.wait(200)
    at(named("Sunset"))
    check("pointing at a look previews it", until(function() { return panel.previewing }, 600) && panel.title === "Sunset" && panel.lookId === "layers", [panel.title, panel.lookId])
    clock.wait(450)
    var half = board().colors, sunset = look("sunset").keys, layers = t.fixtures.zones.keys
    check("from the top down", off(half[0], sunset[0]) <= 1 && off(half[69], layers[69]) <= 1, [half[0], sunset[0], half[69], layers[69]])
    check("and all of it", until(function() { return drawn(sunset) }, 1500), board().colors[69])
    check("without sending anything", sent.length === 0, sent)
    off_()
    check("moving away brings the look back", until(function() { return !panel.previewing && drawn(layers) }, 1200) && panel.title === "Layers", panel.title)
    at(named("Sunset")); clock.wait(40); off_(); clock.wait(300)
    check("passing over one shows nothing", drawn(layers) && !panel.previewing, panel.title)
    at(named("Sunset")); until(function() { return drawn(sunset) }, 2000); click(named("Sunset"))
    check("a click after the preview sends it once, without starting over", is([["look", "sunset"]]) && drawn(sunset) && !panel.previewing, sent)
    off_(); clock.wait(400)
    check("and it stays", drawn(sunset) && panel.title === "Sunset", panel.title)

    answer("ocean")
    reset("zones"); at(named("Sunset")); until(function() { return panel.previewing }, 600); click(named("Sunset")); answer("sunset"); answer("ocean")
    check("a change from elsewhere shows, though the pointer is still there", until(function() { return drawn(look("ocean").keys) }, 1500) && panel.title === "Ocean", panel.title)
    off_(); clock.wait(200)

    reset("zones"); panel.moveCursor(1, 0); panel.moveCursor(1, 0)
    check("the keyboard's cursor previews too", until(function() { return panel.previewing }, 600) && panel.title === "Two-tone" && sent.length === 0, [panel.title, sent])
    reset("zones"); click(named("motion")); at(named("Rolling"))
    until(function() { return panel.previewing }, 600)
    var a = board().colors; clock.wait(200); var b = board().colors
    check("a motion moves under the pointer", panel.title === "Rolling" && worst(a, b) > 20 && sent.length === 0, [panel.title, worst(a, b), sent])
    at(named("Ripples")); clock.wait(300)
    check("one that waits for a press says so", panel.title === "Ripples" && panel.line.indexOf("made-up") > 0, panel.line)
    off_(); until(function() { return !panel.previewing }, 600); clock.wait(400); a = board().colors; clock.wait(200)
    check("then the drawing rests", worst(a, board().colors) === 0 && !player().running, worst(a, board().colors))
    reset("breath"); a = board().colors; clock.wait(900)
    check("the motion on the keys runs in the drawing", worst(a, board().colors) > 5, worst(a, board().colors))
    panel.live = false; clock.wait(60); a = board().colors; clock.wait(200)
    check("but not in a closed panel", worst(a, board().colors) === 0 && !player().running, player().running)
    panel.live = true
    reset("wireless"); at(named("Sunset")); until(function() { return panel.previewing }, 600); clock.wait(30)
    check("over the dongle a look comes at once", drawn(look("sunset").keys), board().colors[79])
    reset("zones"); at(named("Sunset")); clock.wait(20); panel.edit(); clock.wait(300)
    check("no preview while painting", !panel.previewing && drawn(layers), panel.title)

    reset("zones"); click(named("music")); at(named("Level")); until(function() { return panel.previewing }, 600)
    a = board().colors; clock.wait(300)
    check("the bars move", panel.title === "Music" && worst(a, board().colors) > 50 && sent.length === 0, sent)
    off_(); clock.wait(300)
    click(named("Music on the keys"))
    check("the whole music row is the switch", is([["music", "start", "--bars", "rainbow", "--background", "off"]]), sent)
    reset("music"); clock.wait(30)
    check("a tab says what runs", !!named("On"), "")
    off_(); at(named("Music on the keys")); clock.wait(250); click(named("Music on the keys")); clock.wait(350)
    check("stopping the music stops the drawn bars", is([["music", "stop"]]) && !panel.previewing && drawn(panel.shown.keys), [sent, panel.title])
    reset("zones")
    check("and nothing when nothing does", !named("On") && !named("off") && !named("still"), "")
  }
  function player() { return walk({ visible: true, children: panel.children }, function(i) { return i.scene !== undefined && i.seconds !== undefined }) }

  function engine() {
    var bad = []
    var z = fixtures.zones
    ;[["wave", 0.3], ["wave", 0.7], ["fade", 0.4], ["explode", 0.5]].forEach(function(w, n) {
      var d = worst(Looks.between(z.looks[0].keys, z.looks[7].keys, Looks.delays(w[0], z.looks[7].look), w[1]), z.between[n])
      if (d > 2) bad.push(w.join() + " " + d)
    })
    for (var g in fixtures) fixtures[g].looks.forEach(function(l) {
      if (Looks.sweep(l.look).some(function(v, i) { return Math.abs(v - fixtures[g].sweeps[l.id][i]) > 1e-6 })) bad.push(g + "/" + l.id + " sweep")
    })
    check("the same transitions as aula_f75/transition.py", bad.length === 0, bad)
    bad = []
    for (var f in fixtures) {
      var s = fixtures[f]
      s.looks.concat([s]).forEach(function(l) {
        if (worst(Looks.render(l.look, s.theme.roles), l.keys) > 1 || Looks.followsTheme(l.look) !== l.followsTheme) bad.push(f + "/" + (l.id || "current"))
      })
      if (Looks.mainColour(s.look, s.theme.roles) !== s.main) bad.push(f + " main")
      if (worst(Looks.bars(s.music.bars, s.music.background, s.main), s.music.keys) > 1) bad.push(f + " bars")
    }
    check("the same colours as theme/looks.py", bad.length === 0, bad)
  }

  Timer {
    interval: 200; running: true
    onTriggered: {
      click(named("Sunset"))
      check("pick a look", is([["look", "sunset"]]) && panel.title === "Sunset", sent)
      panel.error = "keyboard busy"
      check("an error takes it back", panel.title === "Layers" && panel.line === "Keyboard busy", [panel.title, panel.line])
      panel.error = ""

      reset("zones"); click(named("Change this look"))
      check("edit opens", panel.editing && panel.brush === "#FFFFFF", panel.brush)
      drag("q", "p")
      var look = sent.length ? JSON.parse(sent[0][1]) : {}
      check("drag paints q to p, sent once", sent.length === 1 && Object.keys(look.keys).join("") === "qwertyuiop", sent)
      click(named("Undo"))
      check("undo", sent.length === 2 && !JSON.parse(sent[1][1]).keys, sent)
      click(named("Groups")); var p = key("g"); ev.mouseClick(board(), p.x, p.y, Qt.LeftButton, Qt.NoModifier, 0)
      check("click a group", sent.length === 3 && JSON.parse(sent[2][1]).zones.letters === "#FFFFFF", sent)
      click(named("F keys"))
      check("group by its button", sent.length === 4 && JSON.parse(sent[3][1]).zones["function"] === "#FFFFFF", sent)
      click(named("Fade")); click(named("Down"))
      check("fade", sent.length === 5 && JSON.parse(sent[4][1]).kind === "gradient" && JSON.parse(sent[4][1]).direction === "down", sent)
      click(named("Add"))
      check("add a step", JSON.parse(sent[sent.length - 1][1]).stops.length === 4 || JSON.parse(sent[sent.length - 1][1]).stops.length === 3, sent[sent.length - 1])
      check("the new step is in hand", panel.stop === JSON.parse(sent[sent.length - 1][1]).stops.length - 1, panel.stop)
      click(named("Remove"))
      click(named("Whole keyboard")); sent = []
      var red = walk(panel, function(i) { return i.value === "#FF2020" }); click(red)
      check("whole keyboard", is([["look", '{"kind":"solid","color":"#FF2020"}']]), sent)
      click(named("Save to yours"))
      check("save after the look", JSON.stringify(sent[sent.length - 1]) === '["save","Layers 2"]' && !panel.editing, sent)

      reset("zones"); click(named("Change this look")); click(named("Cancel"))
      check("cancel untouched sends nothing", sent.length === 0, sent)
      reset("breath"); panel.edit(); drag("a", "d")
      check("painting stops the motion first", sent.length === 2 && sent[0].join() === "effect,static,2", sent)
      click(named("Cancel"))
      check("cancel brings look and motion back", sent.length === 4 && same(sent[2], "sunset") && sent[3].join() === "effect,breath,2" && panel.title === "Breath in one colour", sent)
      click(named("Back to “Sunset”"))
      check("back to the look", same(sent[sent.length - 1], "sunset") && panel.title === "Sunset", [sent, panel.title])

      reset("painted"); click(named("Ocean"))
      check("unsaved stays in the gallery", !!named("Not saved") && panel.lookId === "ocean", panel.lookId)
      sent = []; click(named("Not saved"))
      check("and comes back", sent.length === 1 && Looks.same(JSON.parse(sent[0][1]), t.fixtures.painted.look), sent)

      reset("zones"); click(named("Late night"))
      check("saved look brings its motion", panel.effect === "breath" && panel.shown.speed === 1 && panel.hidden, panel.effect)
      reset("zones"); click(named("My desk")); click(walk(panel, function(i) { return i.tooltipText === "Delete" }))
      check("delete asks first", panel.deleting && sent.length === 1, sent)
      click(named("Delete"))
      check("delete", sent.length === 2 && sent[1].join() === "delete,my-desk" && !!named("Not saved"), sent)

      reset("zones"); click(named("motion")); click(named("Falling"))
      check("motion", is([["effect", "falling", "3"]]) && panel.title === "Falling in one colour", [sent, panel.title])
      click(named("Rainbow"))
      check("rainbow", sent.length === 2 && sent[1].join() === "rainbow,on", sent)
      var s = walk(panel, function(i) { return i.maximum === 5 && i.minimum === 1 })
      sent = []
      ev.mousePress(s, s.width * 0.9, 10, Qt.LeftButton, Qt.NoModifier, 0)
      ev.mouseMove(s, 12, 10, 0, Qt.LeftButton, Qt.NoModifier); ev.mouseRelease(s, 12, 10, Qt.LeftButton, Qt.NoModifier, 0)
      check("brightness once, on release", is([["brightness", "1"]]) && Math.round(s.value) === 1, [sent, s.value])

      reset("zones"); click(named("music")); click(named("Level"))
      check("music", is([["music", "start", "--bars", "green-yellow-red", "--background", "off"]]) && panel.title === "Music", sent)
      click(named("looks")); sent = []; click(named("Ocean"))
      check("looks are locked by music", sent.length === 0, sent)
      reset("offline"); click(named("Ocean"))
      check("offline is inert", sent.length === 0, sent)

      reset("zones"); panel.busy = "x"; click(named("Sunset")); click(named("Ocean"))
      panel.status = Object.assign(Looks.copy(t.fixtures.zones), { lookId: "sunset" })
      check("a late answer doesn't undo a newer click", panel.lookId === "ocean", panel.lookId)
      panel.busy = ""
      reset("zones"); panel.edit(); drag("a", "d"); sent = []
      check("Escape keeps the painting", panel.back() && !panel.editing && sent.length === 0 && panel.title === "Your look", [sent, panel.title])
      reset("zones"); var g = key("g"); ev.mouseClick(board(), g.x, g.y, Qt.LeftButton, Qt.NoModifier, 0)
      check("a click on the keyboard starts editing", panel.editing && sent.length === 0, sent)
      click(named("Whole keyboard")); sent = []
      var f = walk(panel, function(i) { return i.moved !== undefined && i.released !== undefined && i.marked !== undefined })
      ev.mousePress(f, 5, f.height - 4, Qt.LeftButton, Qt.NoModifier, 0)
      ev.mouseMove(f, f.width / 3, f.height - 1, 0, Qt.LeftButton, Qt.NoModifier)
      check("the colour field shows before it sends", sent.length === 0 && panel.keysNow[0] !== panel.shown.keys[0], [sent, panel.keysNow[0]])
      ev.mouseRelease(f, f.width / 3, f.height - 1, Qt.LeftButton, Qt.NoModifier, 0)
      check("and sends once", sent.length === 1 && JSON.parse(sent[0][1]).kind === "solid", sent)
      click(named("Undo")); check("one undo takes it all back", Looks.same(panel.work, t.fixtures.zones.look), panel.work)
      reset("zones"); panel.key("-"); panel.key("m")
      check("keyboard shortcuts", sent[0].join() === "brightness,3" && sent[1].join() === "music,start,--bars,rainbow,--background,off", sent)

      reset("zones"); answer("night"); panel.showLook()
      check("back to a saved look, not its motion", sent.length === 1 && same(sent[0], "night") && panel.effect === "static", sent)
      reset("zones"); answer("night", { effect: "static" }); panel.edit(); drag("a", "d"); sent = []; click(named("Cancel"))
      check("cancel leaves a motion that was off off", sent.length === 1 && same(sent[0], "night"), sent)
      reset("zones"); answer("my-desk"); click(walk(panel, function(i) { return i.tooltipText === "Delete" })); answer("night", { effect: "static" })
      check("a question about a look goes with it", !panel.deleting && !named("Delete it for good?"), panel.deleting)
      answer("my-desk"); panel.renaming = true; answer("sunset")
      check("and so does its new name", !panel.renaming, panel.renaming)
      reset("painted"); answer("ocean")
      check("a painting replaced from elsewhere is kept", !!panel.unsaved && Looks.same(panel.unsaved.look, t.fixtures.painted.look), panel.unsaved)
      panel.edit(); drag("a", "d"); var b = panel.work; stroke()
      panel.save("Other")
      var after = Looks.copy(panel.status)
      after.looks.push({ id: "other", name: "Other", builtin: false, look: b, keys: panel.status.keys, effect: "static", speed: 3, rainbow: false })
      panel.status = after; answer("other")
      check("saving another keeps it too", !!panel.unsaved && Looks.same(panel.unsaved.look, t.fixtures.painted.look), panel.unsaved)
      reset("painted"); answer("ocean"); panel.edit(); drag("a", "d"); stroke(); panel.undo(); answer("ocean")
      check("undoing a stroke keeps it too", !!panel.unsaved && Looks.same(panel.unsaved.look, t.fixtures.painted.look), panel.unsaved)
      reset("zones"); panel.edit(); drag("a", "d"); click(named("Cancel")); answer("layers")
      panel.edit(); drag("a", "d"); stroke(); var c = panel.work; panel.done(); answer("ocean")
      check("a quick Cancel doesn't drop the next painting", !!panel.unsaved && Looks.same(panel.unsaved.look, c), panel.unsaved)
      reset("zones"); panel.edit(); drag("a", "d"); stroke()
      click(named("Cancel")); answer("layers")
      check("but not one that was cancelled", panel.unsaved === null, panel.unsaved)
      reset("zones"); panel.edit(); drag("a", "d"); panel.status = Looks.copy(t.fixtures.music); settle()
      check("music closes the editor", !panel.editing && panel.shelf === "music", panel.shelf)

      reset("zones"); panel.edit(); settle()
      var name = walk(panel, function(i) { return i.maximumLength === 40 })
      name.text = " my  DESK "
      check("a name in other letters is the same name", !!named("Replace that look"), name.text)
      name.forceActiveFocus(); settle(); var was = panel.typing
      ev.keyClick(Qt.Key_Escape, Qt.NoModifier, 0)
      check("Escape leaves the name field", was && !panel.typing && panel.editing, [was, panel.typing])
      panel.back(); answer("my-desk"); panel.renaming = true; settle(); was = panel.typing
      ev.keyClick(Qt.Key_Escape, Qt.NoModifier, 0)
      check("Escape stops renaming", was && !panel.typing, [was, panel.typing])
      previews()
      engine()
      log.text = out.join("\n")
      out.forEach(function(line) { console.log("PANEL_TEST " + line) })
      console.log("PANEL_TEST done")
      finished = true
    }
  }
}
