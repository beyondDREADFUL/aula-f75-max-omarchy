"""Looks: how colour is spread over the keys.

A look is a small JSON object, one of

    {"kind": "solid",    "color": C}
    {"kind": "zones",    "zones": {group: C, ...}}          groups: layout.GROUPS
    {"kind": "gradient", "stops": [C, C, ...], "direction": "right"}

each with an optional "keys": {key name: C}, the keys painted on top. C is "#RRGGBB" or the
name of a theme role (ROLES). A look that names a role follows the theme; one that doesn't
looks the same on every theme.

Everything here is pure: no files, no keyboard. Colours are what the keys should show; the
firmware does its own calibration (lighting.py).
"""
from __future__ import annotations

import colorsys
import math

from aula_f75.layout import GROUPS, KEYS, RECTS

from .color import RGB, hexstr, parse_color

ROLES = ("accent", "second", "third", "soft", "dim", "off")
DIRECTIONS = ("right", "down", "diagonal", "out")
MAX_STOPS = 5
MAX_NAME = 40
DISTINCT = 0.16           # OKLab distance from which two key colours are told apart at a glance
DIM = 0.16                # share of the accent the "dim" role keeps

DEFAULT = {"kind": "solid", "color": "accent"}
# id -> (name, look). The first group follows the theme, the rest are the same everywhere.
BUILTIN = {
    "theme": ("Theme", DEFAULT),
    "duo": ("Two-tone", {"kind": "zones", "zones": {
        "letters": "accent", "numbers": "accent", "function": "second", "modifiers": "second",
        "navigation": "second", "accents": "second"}}),
    "layers": ("Layers", {"kind": "zones", "zones": {
        "letters": "accent", "numbers": "soft", "function": "second", "modifiers": "second",
        "navigation": "third", "accents": "third"}}),
    "fade": ("Theme fade", {"kind": "gradient", "stops": ["accent", "second"],
                            "direction": "right"}),
    "focus": ("Focus", {"kind": "zones", "zones": {
        "letters": "accent", "numbers": "dim", "function": "dim", "modifiers": "dim",
        "navigation": "dim", "accents": "accent"}}),
    "arena": ("Arena", {"kind": "solid", "color": "dim", "keys": {
        **dict.fromkeys(("w", "a", "s", "d"), "second"),
        **dict.fromkeys(("esc", "lshift", "space", "up", "down", "left", "right"), "accent")}}),
    "white": ("White", {"kind": "solid", "color": "#FFFFFF"}),
    "sunset": ("Sunset", {"kind": "gradient", "stops": ["#FFB000", "#FF3D2E", "#C5168C"],
                          "direction": "down"}),
    "ocean": ("Ocean", {"kind": "gradient", "stops": ["#00E0C6", "#0077FF", "#3A1CFF"],
                        "direction": "diagonal"}),
    "aurora": ("Aurora", {"kind": "gradient", "stops": ["#19FF7D", "#00C2FF", "#A02BFF"],
                          "direction": "right"}),
    "candy": ("Candy", {"kind": "gradient", "stops": ["#FF2D95", "#8A5CFF", "#22D3FF"],
                        "direction": "out"}),
    "spectrum": ("Spectrum", {"kind": "gradient", "direction": "right", "stops": [
        "#FF0000", "#FFC800", "#00FF4C", "#0090FF", "#C800FF"]}),
}


# ---- colour maths ---------------------------------------------------------------------------

