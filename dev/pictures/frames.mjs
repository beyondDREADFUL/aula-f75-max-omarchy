// The colours for the README's pictures, from the panel's own code: what a look, a change between
// looks, a motion and the music bars are here is what the panel draws and the keyboard does.
//   node frames.mjs STATUS_DIR > frames.json     (STATUS_DIR: one `bin/aula-f75 status` per theme)
import fs from "fs"
import vm from "vm"
import path from "path"
const ui = path.join(import.meta.dirname, "../../ui")
function lib(file, env) {
  const c = vm.createContext({ ...env, Math, JSON, Object, String, Array, parseInt })
  vm.runInContext(fs.readFileSync(path.join(ui, file), "utf8").replace(/^\.(pragma|import).*$/gm, ""), c)
  return c
}
const Keys = lib("Keys.js", {}), Looks = lib("Looks.js", { Keys }), Motions = lib("Motions.js", { Keys, Looks })
const FPS = 20

const status = {}
for (const f of fs.readdirSync(process.argv[2])) status[f.replace(".json", "")] = JSON.parse(fs.readFileSync(path.join(process.argv[2], f)))
const keysOf = l => l.keys.map(k => "#" + k.replace("#", ""))
const look = (id, theme = "tokyo-night") => status[theme].looks.find(l => l.id === id)

// still looks, each coming on the way it does over the cable; ms is how long a frame stays
const hero = [], order = ["sunset", "ocean", "aurora", "candy", "spectrum"]
order.forEach((id, n) => {
  const from = keysOf(look(id)), next = look(order[(n + 1) % order.length]), to = keysOf(next)
  hero.push({ keys: from, name: look(id).name, ms: 1100 })
  const starts = Looks.delays("wave", next.look)
  for (let i = 1; i < FPS; i++) hero.push({ keys: Looks.between(from, to, starts, i / FPS), name: i < FPS / 2 ? look(id).name : next.name, ms: 1000 / FPS })
})

const film = (seconds, at) => Array.from({ length: Math.round(seconds / 0.07) }, (_, i) => at(i * 0.07))        // smaller than 20 a second
const motions = {
  Rolling: film(4.9, t => Motions.frame("rolling", 20 + t, 0, "#FFFFFF", true)),
  Falling: film(4.9, t => Motions.frame("falling", 20 + t * 0.956, 0, "#FF5A1F", false)),
  Ripples: film(4.9, t => Motions.frame("ripples", 16.8 + t, 1, "#19E3FF", false)),
  "Music bars": film(4.9, t => Looks.bars("green-yellow-red", "off", "#FFFFFF", Looks.madeUp(20 + t), 20 + t)),
}
const themes = ["tokyo-night", "gruvbox", "catppuccin", "retro-82", "everforest", "hackerman"].map(name => [name, status[name]]).map(([name, s]) => ({ name, roles: s.theme.roles, keys: keysOf(s.looks.find(l => l.id === "layers")) }))
process.stdout.write(JSON.stringify({ keys: Keys.KEYS, screen: Keys.SCREEN, knob: Keys.KNOB, width: Keys.WIDTH, height: Keys.HEIGHT, hero, motions, themes }))
