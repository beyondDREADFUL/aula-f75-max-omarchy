.pragma library
.import "Keys.js" as Keys
.import "Looks.js" as Looks

// What the keyboard's own motions look like, for the drawing. All of it is measured: the live
// light table was read back over the cable while each motion ran (docs/HANDBOOK.md §4.5), so
// the numbers are the firmware's, not a guess. Lists follow Keys.KEYS; times are in seconds at
// speed 0, and PACE is what each speed multiplies them by.
var PACE = [1, 0.862, 0.724, 0.58, 0.437, 0.293]
var FALL = 2.57                          // light a trail loses per second, at every speed
// The numbers are how much light an LED gives, and half the light still looks well lit. A screen
// darkens much sooner, so without this every fade looks cut short and the motion too fast.
var EYE = 1 / 2.2
var GAMMA = 1.8 * EYE                    // a hue turns through its channels on the curve 1.8

// A wave: the whole board dims and brightens, each key this much of a cycle (in %) later.
var WAVES = {
  scrolling: [50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 67, 67, 67, 67, 67, 67, 67, 67, 67, 67,
    67, 67, 67, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 83, 100, 100, 100, 100, 100, 100, 100, 100,
    100, 100, 100, 100, 83, 117, 117, 117, 117, 117, 117, 117, 117, 117, 117, 117, 117, 100, 125, 125, 125,
    125, 125, 125, 125, 125, 117, 125, 67, 83, 67, 117, 100],
  outward: [117, 100, 92, 83, 75, 67, 67, 67, 75, 83, 92, 100, 108, 108, 108, 100, 92, 83, 75, 67, 58, 58,
    67, 75, 83, 92, 108, 100, 92, 83, 75, 67, 58, 50, 58, 67, 75, 83, 92, 108, 100, 92, 83, 75, 67, 58, 58,
    67, 75, 83, 92, 100, 108, 100, 92, 83, 75, 67, 67, 67, 75, 83, 92, 100, 100, 117, 108, 100, 75, 92, 100,
    108, 108, 108, 117, 100, 117, 117, 117, 117],
  rolling: [58, 65, 70, 77, 82, 88, 93, 100, 105, 110, 115, 120, 125, 53, 58, 65, 70, 77, 82, 88, 93, 100,
    105, 110, 115, 120, 53, 58, 65, 70, 77, 82, 88, 93, 100, 105, 110, 115, 120, 53, 58, 65, 70, 77, 82, 88,
    93, 100, 105, 110, 115, 125, 47, 58, 65, 70, 77, 82, 88, 93, 100, 105, 110, 125, 125, 47, 53, 58, 82,
    115, 110, 125, 130, 130, 135, 125, 137, 137, 137, 137],
  rotating: [47, 47, 27, 25, 23, 18, 15, 13, 10, 8, 7, 3, 2, 52, 52, 52, 27, 25, 23, 20, 18, 15, 13, 10, 8,
    7, 53, 53, 53, 27, 25, 23, 20, 18, 15, 13, 10, 8, 7, 55, 55, 62, 65, 68, 70, 72, 73, 77, 80, 82, 82, 2,
    58, 58, 63, 65, 68, 70, 72, 73, 77, 78, 82, 87, 87, 60, 60, 60, 70, 82, 82, 90, 90, 92, 90, 5, -8, -2,
    97, 95]
}
// Under the rainbow a wave keeps full light, and its hue runs along the same way; round the
// middle (rotating) it has steps of its own.
var TURN = { scrolling: 6.1, outward: 4.9, rolling: 4.9, rotating: 4.9 }
var ROUND = [0, 0, 0, 99, 97, 91, 89, 86, 83, 81, 78, 75, 72, 3, 3, 3, 0, 99, 97, 94, 91, 89, 86, 83, 81, 78, 6,
  6, 6, 0, 98, 97, 94, 91, 89, 86, 83, 81, 78, 9, 9, 19, 22, 25, 28, 31, 34, 38, 41, 44, 47, 72, 12,
  12, 19, 22, 25, 28, 31, 34, 37, 41, 44, 53, 53, 16, 16, 16, 28, 44, 47, 56, 56, 59, 56, 75, 59, 69,
  66, 62]
var CYCLE = { scrolling: 2.98, outward: 2.98, rolling: 2.4, rotating: 2.4 }
var DIP = [1, 0.8, 0.61, 0.43, 0.29, 0.17, 0.1]     // from the crest to half a cycle later

