"""Animated changes from one set of key colours to another, streamed as live frames (cable
only).

Order matters (seen on the keyboard): the first frame shows the old colours so the keyboard
displays live frames, then the new state (a static effect, or a colour table and the effect
that shows it) is set at live-frame pacing so it fits between two frames, then the animation
runs. When the frames stop, the keyboard is already on the new state, so neither end flashes.
Setting it at the normal 35 ms pacing, or after the animation, showed the new or the old
colour for a moment.
"""
from __future__ import annotations

import math
import time

from .device import Rejected
from .layout import COLS, POS, ROWS
from .lighting import Effect, calibrate, color_table

STYLES = ["none", "fade", "wave", "explode"]
FPS = 20
EDGE = 0.25          # width of the soft edge of a sweep, as a share of the sweep


def delay(style: str, slot: int) -> float:
    """0..1: how far into the sweep this key starts changing, for a sweep that isn't told."""
    row, col = POS[slot]
    if style == "wave":                      # left to right
        return col / (COLS - 1)
    if style == "explode":                   # out from the middle
        cx, cy = (COLS - 1) / 2, (ROWS - 1) / 2
        return math.hypot((col - cx) / cx, (row - cy) / cy) / math.sqrt(2)
    return 0.0


def delays(style: str, path=None) -> dict[int, float] | None:
    """{slot: 0..1} for a transition, or None when all keys change together. A wave follows
    `path`, the way the new colours run ({slot: 0..1}); without one it goes left to right. A
    path that is the same everywhere (one colour) has no way to run, so the keys fade."""
    if style == "wave" and path:
        return path if len(set(path.values())) > 1 else None
    return {s: delay(style, s) for s in POS} if style in ("wave", "explode") else None


def mix(start: float | None, t: float, old, new) -> tuple[int, int, int]:
    """The colour of a key at time t (0..1) of the transition; start is its delay."""
    k = t if start is None else (t * (1 + EDGE) - start) / EDGE
    k = min(1.0, max(0.0, k))
    k = k * k * (3 - 2 * k)                  # smoothstep
    return tuple(round(a + (b - a) * k) for a, b in zip(old, new))


def show(kb, new, effect: Effect, **pacing) -> None:
    """Show `effect`; the custom one with `new` ({slot: rgb}) as its table."""
    if effect.mode == "custom":
        kb.key_colors(color_table(new), effect.brightness, **pacing)
    else:
        kb.light(effect, **pacing)


def run(kb, old, new, effect: Effect, style: str = "wave", seconds: float = 1.0,
        path=None) -> None:
    """Change the keys from `old` to `new` ({slot: rgb}, every key) with an animation, ending
    on `effect`, which should show `new` (see show). path: see delays. kb must be wired; style
    "none" just sets the effect."""
    if style == "none" or kb.transport != "wired":
        show(kb, new, effect)
        return
    level = effect.brightness
    n = max(2, round(seconds * FPS))
    starts = delays(style, path) or {}
    try:
        kb.frame({s: calibrate(old[s], level) for s in POS})
        show(kb, new, effect, fast=True)
        for i in range(n + 1):
            start = time.time()
            kb.frame({s: calibrate(mix(starts.get(s), i / n, old[s], new[s]), level) for s in POS})
            time.sleep(max(0, 1 / FPS - (time.time() - start)))
    except Rejected:
        show(kb, new, effect)       # with its retries; the colours matter, not the animation