def _lab(rgb: RGB) -> tuple[float, float, float]:
    r, g, b = ((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
               for c in (v / 255 for v in rgb))
    lms = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
           0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
           0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    l, m, s = (v ** (1 / 3) for v in lms)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _from_lab(lab) -> RGB:
    L, a, b = lab
    l, m, s = ((L + 0.3963377774 * a + 0.2158037573 * b) ** 3,
               (L - 0.1055613458 * a - 0.0638541728 * b) ** 3,
               (L - 0.0894841775 * a - 1.2914855480 * b) ** 3)
    linear = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
              -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
              -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    return tuple(max(0, min(255, round(255 * (12.92 * c if c <= 0.0031308 else
                                              1.055 * c ** (1 / 2.4) - 0.055))))
                 for c in linear)  # type: ignore[return-value]


def distance(a: RGB, b: RGB) -> float:
    return math.dist(_lab(a), _lab(b))


def blend(a: RGB, b: RGB, t: float) -> RGB:
    """a to b, through colours that stay clear in the middle (OKLab, not RGB)."""
    return _from_lab([x + (y - x) * t for x, y in zip(_lab(a), _lab(b))])


def _turn(rgb: RGB, degrees: float) -> RGB:
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    out = colorsys.hls_to_rgb((h + degrees / 360) % 1, l, s)
    return tuple(round(c * 255) for c in out)  # type: ignore[return-value]


# ---- roles ----------------------------------------------------------------------------------

def _scale(rgb: RGB, share: float) -> RGB:
    return tuple(round(c * share) for c in rgb)  # type: ignore[return-value]


def roles(target: RGB, others: list[RGB]) -> dict[str, RGB]:
    """The theme's colours by role. `target` is what the theme shows on one-colour keys,
    `others` its further colours as LED colours.

    second is the theme colour closest to the accent that still reads as another colour, so
    large areas and fades sit well together; third is the one that stands out most, for a few
    keys. A theme with too few different colours gets a tint and a neighbouring hue instead, and
    a grey theme a darker grey and a warm white, so every look keeps its shape on every theme."""
    def apart(colour, *kept):
        return min(distance(colour, k) for k in kept)

    soft = blend(target, (255, 255, 255), 0.72)
    if apart(soft, target) < DISTINCT:
        soft = _scale(target, 0.4)
    turned = _turn(target, 38)
    if apart(turned, target) < DISTINCT / 2:         # a grey has no hue to turn
        turned = blend(target, (255, 140, 40), 0.6)
    second = min((c for c in others if apart(c, target) >= DISTINCT),
                 key=lambda c: apart(c, target), default=None)
    if second is None:
        second, soft = soft, blend(target, soft, 0.5)
    third = max((c for c in others if apart(c, target, second) >= DISTINCT),
                key=lambda c: apart(c, target, second), default=turned)
    return {"accent": target, "second": second, "third": third, "soft": soft,
            "dim": _scale(target, DIM), "off": (0, 0, 0)}


# ---- looks ----------------------------------------------------------------------------------

def _colour(value) -> str:
    if value in ROLES:
        return value
    return hexstr(parse_color(value))        # ValueError for anything else


def clean(look) -> dict:
    """A look with every field checked and colours as #RRGGBB; ValueError if it isn't one."""
    if not isinstance(look, dict):
        raise ValueError("a look must be a JSON object")
    kind = look.get("kind")
    if kind == "solid":
        out = {"kind": kind, "color": _colour(look.get("color"))}
    elif kind == "zones":
        zones = look.get("zones")
        if not isinstance(zones, dict) or set(zones) - set(GROUPS):
            raise ValueError(f"zones must be colours for {', '.join(GROUPS)}")
        out = {"kind": kind, "zones": {g: _colour(zones.get(g, "accent")) for g in GROUPS}}
    elif kind == "gradient":
        stops, direction = look.get("stops"), look.get("direction", "right")
        if not isinstance(stops, list) or not 2 <= len(stops) <= MAX_STOPS:
            raise ValueError(f"a gradient needs 2 to {MAX_STOPS} stops")
        if direction not in DIRECTIONS:
            raise ValueError(f"direction must be one of {', '.join(DIRECTIONS)}")
        out = {"kind": kind, "stops": [_colour(c) for c in stops], "direction": direction}
    else:
        raise ValueError(f"unknown kind of look {kind!r}")
    painted = look.get("keys") or {}
    if not isinstance(painted, dict) or set(painted) - set(KEYS):
        raise ValueError("keys must be colours by key name")
    if painted:
        out["keys"] = {k: _colour(painted[k]) for k in KEYS if k in painted}
    return out


def colours(look: dict) -> list[str]:
    """Every colour a look names, its main one first."""
    kind = look["kind"]
    base = ([look["color"]] if kind == "solid" else
            look["stops"] if kind == "gradient" else list(look["zones"].values()))
    return [*base, *look.get("keys", {}).values()]


def follows_theme(look: dict) -> bool:
    return any(c in ROLES and c != "off" for c in colours(look))


def main_colour(look: dict, theme: dict[str, RGB]) -> RGB:
    """The one colour that stands for the look, for the firmware's effects, which take one.
    The first that gives off enough light: a dark base would hide the effect."""
    resolved = [_resolve(c, theme) for c in colours(look)]
    return next((c for c in resolved if max(c) >= 100), resolved[0])


def _resolve(value: str, theme: dict[str, RGB]) -> RGB:
    return theme[value] if value in theme else parse_color(value)


WIDTH = max(x + w for x, _, w, _ in RECTS.values())
HEIGHT = max(y + h for _, y, _, h in RECTS.values())


def _along(direction: str, slot: int) -> float:
    """0..1: how far along the gradient the middle of this key is."""
    x, y, w, h = RECTS[slot]
    u, v = (x + w / 2) / WIDTH, (y + h / 2) / HEIGHT
    if direction == "down":
        u = v
    elif direction == "diagonal":
        u = (u + v) / 2
    elif direction == "out":
        u = math.hypot(u - 0.5, v - 0.5) / math.sqrt(0.5)
    return min(1.0, max(0.0, u))


def render(look: dict, theme: dict[str, RGB]) -> dict[int, RGB]:
    """{LED slot: colour} for all 80 keys."""
    kind = look["kind"]
    if kind == "solid":
        base = _resolve(look["color"], theme)
        out = {slot: base for slot, _ in KEYS.values()}
    elif kind == "zones":
        out = {KEYS[name][0]: _resolve(look["zones"][group], theme)
               for group, names in GROUPS.items() for name in names}
    else:
        stops = [_resolve(c, theme) for c in look["stops"]]
        out = {}
        for slot, _ in KEYS.values():
            at = _along(look["direction"], slot) * (len(stops) - 1)
            i = min(int(at), len(stops) - 2)
            out[slot] = blend(stops[i], stops[i + 1], at - i)
    for name, value in look.get("keys", {}).items():
        out[KEYS[name][0]] = _resolve(value, theme)
    return out


def sweep(look: dict) -> dict[int, float]:
    """{LED slot: 0..1}: when each key changes as this look comes on, so that the change runs
    the way the look does. A fade runs along itself: Sunset from the top down, Candy out from the
    middle. Where the look has areas of one colour, they follow each other, the largest first,
    each growing out from the middle of the keyboard. One colour everywhere: all 0."""
    if look["kind"] == "gradient":
        return _spread({slot: _along(look["direction"], slot) for slot, _ in KEYS.values()})
    areas: dict[str, list[int]] = {}
    for group, names in GROUPS.items():
        for name in names:
            value = look.get("keys", {}).get(name) or (
                look["color"] if look["kind"] == "solid" else look["zones"][group])
            areas.setdefault(value, []).append(KEYS[name][0])
    if len(areas) == 1:
        return dict.fromkeys(next(iter(areas.values())), 0.0)
    # of equally large areas, the one that has the first key goes first
    order = sorted(areas.values(), key=lambda slots: (-len(slots), min(slots)))
    return {slot: (i + at) / len(order) for i, slots in enumerate(order)
            for slot, at in _spread({s: _along("out", s) for s in slots}).items()}


def _spread(values: dict[int, float]) -> dict[int, float]:
    """The same, stretched to go from 0 to 1."""
    low, high = min(values.values()), max(values.values())
    return {k: (v - low) / (high - low) if high > low else 0.0 for k, v in values.items()}
