.pragma library
.import "Keys.js" as Keys

// The look engine of theme/looks.py, so an edit shows at once; tests/test_panel.py compares the two.
var ROLES = ["accent", "second", "third", "soft", "dim", "off"]
var GROUPS = ["letters", "numbers", "function", "modifiers", "navigation", "accents"]
var GROUP_NAMES = { letters: "Letters", numbers: "Numbers", "function": "F keys",
                    modifiers: "Modifiers", navigation: "Arrows, Del, Page", accents: "Esc, Enter, Space" }
var DIRECTIONS = ["right", "down", "diagonal", "out"]
var MAX_STOPS = 5

// Names that are equal here are one name to the helper.
function nameKey(name) { return name.trim().replace(/\s+/g, " ").toLowerCase() }

var SOLID = { white: "#FFFFFF", red: "#FF0000", orange: "#FF6400", yellow: "#FFDC00", green: "#00FF00",
              cyan: "#00FFFF", blue: "#0000FF", purple: "#A000FF" }

function rgb(hex) {
  var s = String(hex).replace(/^#/, "")
  return [parseInt(s.substr(0, 2), 16), parseInt(s.substr(2, 2), 16), parseInt(s.substr(4, 2), 16)]
}

function hex(c) {
  return "#" + c.map(function(v) {
    return ("0" + Math.max(0, Math.min(255, Math.round(v))).toString(16)).slice(-2)
  }).join("").toUpperCase()
}

function lab(c) {
  var l = c.map(function(v) { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) })
  var a = Math.cbrt(0.4122214708 * l[0] + 0.5363325363 * l[1] + 0.0514459929 * l[2])
  var b = Math.cbrt(0.2119034982 * l[0] + 0.6806995451 * l[1] + 0.1073969566 * l[2])
  var d = Math.cbrt(0.0883024619 * l[0] + 0.2817188376 * l[1] + 0.6299787005 * l[2])
  return [0.2104542553 * a + 0.7936177850 * b - 0.0040720468 * d,
          1.9779984951 * a - 2.4285922050 * b + 0.4505937099 * d,
          0.0259040371 * a + 0.7827717662 * b - 0.8086757660 * d]
}

function fromLab(c) {
  var l = Math.pow(c[0] + 0.3963377774 * c[1] + 0.2158037573 * c[2], 3)
  var m = Math.pow(c[0] - 0.1055613458 * c[1] - 0.0638541728 * c[2], 3)
  var s = Math.pow(c[0] - 0.0894841775 * c[1] - 1.2914855480 * c[2], 3)
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
          -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
          -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s].map(function(v) {
    return 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055)
  })
}

function blend(a, b, t) {
  var x = lab(rgb(a)), y = lab(rgb(b))
  return hex(fromLab(x.map(function(v, i) { return v + (y[i] - v) * t })))
}

function isRole(value) { return ROLES.indexOf(value) >= 0 }

function resolve(value, roles) {
  if (isRole(value)) return roles && roles[value] ? roles[value] : "#000000"
  return value
}

function painted(look) { return look && look.keys ? look.keys : {} }
function hasPainted(look) { return Object.keys(painted(look)).length > 0 }

function colours(look) {
  var base = look.kind === "solid" ? [look.color]
    : look.kind === "gradient" ? look.stops
    : GROUPS.map(function(g) { return look.zones[g] })
  var keys = painted(look)
  return base.concat(Keys.KEYS.filter(function(k) { return keys[k.name] }).map(function(k) { return keys[k.name] }))
}

function followsTheme(look) {
  return colours(look).some(function(c) { return isRole(c) && c !== "off" })
}

function mainColour(look, roles) {
  var all = colours(look).map(function(c) { return resolve(c, roles) })
  for (var i = 0; i < all.length; i++) if (Math.max.apply(null, rgb(all[i])) >= 100) return all[i]
  return all[0]
}

// 0..1: how far along the gradient the middle of a key is.
function along(direction, key) {
  var u = (key.x + key.w / 2) / Keys.WIDTH, v = (key.y + key.h / 2) / Keys.HEIGHT
  if (direction === "down") u = v
  else if (direction === "diagonal") u = (u + v) / 2
  else if (direction === "out") u = Math.sqrt((u - 0.5) * (u - 0.5) + (v - 0.5) * (v - 0.5)) / Math.sqrt(0.5)
  return Math.min(1, Math.max(0, u))
}