// A trail: a key is lit at its step of the cycle and fades from there.
var TRAILS = {
  tilt: [0, 1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5, 0, 4, 5, 0, 1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 3, 4, 5, 0, 1, 2, 3,
    4, 5, 0, 1, 2, 3, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5, 0, 1, 4, 0, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5, 2, 3, 5, 0, 1,
    5, 5, 4, 1, 2, 3, 3, 5, 0, 1, 4, 5],
  falling: [0, 3, 5, 1, 6, 3, 1, 5, 0, 4, 2, 5, 3, 3, 1, 4, 6, 2, 0, 4, 2, 6, 1, 5, 3, 6, 4, 2, 5, 0, 3, 1,
    5, 3, 0, 2, 6, 4, 0, 5, 3, 6, 1, 4, 2, 6, 4, 1, 3, 0, 5, 5, 1, 4, 0, 2, 5, 3, 0, 5, 2, 4, 1, 0, 6, 2, 0,
    5, 4, 0, 2, 1, 6, 5, 2, 4, 6, 5, 1, 0],
  shuttle: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 16, 0, 1,
    2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 12, 15, 0, 1, 2, 3, 4, 5, 6, 7,
    8, 9, 12, 0, 14, 13, 12, 8, 2, 3, 0, 16, 13, 15, 0, 14, 15, 14, 15],
  flowing: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25,
    28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 41,
    58, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 56, 73, 74, 75, 76, 78, 79, 80, 81, 71, 82, 26, 42, 27,
    72, 57],
  // twice in a cycle, at the steps in base 36
  pulsating: ("35 24 13 02 1d 0c bd ac bd 0c 1d 02 13 37 26 15 04 3d 2c 1b 0a 9d 0a 1b 2c 3d 28 17 "
    + "06 5d 4c 3b 2a 19 08 19 2a 3b 4c 19 08 7d 6c 5b 4a 39 28 17 28 39 4a 5d 1b 9d 8c 7b "
    + "6a 59 48 37 26 37 48 7b 6c 0c bd ac 68 68 57 8a 9b 8c ac 04 17 26 9d 08")
    .split(" ").map(function(s) { return s.split("").map(function(c) { return parseInt(c, 36) }) })
}
var STEPS = { tilt: 6, falling: 7, shuttle: 17, flowing: 83, pulsating: 14 }
var STEP = { tilt: 0.1912, falling: 0.2231, shuttle: 0.1114, flowing: 0.0635, pulsating: 0.1277 }

var HUES = [0, 5, 4, 3, 2, 1, 0, 5, 4, 3, 2, 1, 0, 3, 2, 1, 0, 5, 4, 3, 2, 1, 0, 5, 4, 3, 0, 5, 4, 3, 2, 1, 0, 5, 4,
  3, 2, 1, 0, 3, 2, 1, 0, 5, 4, 3, 2, 1, 0, 5, 4, 5, 0, 4, 3, 2, 1, 0, 5, 4, 3, 2, 1, 0, 2, 3, 2, 1, 3, 4,
  5, 3, 2, 5, 1, 2, 4, 1, 4, 1]      // colourful: sixths of the wheel

// Motions that show every colour whatever the look, and those that wait for a key press.
var MANY = ["colourful", "spectrum"]
var TAPPED = ["single-on", "single-off", "explode", "launch", "ripples"]

function mod(a, n) { return ((a % n) + n) % n }

// The same number in 0..1 for the same pair, so a frame can be drawn again.
function chance(a, b) {
  var x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453
  return x - Math.floor(x)
}
function anyColour(a, b) {
  var c = [chance(a, b), chance(a, b + 0.37), chance(a, b + 0.71)], top = Math.max(c[0], c[1], c[2], 0.01)
  return c.map(function(v) { return 255 * v / top })
}
function hue(h) {
  h = mod(h, 1) * 6
  return [5, 3, 1].map(function(n) {
    var k = (n + h) % 6
    return 255 * Math.pow(1 - Math.max(0, Math.min(k, 4 - k, 1)), GAMMA)
  })
}
function dip(phase) {                    // 0..1 of a cycle -> light
  var at = (phase > 0.5 ? 1 - phase : phase) * 12, i = Math.min(5, Math.floor(at))
  return DIP[i] + (DIP[i + 1] - DIP[i]) * (at - i)
}

