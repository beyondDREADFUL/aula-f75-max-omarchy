.pragma library

// The F75's 80 keys in LED slot order, the order of every `keys` colour list from the helper.
// Same numbers as RECTS in aula_f75/layout.py; tests/test_layout.py compares the two.
// group as in layout.GROUPS, row and col (the music bars) as in layout.POS.
var WIDTH = 617
var HEIGHT = 239
// not keys: they have no light of their own
var SCREEN = { x: 535, y: -3, w: 37, h: 37 }
var KNOB = { x: 582, y: -4, w: 38, h: 38 }

var KEYS = [
  {"name": "esc", "group": "accents", "slot": 1, "row": 0, "col": 0, "label": "Esc", "x": 0, "y": 0, "w": 32, "h": 30},
  {"name": "f1", "group": "function", "slot": 2, "row": 0, "col": 1, "label": "F1", "x": 47, "y": 0, "w": 32, "h": 30},
  {"name": "f2", "group": "function", "slot": 3, "row": 0, "col": 2, "label": "F2", "x": 86, "y": 0, "w": 32, "h": 30},
  {"name": "f3", "group": "function", "slot": 4, "row": 0, "col": 3, "label": "F3", "x": 125, "y": 0, "w": 32, "h": 30},
  {"name": "f4", "group": "function", "slot": 5, "row": 0, "col": 4, "label": "F4", "x": 164, "y": 0, "w": 32, "h": 30},
  {"name": "f5", "group": "function", "slot": 6, "row": 0, "col": 5, "label": "F5", "x": 211, "y": 0, "w": 32, "h": 30},
  {"name": "f6", "group": "function", "slot": 7, "row": 0, "col": 6, "label": "F6", "x": 250, "y": 0, "w": 32, "h": 30},
  {"name": "f7", "group": "function", "slot": 8, "row": 0, "col": 7, "label": "F7", "x": 289, "y": 0, "w": 32, "h": 30},
  {"name": "f8", "group": "function", "slot": 9, "row": 0, "col": 8, "label": "F8", "x": 328, "y": 0, "w": 32, "h": 30},
  {"name": "f9", "group": "function", "slot": 10, "row": 0, "col": 9, "label": "F9", "x": 375, "y": 0, "w": 32, "h": 30},
  {"name": "f10", "group": "function", "slot": 11, "row": 0, "col": 10, "label": "F10", "x": 414, "y": 0, "w": 32, "h": 30},
  {"name": "f11", "group": "function", "slot": 12, "row": 0, "col": 11, "label": "F11", "x": 453, "y": 0, "w": 32, "h": 30},
  {"name": "f12", "group": "function", "slot": 13, "row": 0, "col": 12, "label": "F12", "x": 492, "y": 0, "w": 32, "h": 30},
  {"name": "grave", "group": "numbers", "slot": 19, "row": 1, "col": 0, "label": "`", "x": 0, "y": 53, "w": 32, "h": 30},
  {"name": "1", "group": "numbers", "slot": 20, "row": 1, "col": 1, "label": "1", "x": 39, "y": 53, "w": 32, "h": 30},
  {"name": "2", "group": "numbers", "slot": 21, "row": 1, "col": 2, "label": "2", "x": 78, "y": 53, "w": 32, "h": 30},
  {"name": "3", "group": "numbers", "slot": 22, "row": 1, "col": 3, "label": "3", "x": 117, "y": 53, "w": 32, "h": 30},
  {"name": "4", "group": "numbers", "slot": 23, "row": 1, "col": 4, "label": "4", "x": 156, "y": 53, "w": 32, "h": 30},
  {"name": "5", "group": "numbers", "slot": 24, "row": 1, "col": 5, "label": "5", "x": 195, "y": 53, "w": 32, "h": 30},
  {"name": "6", "group": "numbers", "slot": 25, "row": 1, "col": 6, "label": "6", "x": 234, "y": 53, "w": 32, "h": 30},
  {"name": "7", "group": "numbers", "slot": 26, "row": 1, "col": 7, "label": "7", "x": 274, "y": 53, "w": 32, "h": 30},
  {"name": "8", "group": "numbers", "slot": 27, "row": 1, "col": 8, "label": "8", "x": 313, "y": 53, "w": 32, "h": 30},
  {"name": "9", "group": "numbers", "slot": 28, "row": 1, "col": 9, "label": "9", "x": 352, "y": 53, "w": 32, "h": 30},
  {"name": "0", "group": "numbers", "slot": 29, "row": 1, "col": 10, "label": "0", "x": 391, "y": 53, "w": 32, "h": 30},
  {"name": "minus", "group": "numbers", "slot": 30, "row": 1, "col": 11, "label": "-", "x": 430, "y": 53, "w": 32, "h": 30},
  {"name": "equal", "group": "numbers", "slot": 31, "row": 1, "col": 12, "label": "=", "x": 469, "y": 53, "w": 32, "h": 30},
  {"name": "tab", "group": "modifiers", "slot": 37, "row": 2, "col": 0, "label": "Tab", "x": 0, "y": 91, "w": 51, "h": 30},
  {"name": "q", "group": "letters", "slot": 38, "row": 2, "col": 1, "label": "Q", "x": 58, "y": 91, "w": 32, "h": 30},
  {"name": "w", "group": "letters", "slot": 39, "row": 2, "col": 2, "label": "W", "x": 97, "y": 91, "w": 32, "h": 30},
  {"name": "e", "group": "letters", "slot": 40, "row": 2, "col": 3, "label": "E", "x": 136, "y": 91, "w": 32, "h": 30},
  {"name": "r", "group": "letters", "slot": 41, "row": 2, "col": 4, "label": "R", "x": 175, "y": 91, "w": 32, "h": 30},
  {"name": "t", "group": "letters", "slot": 42, "row": 2, "col": 5, "label": "T", "x": 214, "y": 91, "w": 32, "h": 30},
  {"name": "y", "group": "letters", "slot": 43, "row": 2, "col": 6, "label": "Y", "x": 254, "y": 91, "w": 32, "h": 30},
  {"name": "u", "group": "letters", "slot": 44, "row": 2, "col": 7, "label": "U", "x": 293, "y": 91, "w": 32, "h": 30},
  {"name": "i", "group": "letters", "slot": 45, "row": 2, "col": 8, "label": "I", "x": 332, "y": 91, "w": 32, "h": 30},
  {"name": "o", "group": "letters", "slot": 46, "row": 2, "col": 9, "label": "O", "x": 371, "y": 91, "w": 32, "h": 30},
  {"name": "p", "group": "letters", "slot": 47, "row": 2, "col": 10, "label": "P", "x": 410, "y": 91, "w": 32, "h": 30},
  {"name": "lbracket", "group": "letters", "slot": 48, "row": 2, "col": 11, "label": "[", "x": 449, "y": 91, "w": 32, "h": 30},
  {"name": "rbracket", "group": "letters", "slot": 49, "row": 2, "col": 12, "label": "]", "x": 488, "y": 91, "w": 32, "h": 30},
  {"name": "capslock", "group": "modifiers", "slot": 55, "row": 3, "col": 0, "label": "Caps", "x": 0, "y": 131, "w": 60, "h": 30},
  {"name": "a", "group": "letters", "slot": 56, "row": 3, "col": 1, "label": "A", "x": 68, "y": 131, "w": 32, "h": 30},
  {"name": "s", "group": "letters", "slot": 57, "row": 3, "col": 2, "label": "S", "x": 107, "y": 131, "w": 32, "h": 30},
  {"name": "d", "group": "letters", "slot": 58, "row": 3, "col": 3, "label": "D", "x": 146, "y": 131, "w": 32, "h": 30},
  {"name": "f", "group": "letters", "slot": 59, "row": 3, "col": 4, "label": "F", "x": 185, "y": 131, "w": 32, "h": 30},
  {"name": "g", "group": "letters", "slot": 60, "row": 3, "col": 5, "label": "G", "x": 225, "y": 131, "w": 32, "h": 30},
  {"name": "h", "group": "letters", "slot": 61, "row": 3, "col": 6, "label": "H", "x": 264, "y": 131, "w": 32, "h": 30},
  {"name": "j", "group": "letters", "slot": 62, "row": 3, "col": 7, "label": "J", "x": 303, "y": 131, "w": 32, "h": 30},
  {"name": "k", "group": "letters", "slot": 63, "row": 3, "col": 8, "label": "K", "x": 342, "y": 131, "w": 32, "h": 30},
  {"name": "l", "group": "letters", "slot": 64, "row": 3, "col": 9, "label": "L", "x": 381, "y": 131, "w": 32, "h": 30},
  {"name": "semicolon", "group": "letters", "slot": 65, "row": 3, "col": 10, "label": ";", "x": 420, "y": 131, "w": 32, "h": 30},
  {"name": "quote", "group": "letters", "slot": 66, "row": 3, "col": 11, "label": "'", "x": 459, "y": 131, "w": 32, "h": 30},
  {"name": "backslash", "group": "letters", "slot": 67, "row": 2, "col": 13, "label": "\\", "x": 528, "y": 91, "w": 51, "h": 30},
  {"name": "lshift", "group": "modifiers", "slot": 73, "row": 4, "col": 0, "label": "Shift", "x": 0, "y": 169, "w": 80, "h": 30},
  {"name": "z", "group": "letters", "slot": 74, "row": 4, "col": 2, "label": "Z", "x": 87, "y": 169, "w": 32, "h": 30},
  {"name": "x", "group": "letters", "slot": 75, "row": 4, "col": 3, "label": "X", "x": 126, "y": 169, "w": 32, "h": 30},
  {"name": "c", "group": "letters", "slot": 76, "row": 4, "col": 4, "label": "C", "x": 165, "y": 169, "w": 32, "h": 30},
  {"name": "v", "group": "letters", "slot": 77, "row": 4, "col": 5, "label": "V", "x": 205, "y": 169, "w": 32, "h": 30},
  {"name": "b", "group": "letters", "slot": 78, "row": 4, "col": 6, "label": "B", "x": 244, "y": 169, "w": 32, "h": 30},
  {"name": "n", "group": "letters", "slot": 79, "row": 4, "col": 7, "label": "N", "x": 283, "y": 169, "w": 32, "h": 30},
  {"name": "m", "group": "letters", "slot": 80, "row": 4, "col": 8, "label": "M", "x": 322, "y": 169, "w": 32, "h": 30},
  {"name": "comma", "group": "letters", "slot": 81, "row": 4, "col": 9, "label": ",", "x": 361, "y": 169, "w": 32, "h": 30},
  {"name": "period", "group": "letters", "slot": 82, "row": 4, "col": 10, "label": ".", "x": 400, "y": 169, "w": 32, "h": 30},
  {"name": "slash", "group": "letters", "slot": 83, "row": 4, "col": 11, "label": "/", "x": 440, "y": 169, "w": 32, "h": 30},
  {"name": "rshift", "group": "modifiers", "slot": 84, "row": 4, "col": 12, "label": "Shift", "x": 479, "y": 169, "w": 60, "h": 30},
  {"name": "enter", "group": "accents", "slot": 85, "row": 3, "col": 13, "label": "Enter", "x": 498, "y": 131, "w": 81, "h": 30},
  {"name": "lctrl", "group": "modifiers", "slot": 91, "row": 5, "col": 0, "label": "Ctrl", "x": 0, "y": 209, "w": 42, "h": 30},
  {"name": "lwin", "group": "modifiers", "slot": 92, "row": 5, "col": 1, "label": "Super", "x": 48, "y": 209, "w": 42, "h": 30},
  {"name": "lalt", "group": "modifiers", "slot": 93, "row": 5, "col": 2, "label": "Alt", "x": 96, "y": 209, "w": 42, "h": 30},
  {"name": "space", "group": "accents", "slot": 94, "row": 5, "col": 6, "label": "", "x": 146, "y": 209, "w": 238, "h": 30},
  {"name": "fn", "group": "modifiers", "slot": 96, "row": 5, "col": 10, "label": "Fn", "x": 440, "y": 209, "w": 42, "h": 30},
  {"name": "ralt", "group": "modifiers", "slot": 98, "row": 5, "col": 9, "label": "AltGr", "x": 391, "y": 209, "w": 42, "h": 30},
  {"name": "left", "group": "navigation", "slot": 99, "row": 5, "col": 12, "label": "←", "x": 508, "y": 209, "w": 32, "h": 30},
  {"name": "down", "group": "navigation", "slot": 100, "row": 5, "col": 13, "label": "↓", "x": 547, "y": 209, "w": 32, "h": 30},
  {"name": "up", "group": "navigation", "slot": 101, "row": 4, "col": 13, "label": "↑", "x": 547, "y": 169, "w": 32, "h": 30},
  {"name": "right", "group": "navigation", "slot": 102, "row": 5, "col": 14, "label": "→", "x": 585, "y": 209, "w": 32, "h": 30},
  {"name": "backspace", "group": "modifiers", "slot": 103, "row": 1, "col": 13, "label": "Back", "x": 508, "y": 53, "w": 71, "h": 30},
  {"name": "pageup", "group": "navigation", "slot": 118, "row": 2, "col": 14, "label": "PgUp", "x": 585, "y": 91, "w": 32, "h": 30},
  {"name": "delete", "group": "navigation", "slot": 119, "row": 1, "col": 14, "label": "Del", "x": 585, "y": 53, "w": 32, "h": 30},
  {"name": "end", "group": "navigation", "slot": 120, "row": 4, "col": 14, "label": "End", "x": 585, "y": 169, "w": 32, "h": 30},
  {"name": "pagedown", "group": "navigation", "slot": 121, "row": 3, "col": 14, "label": "PgDn", "x": 585, "y": 131, "w": 32, "h": 30}
]

// Where a key ends on a drawing without the slits: at the next key, unless there is a real gap.
KEYS.forEach(function(k) {
  k.end = k.x + k.w + 7
  KEYS.forEach(function(n) { if (n.row === k.row && n.x > k.x && n.x - k.x - k.w < 10) k.end = Math.min(k.end + 3, n.x) })
})