// The 80 colours of a look, in Keys.KEYS order.
function render(look, roles) {
  var keys = painted(look)
  var stops = look.kind === "gradient" ? look.stops.map(function(c) { return resolve(c, roles) }) : []
  return Keys.KEYS.map(function(k) {
    if (keys[k.name]) return resolve(keys[k.name], roles)
    if (look.kind === "solid") return resolve(look.color, roles)
    if (look.kind === "zones") return resolve(look.zones[k.group] || "accent", roles)
    var at = along(look.direction, k) * (stops.length - 1)
    var i = Math.min(Math.floor(at), stops.length - 2)
    return blend(stops[i], stops[i + 1], at - i)
  })
}

// ---- going from one look to the next: aula_f75/transition.py and sweep() in theme/looks.py ----

var EDGE = 0.25                          // the soft edge of a sweep, as a share of it
var FEW = 8                              // a change of no more keys than this is not animated

function spread(values) {                // stretched to go from 0 to 1
  var low = Math.min.apply(null, values), high = Math.max.apply(null, values)
  return values.map(function(v) { return high > low ? (v - low) / (high - low) : 0 })
}

// When each key changes (0..1) as this look comes on, so the change runs the way the look does.
function sweep(look) {
  if (look.kind === "gradient") return spread(Keys.KEYS.map(function(k) { return along(look.direction, k) }))
  var keys = painted(look), areas = {}
  Keys.KEYS.forEach(function(k, i) {
    var value = keys[k.name] || (look.kind === "solid" ? look.color : look.zones[k.group] || "accent")
    ;(areas[value] = areas[value] || []).push(i)
  })
  var order = Object.keys(areas).map(function(v) { return areas[v] })
    .sort(function(a, b) { return b.length - a.length || a[0] - b[0] })
  var out = Keys.KEYS.map(function() { return 0 })
  if (order.length > 1) order.forEach(function(slots, n) {
    spread(slots.map(function(i) { return along("out", Keys.KEYS[i]) }))
      .forEach(function(at, j) { out[slots[j]] = (n + at) / order.length })
  })
  return out
}

// The delays of a transition style, or null when all keys change together.
function delays(style, look) {
  if (style === "explode") return Keys.KEYS.map(function(k) {
    return Math.sqrt(Math.pow((k.col - 7) / 7, 2) + Math.pow((k.row - 2.5) / 2.5, 2)) / Math.SQRT2
  })
  var path = style === "wave" && look ? sweep(look) : null
  return path && !uniform(path) ? path : null
}

function between(from, to, starts, t) {  // the 80 colours at t (0..1) of the way
  return to.map(function(colour, i) {
    if (from[i] === colour) return colour
    var k = Math.min(1, Math.max(0, starts ? (t * (1 + EDGE) - starts[i]) / EDGE : t))
    k = k * k * (3 - 2 * k)
    var a = rgb(from[i]), b = rgb(colour)
    return hex(a.map(function(v, c) { return v + (b[c] - v) * k }))
  })
}

function differing(a, b) { return a.filter(function(c, i) { return rgb(c).join() !== rgb(b[i]).join() }).length }

function fill(colour) { return Keys.KEYS.map(function() { return colour }) }
function uniform(keys) { return keys.every(function(c) { return c === keys[0] }) }

function hsv(h) {
  h = ((h % 1) + 1) % 1
  return hex([5, 3, 1].map(function(n) {
    var k = (n + h * 6) % 6
    return 255 * (1 - Math.max(0, Math.min(k, 4 - k, 1)))
  }))
}

// The firmware's still rainbow: hues from left to right.
function rainbow() {
  return Keys.KEYS.map(function(k) { return hsv((k.x + k.w / 2) / Keys.WIDTH * 0.92) })
}