// Made-up key presses for a motion that waits for them: the last few before t.
var TYPED = ["g", "k", "d", "o", "n", "e", "h", "v", "i", "a", "t", "m", "s", "u", "c", "l"]
function taps(effect, t, pace) {
  var every = effect === "single-on" || effect === "single-off" ? 0.45 : 1.9 * pace, out = []
  for (var n = Math.floor(t / every); n >= 0 && out.length < 12; n--)
    out.push({ n: n, age: t - n * every, key: Keys.KEYS.find(function(k) { return k.name === TYPED[n % TYPED.length] }) })
  return out
}

var LEAN = [-1, 0, 0, 0, 1, 0]           // the column over or under a key, from row to row

// How much light a press gives this key now.
function pressed(effect, key, tap, pace) {
  if (effect === "single-on") return key.name === tap.key.name ? Math.pow(Math.max(0, 1 - tap.age / (3 * pace)), 1.75) : 0
  if (effect === "explode") {            // along the row of the press
    if (key.row !== tap.key.row) return 0
    return trail(tap.age - Math.max(1, Math.abs(key.col - tap.key.col)) * 0.0472 * pace)
  }
  var aside = Math.abs(key.col - LEAN[key.row] - tap.key.col + LEAN[tap.key.row])
  if (effect === "ripples")
    return trail(tap.age - Math.max(1, aside + Math.abs(key.row - tap.key.row)) * 0.0775 * pace)
  return aside === Math.floor(tap.age / (0.11 * pace)) ? 1 : 0        // launch: two lines, one key wide
}
function trail(age) { return age < 0 ? 0 : Math.max(0, 1 - FALL * age) }

// The 80 colours of a motion, t seconds in.
function frame(effect, t, speed, colour, rainbow) {
  var pace = PACE[speed] === undefined ? PACE[3] : PACE[speed], own = Looks.rgb(colour)
  function lit(v, seed, turn) {          // seed, turn: which colour the rainbow gives it
    if (v <= 0) return "#000000"
    var c = !rainbow ? own : anyColour(seed, turn)
    v = Math.pow(v, EYE)
    return Looks.hex([c[0] * v, c[1] * v, c[2] * v])
  }
  if (effect === "breath") {
    var half = 4.75 * pace, at = t / half, up = mod(at, 2)
    return Looks.fill(lit(Math.pow(up > 1 ? 2 - up : up, 1.75), 1, Math.floor(at / 2)))
  }
  if (effect === "spectrum") return Looks.fill(Looks.hex(hue(2 / 3 - t / (12.2 * pace))))
  if (effect === "colourful")
    return HUES.map(function(h) { return Looks.hex(hue(h / 6 + t / (6.1 * pace))) })
  if (WAVES[effect]) {
    var wave = t / (CYCLE[effect] * pace)
    if (rainbow) return (effect === "rotating" ? ROUND : WAVES[effect]).map(function(late) {
      return Looks.hex(hue(t / (TURN[effect] * pace) - late / 100))
    })
    return WAVES[effect].map(function(late) {
      return lit(dip(mod(wave - late / 100, 1)))
    })
  }
  if (TRAILS[effect]) {
    var step = STEP[effect] * pace, cycle = step * STEPS[effect], hits = TRAILS[effect]
    return hits.map(function(mine, i) {
      var best = -1, turn = 0
      ;(mine.length ? mine : [mine]).forEach(function(k) {
        var age = mod(t - k * step, cycle)
        if (best < 0 || age < best) { best = age; turn = Math.round((t - age) / step) }
      })
      return lit(trail(best), i, turn)
    })
  }
  if (effect === "glittering") {         // every key fades by itself and starts again
    var long = 23.5 * pace
    return Keys.KEYS.map(function(k, i) {
      var at = t / long + chance(i, 1)
      return lit(1 - mod(at, 1), i, Math.floor(at))
    })
  }
  if (TAPPED.indexOf(effect) >= 0) {
    var recent = taps(effect, t, pace)
    return Keys.KEYS.map(function(k) {
      if (effect === "single-off") {     // a press puts the key out, and it comes back
        var last = recent.find(function(tap) { return tap.key.name === k.name })
        return lit(last ? Math.min(1, Math.pow(last.age / (3 * pace), 1.75)) : 1, 1, 1)
      }
      var best = 0, from = 0
      recent.forEach(function(tap) { var v = pressed(effect, k, tap, pace); if (v > best) { best = v; from = tap.n } })
      return lit(best, 1, from)
    })
  }
  return rainbow ? Looks.rainbow() : Looks.fill(colour)
}
