import QtQuick
import qs.Commons
import "Looks.js" as Looks
import "Motions.js" as Motions

// Turns what the keys show (`scene`) into the 80 colours of this moment (`colors`): a look, on
// its way in from the one before; a motion; or the music bars. It runs only while something
// moves and the panel is open.
Item {
  id: root

  // {keys, look, style, start}                       a still look; style: how it comes on, start:
  //                                                  the colours it comes from if not these
  // {motion, speed, colour, rainbow}
  // {bars, background, colour}                       an example, not the sound that plays
  property var scene: ({ keys: [] })
  property bool live: false              // the panel is open
  property real seconds: 1               // how long a transition takes
  readonly property bool calm: Style.reduceMotion === true

  property var colors: []
  readonly property bool running: clock.running
  readonly property bool moving: scene.motion !== undefined || scene.bars !== undefined

  property string was: ""
  property bool rested: false            // the scene before was a still look: only those sweep
  property var from: null                // where the transition started, null for none
  property var starts: null
  property real began: 0
  property real now: 0

  onSceneChanged: {
    var text = JSON.stringify(scene)
    if (text === was) return
    was = text
    from = null
    var old = scene.start || colors, still = rested || !!scene.start
    rested = !!scene.keys
    if (still && live && !calm && scene.keys && scene.style && scene.style !== "none" && old.length === 80
        && scene.keys.length === 80 && Looks.differing(old, scene.keys) > Looks.FEW) {
      from = old
      starts = Looks.delays(scene.style, scene.look)
    }
    began = Date.now()
    now = 0
    draw()
  }
  onLiveChanged: { from = null; draw() }

  function draw() {
    if (scene.motion !== undefined) colors = Motions.frame(scene.motion, calm ? 1.3 : now, scene.speed, scene.colour, scene.rainbow)
    else if (scene.bars !== undefined) colors = Looks.bars(scene.bars, scene.background, scene.colour, calm ? null : Looks.madeUp(now), now)
    else if (from && now < seconds) colors = Looks.between(from, scene.keys, starts, now / seconds)
    else { from = null; colors = scene.keys || [] }
  }

  Timer {
    id: clock
    interval: 50                         // as often as the keyboard gets frames
    repeat: true
    running: root.live && !root.calm && (root.moving || root.from !== null)
    onTriggered: { root.now = (Date.now() - root.began) / 1000; root.draw() }
  }
}