// One frame of aula_f75/music.py's bars, with levels that show every row of the scheme.
var LEVELS = [0.35, 0.8, 0.95, 0.7, 0.5, 0.62, 0.9, 0.75, 0.4, 0.3, 0.55, 0.7, 0.45, 0.25, 0.15]
function barColour(scheme, row, col, t) {
  if (scheme === "green-yellow-red") return ["#FF0000", "#FF7800", "#FFDC00", "#A0FF00", "#00FF00", "#00FF00"][row]
  if (scheme === "rainbow") return hsv(col / 15 * 0.8)
  if (scheme === "reverse-rainbow") return hsv(0.8 - col / 15 * 0.8)
  if (scheme === "gradient") { var f = (5 - row) / 5; return hex([255 * f, 255 * (1 - f), 255]) }
  if (scheme === "spectrum-cycle") return hsv(t / 10)
  return SOLID[scheme] || "#FFFFFF"
}
// levels: how loud each column is, 0..1; t: seconds, for the colours that cycle.
function bars(scheme, background, main, levels, t) {
  levels = levels || LEVELS
  var bg = background === "off" ? "#000000" : background === "theme" ? main
    : background === "spectrum-cycle" ? hsv((t || 0) / 10) : SOLID[background] || "#000000"
  return Keys.KEYS.map(function(k) {
    return 6 - k.row <= levels[k.col] * 6 + 0.5 ? barColour(scheme, k.row, k.col, t || 0) : bg
  })
}
// Levels that move like music.
function madeUp(t) {
  return LEVELS.map(function(top, c) {
    var beat = Math.pow(1 - (t * 1.9) % 1, 1.5), sway = 0.5 + 0.5 * Math.sin(t * (2.1 + (c * 7 % 5) * 0.6) + c * 1.7)
    return Math.max(0.05, Math.min(1, top * (0.25 + 0.55 * sway) + (c < 5 ? 0.4 : 0.15) * beat))
  })
}

// Hue 0..1 and saturation 0..1 at full light, for the colour field.
function toHue(value) {
  var c = rgb(value), top = Math.max.apply(null, c), low = Math.min.apply(null, c), d = top - low
  if (top === 0 || d === 0) return { h: 0, s: 0 }
  var h = top === c[0] ? ((c[1] - c[2]) / d + 6) % 6 : top === c[1] ? (c[2] - c[0]) / d + 2 : (c[0] - c[1]) / d + 4
  return { h: h / 6, s: d / top }
}
function fromHue(h, s) {
  return hex(rgb(hsv(h)).map(function(v) { return 255 - (255 - v) * s }))
}

function copy(value) { return JSON.parse(JSON.stringify(value)) }
function same(a, b) { return JSON.stringify(normal(a)) === JSON.stringify(normal(b)) }
function normal(look) {      // one spelling per look, whatever order its fields came in
  if (!look || !look.kind) return null
  var keys = painted(look)
  return [look.kind, colours(look), look.direction || "", Keys.KEYS.filter(function(k) { return keys[k.name] })
    .map(function(k) { return k.name })]
}

// ---- edits: each takes a look and returns the changed one ----

function withKeys(look, names, value) {      // value "" takes the paint off again
  var out = copy(look), keys = out.keys || {}
  names.forEach(function(n) { if (value === "") delete keys[n]; else keys[n] = value })
  if (Object.keys(keys).length > 0) out.keys = keys
  else delete out.keys
  return out
}

function namesIn(group) {
  return Keys.KEYS.filter(function(k) { return k.group === group }).map(function(k) { return k.name })
}

function withGroup(look, group, value) {
  if (value === "") return withKeys(look, namesIn(group), "")
  if (look.kind === "gradient") return withKeys(look, namesIn(group), value)
  var out = withKeys(look, namesIn(group), "")
  if (out.kind === "solid") {
    var zones = {}
    GROUPS.forEach(function(g) { zones[g] = out.color })
    out = out.keys ? { kind: "zones", zones: zones, keys: out.keys } : { kind: "zones", zones: zones }
  }
  out.zones[group] = value
  return out
}

function groupColour(look, group) {
  return look.kind === "zones" ? look.zones[group] : look.kind === "solid" ? look.color : ""
}

function withFade(look, stops, direction) {
  var out = { kind: "gradient", stops: stops, direction: direction }
  if (hasPainted(look)) out.keys = copy(look.keys)
  return out
}

// The stops a fade starts with: the look's own colours, so turning one on is no surprise.
function fadeStops(look) {
  if (look.kind === "gradient") return look.stops.slice()
  var seen = []
  colours(look).forEach(function(c) { if (seen.indexOf(c) < 0 && c !== "off" && c !== "dim") seen.push(c) })
  if (seen.length === 0) seen.push("accent")
  if (seen.length === 1) seen.push(isRole(seen[0]) ? (seen[0] === "second" ? "accent" : "second") : "#FFFFFF")
  return seen.slice(0, 3)
}

// "single-on" -> "Single on"; the keyboard's "static" is Still here.
function label(value) {
  var text = String(value)
  if (text === "static") return "Still"
  if (text !== "green-yellow-red") text = text.replace(/-/g, " ")
  return text.charAt(0).toUpperCase() + text.slice(1)
}
