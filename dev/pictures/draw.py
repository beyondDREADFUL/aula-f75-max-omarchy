"""Draws the README's keyboards: the light of every key is added up in the gaps and on the desk
around it, the way LEDs do it. Needs numpy and pillow.
    draw.py FRAMES.json OUT_DIR hero|motions|themes|panel..."""
import json
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-%s.ttf"
DATA = json.loads(Path(sys.argv[1]).read_text())
OUT = Path(sys.argv[2])
KEYS = DATA["keys"]
SS = 3          # shapes are drawn this much larger, for smooth edges


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def screen(c):
    c = np.clip(c, 0, None)
    c = np.where(c < 0.6, c, 0.6 + 0.4 * np.tanh((c - 0.6) / 0.4))       # bright light rolls off
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def rgb(text):
    return np.array([int(text[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def lights(keys):
    """Key colours as amounts of light."""
    return np.array([linear(rgb(k)) for k in keys], np.float32)


class Board:
    """The keyboard at `unit` pixels per layout unit, as maps of where each key's light lands."""

    def __init__(self, unit, pad=17):
        self.u, self.pad = unit, pad
        self.w, self.h = round((DATA["width"] + 2 * pad) * unit), round((DATA["height"] + 2 * pad) * unit)
        self.reach = round(26 * unit)
        self.base = self._dark()
        self.maps = [self._key(k) for k in KEYS]

    def _box(self, r, grow=0.0, dx=0.0, dy=0.0):
        s = self.u * SS
        return [(r["x"] + self.pad - grow + dx) * s, (r["y"] + self.pad - grow + dy) * s,
                (r["x"] + r["w"] + self.pad + grow + dx) * s, (r["y"] + r["h"] + self.pad + grow + dy) * s]

    def font(self, k):
        return ImageFont.truetype(FONT % "Bold", round((11.5 if len(k["label"]) == 1 else 8.6) * self.u * SS))

    def _dark(self):
        """The unlit keyboard, in linear light."""
        s = self.u * SS
        im = Image.new("RGB", (self.w * SS, self.h * SS), "#0b0c0f")
        d = ImageDraw.Draw(im)
        for k in KEYS:
            d.rounded_rectangle(self._box(k), 4.5 * s, fill="#17191d")
            x0, y0, x1, y1 = self._box(k)
            d.rounded_rectangle([x0 + 2.4 * s, y0 + 1.2 * s, x1 - 2.4 * s, y1 - 4.6 * s], 3.6 * s, fill="#24272c")
            d.text(((x0 + x1) / 2, (y0 + y1) / 2 - 1.7 * s), k["label"], font=self.font(k), fill="#4a4e56", anchor="mm")
        d.rounded_rectangle(self._box(DATA["screen"]), 4 * s, fill="#020203", outline="#34373d", width=round(s))
        x0, y0, x1, y1 = self._box(DATA["knob"])
        d.ellipse([x0, y0, x1, y1], fill="#1a1c20", outline="#3c4046", width=round(s))
        for i in range(12):
            t = i / 12
            g = round(58 - 22 * t)
            m = (5 + 3 * t) * s
            d.ellipse([x0 + m, y0 + m, x1 - m, y1 - m], fill=(g, g + 1, g + 4))
        cx = (x0 + x1) / 2
        d.rounded_rectangle([cx - s, y0 + 8 * s, cx + s, y0 + 14 * s], s, fill="#a9aeb6")
        f = ImageFont.truetype(FONT % "Bold", round(13 * s))
        x0, y0, x1, y1 = self._box(DATA["screen"])
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), "F75", font=f, fill="#d9dde3", anchor="mm")
        im = im.resize((self.w, self.h), Image.LANCZOS)
        return linear(np.asarray(im, np.float32) / 255)

    def _key(self, k):
        """(x, y, light map, share of white in the light) around one key."""
        u, s, m = self.u, self.u * SS, self.reach
        x, y = round((k["x"] + self.pad) * u) - m, round((k["y"] + self.pad) * u) - m
        w, h = round(k["w"] * u) + 2 * m, round(k["h"] * u) + 2 * m
        ox, oy = (k["x"] + self.pad) * u - x, (k["y"] + self.pad) * u - y

        def shape(l=0.0, t=0.0, r=0.0, b=0.0, radius=4.5):
            im = Image.new("L", (w * SS, h * SS))
            ImageDraw.Draw(im).rounded_rectangle(
                [ox * SS + l * s, oy * SS + t * s, ox * SS + (k["w"] - r) * s, oy * SS + (k["h"] - b) * s], radius * s, fill=255)
            return im

        def small(im, blur=0.0):
            im = im.resize((w, h), Image.LANCZOS)
            return np.asarray(im.filter(ImageFilter.GaussianBlur(blur * u)) if blur else im, np.float32) / 255
        whole, top = shape(), shape(2.4, 1.2, 2.4, 4.6, 3.6)
        body, cap = small(whole), small(top)
        rim = np.clip(body - cap, 0, 1)
        edge = np.clip(cap - small(shape(3.5, 2.3, 3.5, 5.7, 2.8)), 0, 1)       # the cap's bevel
        glow = small(whole, 3.2) * 0.5 + small(whole, 8.5) * 0.30
        down = np.clip((np.arange(h)[:, None] - oy) / (k["h"] * u), 0, 1)
        face = cap * (0.105 + 0.13 * down ** 1.6)                                # light climbs up the cap
        text = Image.new("L", (w * SS, h * SS))
        ImageDraw.Draw(text).text((ox * SS + k["w"] * s / 2, oy * SS + (k["h"] - 3.4) * s / 2), k["label"],
                                  font=self.font(k), fill=255, anchor="mm")
        text = small(text)
        halo = small(Image.fromarray((text * 255).astype(np.uint8)).resize((w * SS, h * SS)), 1.6)
        light = glow * (1 - body) + rim * (0.62 + 0.38 * down) + edge * 0.16 + face + halo * 0.12 * cap + text * 0.95
        white = text * 0.42
        x0, y0, x1, y1 = max(0, -x), max(0, -y), min(w, self.w - x), min(h, self.h - y)
        return x + x0, y + y0, light[y0:y1, x0:x1, None], white[y0:y1, x0:x1, None]

    def lit(self, keys):
        out = self.base.copy()
        for (x, y, light, white), c in zip(self.maps, lights(keys)):
            if c.max() <= 0:
                continue
            h, w = light.shape[:2]
            out[y:y + h, x:x + w] += light * c + white * c.max()
        return out


def picture(light):
    grain = np.random.default_rng(1).normal(0, 0.35 / 255, light.shape[:2] + (1,))     # against banding
    return Image.fromarray((np.clip(screen(light) + grain, 0, 1) * 255 + 0.5).astype(np.uint8))


def rounded(size, radius, box=None):
    im = Image.new("L", (size[0] * SS, size[1] * SS))
    b = box or (0, 0, *size)
    ImageDraw.Draw(im).rounded_rectangle([b[0] * SS, b[1] * SS, b[2] * SS - 1, b[3] * SS - 1], radius * SS, fill=255)
    return im.resize(size, Image.LANCZOS)


def spill(light, size, at, blur, strength):
    """The keyboard's light on the desk around it, blurred at a tenth of the size."""
    n = 10
    small = np.zeros((size[1] // n + 1, size[0] // n + 1, 3), np.float32)
    h, w = light.shape[0] // n, light.shape[1] // n
    y, x = at[1] // n, at[0] // n
    small[y:y + h, x:x + w] = light[:h * n, :w * n].reshape(h, n, w, n, 3).mean((1, 3))
    k = np.exp(-0.5 * (np.arange(-3 * blur // n, 3 * blur // n + 1) / (blur / n)) ** 2)
    for axis in (0, 1):
        small = np.apply_along_axis(np.convolve, axis, small, k / k.sum(), "full")
        small = np.take(small, range(len(k) // 2, small.shape[axis] - len(k) // 2), axis)
    planes = [Image.fromarray(small[..., i].astype(np.float32)) for i in range(3)]
    return np.stack([np.asarray(p.resize(size, Image.BICUBIC)) for p in planes], -1) * strength


class Stage:
    """A keyboard on a dark desk."""

    def __init__(self, size, unit, at, radius, desk="#07080b", blur=70, strength=1.5):
        self.size, self.at, self.blur, self.strength = size, at, blur, strength
        self.board = Board(unit)
        b = self.board
        self.case = np.asarray(rounded((b.w, b.h), 11 * unit), np.float32)[..., None] / 255
        self.edge = np.clip(self.case - np.asarray(rounded((b.w, b.h), 10 * unit, (1.6 * unit / 2, 1.6 * unit / 2, b.w - 1.6 * unit / 2, b.h - 1.6 * unit / 2)), np.float32)[..., None] / 255, 0, 1)
        self.desk = np.broadcast_to(linear(rgb(desk)), (size[1], size[0], 3)).astype(np.float32)
        shade = Image.new("L", size)
        shade.paste(Image.fromarray((self.case[..., 0] * 255).astype(np.uint8)), (at[0], at[1] + round(5 * unit)))
        self.shadow = 1 - 0.75 * np.asarray(shade.filter(ImageFilter.GaussianBlur(5 * unit)), np.float32)[..., None] / 255
        self.mask = rounded(size, radius)

    def draw(self, keys, label=None):
        lit = self.board.lit(keys)
        out = (self.desk + spill(lit, self.size, self.at, self.blur, self.strength)) * self.shadow
        x, y = self.at
        h, w = lit.shape[:2]
        near = out[y:y + h, x:x + w]
        out[y:y + h, x:x + w] = near * (1 - self.case) + (lit + self.edge * (0.035 + 1.5 * near)) * self.case
        im = picture(out)
        if label:
            label(ImageDraw.Draw(im))
        im.putalpha(self.mask)
        return im


def film(name, frames, ms, quality=66):
    frames[0].save(OUT / name, save_all=True, append_images=frames[1:], duration=ms, loop=0,
                   quality=quality, method=6, alpha_quality=60,
                   kmin=0, kmax=1)        # every frame whole: what is left of older ones shows as blocks
    print(name, frames[0].size, len(frames), "frames", (OUT / name).stat().st_size // 1024, "KB")


def hero():
    size = (1320, 640)
    unit = 1.86
    w, h = round((DATA["width"] + 34) * unit), round((DATA["height"] + 34) * unit)
    stage = Stage(size, unit, ((size[0] - w) // 2, 44), 26)
    font = ImageFont.truetype(FONT % "Bold", 25)

    def label(text):
        return lambda d: d.text((size[0] / 2, 594), text, font=font, fill="#c9ced6", anchor="mm")
    pick = DATA["hero"]
    frames = [stage.draw(f["keys"], label(f["name"])) for f in pick]
    film("hero.webp", frames, [round(f["ms"]) for f in pick])


def grid(cards, columns, gap=20):
    w, h = cards[0].size
    rows = -(-len(cards) // columns)
    im = Image.new("RGBA", (columns * w + (columns - 1) * gap, rows * h + (rows - 1) * gap))
    for i, c in enumerate(cards):
        im.paste(c, (i % columns * (w + gap), i // columns * (h + gap)))
    return im


def small_stage(size, unit, desk="#07080b", strength=1.3):
    w, h = round((DATA["width"] + 34) * unit), round((DATA["height"] + 34) * unit)
    return Stage(size, unit, ((size[0] - w) // 2, round(22 * unit * 1.4)), 20, desk, 40, strength)


def motions():
    size = (540, 282)
    stage = small_stage(size, 0.77)
    font = ImageFont.truetype(FONT % "Bold", 17)

    def card(name, i):
        return stage.draw(DATA["motions"][name][i], lambda d: d.text((size[0] / 2, 261), name, font=font, fill="#c9ced6", anchor="mm"))
    n = len(DATA["motions"]["Rolling"])
    film("motions.webp", [grid([card(name, i) for name in DATA["motions"]], 2) for i in range(n)], 70, 60)


def themes():
    size = (650, 338)
    font = ImageFont.truetype(FONT % "Bold", 19)
    cards = []
    for t in DATA["themes"]:
        colours = tomllib.loads((Path("/usr/share/omarchy/themes") / t["name"] / "colors.toml").read_text())
        stage = small_stage(size, 0.93, colours["background"], 0.9)

        def label(d):
            d.text((29, 313), t["name"].replace("-", " ").title(), font=font, fill=colours["foreground"], anchor="lm")
            for i, role in enumerate(("accent", "second", "third", "soft")):
                x = size[0] - 113 + i * 24
                d.rounded_rectangle([x, 305, x + 16, 321], 4, fill=t["roles"][role])
        cards.append(stage.draw(t["keys"], label))
    im = grid(cards, 2)
    im.save(OUT / "themes.webp", quality=88, method=6)
    print("themes.webp", im.size, (OUT / "themes.webp").stat().st_size // 1024, "KB")


def panel():
    """Two pictures of the panel (dev/render, OUT_DIR/panel-*.png) side by side."""
    size = (1000, 1085)
    cards = []
    for name in ("looks", "edit"):
        im = Image.open(OUT / f"panel-{name}.png").convert("RGBA").resize(size, Image.LANCZOS)
        im.putalpha(rounded(size, 20))
        cards.append(im)
    im = grid(cards, 2, 32)
    im.save(OUT / "panel.webp", quality=90, method=6)
    print("panel.webp", im.size, (OUT / "panel.webp").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    for what in sys.argv[3:]:
        if what in globals():
            globals()[what]()
