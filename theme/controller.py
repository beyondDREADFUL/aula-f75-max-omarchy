"""`f75ctl theme`: show the current look in the Omarchy theme's colours, and report state.

Wired apply: read page 0 of the LED table (keys Esc-F12) to learn the brightness the user
set with the keyboard's own keys, then show the look (one effect command for one colour, a
colour table for a pattern), then the LCD clock. The dongle has no read-back, so it reuses the
stored brightness.

Commands that change something write the choice first and apply after, so every apply, whoever
starts it, shows what the files say at that moment.
"""
from __future__ import annotations

import json
import math
import os
import re
import signal
import sys
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from aula_f75 import lighting, music, transition
from aula_f75.device import Busy, NotFound, Rejected, open_keyboard, present
from aula_f75.layout import KEY_SLOTS
from aula_f75.lcd import clock_payload

from . import config as cfg
from . import looks
from .color import describe, hexstr, parse_color, vivid

STATE_VERSION = 3
EXIT_SKIPPED = 3          # with --strict: no keyboard, or it is busy, so nothing was applied
VERIFY_TOLERANCE = 18      # summed channel difference; the model is within ~1 per channel
SAME_TOLERANCE = 6         # the same, to take a key for one we wrote: it reads back within 2
FEW_KEYS = 8               # a change of no more keys than this is not animated
MAX_LOOK_JSON = 16384      # all 80 keys painted, written out with spaces, is about 4 KB


class Outcome(NamedTuple):
    """How an apply ended: 0, 1 (failed) or EXIT_SKIPPED, and what to tell the user."""
    code: int = 0
    error: str = ""


def resolve_target(config: dict, color: str | None = None, exact: bool = False):
    """(target rgb, accent rgb, source). Order: explicit colour (as written with exact),
    fixed mode, a [theme_overrides] entry (used as written), the theme accent."""
    if color:
        accent = parse_color(color)
        return (accent, accent, "override-exact") if exact else (vivid(accent, config), accent,
                                                                 "override")
    if config["color_mode"] == "fixed":
        accent = parse_color(config["fixed_color"])
        return vivid(accent, config), accent, "fixed"
    text, key = cfg.theme_accent()
    accent = parse_color(text)
    slug = cfg.theme_slug()
    if slug and slug in config["theme_overrides"]:
        try:
            target = parse_color(config["theme_overrides"][slug])
            return target, accent, f"theme_override:{slug}"
        except ValueError as exc:
            cfg.log(f"invalid theme override for {slug}: {exc}")
    return vivid(accent, config), accent, key


PALETTE_KEYS = ("accent", "red", "yellow", "green", "cyan", "blue", "magenta")
NEAR_COLOUR = 60          # RGB distance below which two swatches look the same


def load_config() -> dict:
    """The config with the widget's effect and speed applied."""
    config = cfg.load_config()
    chosen = cfg.effect_override()
    config["effect_source"] = "widget" if "effect" in chosen else "config"
    config.update(chosen)
    config["rainbow"] = bool(config.get("rainbow")) and config["effect"] not in cfg.NO_COLOR_EFFECTS
    return config


def _near(a: str, b: str) -> bool:
    """True when two '#RRGGBB' colours are within NEAR_COLOUR of each other in RGB."""
    ra, rb = (tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in (a, b))
    return math.dist(ra, rb) < NEAR_COLOUR


def theme_palette(config: dict, colors: dict, first=None) -> list[tuple[str, str]]:
    """[(theme colour, LED colour)] for the theme's accent and named colours, each through
    the automatic choice, without repeating a theme or LED colour, or keeping one whose LED
    colour looks like one already kept (two near-identical swatches waste a slot). `first`
    (the theme's actual target, which a [theme_overrides] entry can set) replaces the accent's
    entry."""
    seen, out = set(), []
    if first:
        seen.update(first)
        out.append(first)
    for key in PALETTE_KEYS[1:] if first else PALETTE_KEYS:
        try:
            source = parse_color(colors[key])
        except (KeyError, ValueError):
            continue
        source, target = hexstr(source), hexstr(vivid(source, config))
        if source not in seen and target not in seen and not any(_near(target, t) for _, t in out):
            seen.update((source, target))
            out.append((source, target))
    return out


# ---- the look and its colours ---------------------------------------------------------------

def theme_roles(config: dict):
    """({role: rgb}, accent rgb, source) for the theme now. The accent role is what one-colour
    keys show; the others come from the theme's named colours."""
    target, accent, source = resolve_target(config)
    try:
        colors = cfg.theme_colors()
    except (OSError, ValueError):       # fixed mode needs no theme
        colors = {}
    palette = theme_palette(config, colors, (hexstr(accent), hexstr(target)))
    return looks.roles(target, [parse_color(led) for _, led in palette[1:]]), accent, source


class Shown:
    """A look with the theme's colours filled in."""
    once = False              # a colour chosen for now, in front of the current look

    def __init__(self, config: dict, look: dict, look_id: str = ""):
        self.look, self.id = look, look_id
        try:
            self.roles, self.accent, self.source = theme_roles(config)
        except (OSError, ValueError, RuntimeError):
            if looks.follows_theme(look):
                raise
            # its own colours need no theme, so an unreadable one doesn't matter
            self.accent = looks.main_colour(look, {"off": (0, 0, 0)})
            self.roles, self.source = looks.roles(self.accent, []), "look"
        self.keys = looks.render(look, self.roles)
        self.main = looks.main_colour(look, self.roles)
        self.pattern = len(set(self.keys.values())) > 1


def _once(config: dict, color: str, exact: bool) -> Shown:
    target, accent, source = resolve_target(config, color, exact)
    shown = Shown(config, {"kind": "solid", "color": hexstr(target)})
    shown.accent, shown.source, shown.once = accent, source, True
    return shown


def current(config: dict, state: dict | None = None) -> Shown:
    """The current look; with `state`, a colour chosen for now comes before it."""
    if state and state.get("picked") and state.get("target"):
        try:
            return _once(config, state["target"], True)
        except ValueError:
            pass                # corrupt state.json
    return Shown(config, *cfg.load_look(config))


def current_target() -> str:
    """#RRGGBB for the theme background of the music visualiser: the look's main colour."""
    return hexstr(current(load_config()).main)


def all_looks() -> list[dict]:
    """The built-in looks, then the saved ones, which carry their motion."""
    builtin = [{"id": look_id, "name": name, "builtin": True, "look": looks.clean(look),
                "effect": "", "speed": -1, "rainbow": False}
               for look_id, (name, look) in looks.BUILTIN.items()]
    entries = builtin + [{**entry, "builtin": False} for entry in cfg.load_looks()]
    return [{**e, "followsTheme": looks.follows_theme(e["look"])} for e in entries]


def look_entry(look: dict, look_id: str, entries: list[dict]) -> dict | None:
    """The built-in or saved look that `look` is: the one it was chosen by, if they are still
    the same, else the first that equals it."""
    same = [e for e in entries if e["look"] == look]
    return next((e for e in same if e["id"] == look_id), same[0] if same else None)


# ---- choosing (writes files only; apply comes after) ----------------------------------------

def _parse_look(text: str) -> dict:
    if len(text) > MAX_LOOK_JSON:
        raise ValueError("the look is too long")
    try:
        return looks.clean(json.loads(text))
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("the look is not valid JSON") from exc


def choose_look(which: str, look_id: str = "") -> None:
    """Make `which` the current look: an id, "next", "previous", or a look as JSON, with the id
    of the look it is if that isn't new. It turns
    the rainbow off. A saved look brings its motion; another keeps the effect, unless that
    would hide a pattern."""
    with cfg.locked():          # two presses of a "next" key must take two steps
        config, entry = load_config(), {}
        if which.lstrip().startswith("{"):
            look = _parse_look(which)
        else:
            entries = all_looks()
            ids = [e["id"] for e in entries]
            if which in ("next", "previous"):
                now = look_entry(*cfg.load_look(config), entries)
                step = 1 if which == "next" else -1
                at = ids.index(now["id"]) + step if now else min(step, 0)
                which = ids[at % len(ids)]
            if which not in ids:
                raise ValueError(f"no look called {which[:60]}")
            entry = entries[ids.index(which)]
            look = entry["look"]
        hidden = config["effect"] != "static" and Shown(config, look).pattern
        cfg.save_look(look, entry.get("id", look_id[:60]))
        if entry.get("effect"):
            cfg.save_effect(entry["effect"], entry["speed"])
        elif hidden:
            cfg.save_effect("static")
        cfg.save_rainbow(bool(entry.get("rainbow")))


def save_look_as(name: str) -> str:
    """Save the current look and motion under this name; returns the id. A saved look of the
    same name is replaced."""
    name = cfg.clean_name(name)
    with cfg.locked():
        config = load_config()
        look = current(config, cfg.load_state()).look
        with cfg.edit_looks() as saved:
            entry = next((e for e in saved if e["name"].casefold() == name.casefold()), None)
            if entry is None:
                if len(saved) >= cfg.MAX_SAVED:
                    raise ValueError(f"there is room for {cfg.MAX_SAVED} looks; delete one first")
                entry = {"id": cfg.new_id(name, {e["id"] for e in saved})}
                saved.append(entry)
            entry.update(name=name, look=look, effect=config["effect"], speed=config["speed"],
                         rainbow=config["rainbow"])
        cfg.save_look(look, entry["id"])
    return entry["id"]


def _saved_entry(saved: list[dict], look_id: str) -> dict:
    if look_id in looks.BUILTIN:
        raise ValueError("a built-in look can't be changed")
    entry = next((e for e in saved if e["id"] == look_id), None)
    if entry is None:
        raise ValueError(f"no saved look called {look_id[:60]}")
    return entry


def rename_look(look_id: str, name: str) -> None:
    """The id stays, so a key binding goes on working."""
    name = cfg.clean_name(name)
    with cfg.edit_looks() as saved:
        entry = _saved_entry(saved, look_id)
        if any(e is not entry and e["name"].casefold() == name.casefold() for e in saved):
            raise ValueError(f"there is already a look called {name}")
        entry["name"] = name


def delete_look(look_id: str) -> None:
    with cfg.edit_looks() as saved:
        saved.remove(_saved_entry(saved, look_id))


def pinned(look: dict) -> str | None:
    """#RRGGBB if the look is a single colour of the user's own, which is what a pin was."""
    own = look["kind"] == "solid" and "keys" not in look and not looks.follows_theme(look)
    return look["color"] if own else None


def forget_colour() -> None:
    """Back to the theme's look if the current one is a pin; any other look stays."""
    with cfg.locked():
        if pinned(cfg.load_look(load_config())[0]):
            cfg.save_look(looks.clean(looks.DEFAULT), "theme")


def choose_theme() -> None:
    """The theme's one colour, without the rainbow. The effect, speed and transition stay."""
    with cfg.locked():
        cfg.save_look(looks.clean(looks.DEFAULT), "theme")
        cfg.save_rainbow(False)


# ---- music ----------------------------------------------------------------------------------

def proc_start_time(pid: int) -> str | None:
    """Field 22 of /proc/PID/stat (start time in ticks), or None. The comm field (2) may
    hold spaces and parentheses, so split after the last ')': field 22 is index 19 then."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        return text[text.rindex(")") + 1:].split()[19]
    except (OSError, ValueError, IndexError):
        return None


def music_pid() -> int | None:
    """The pid of the visualiser started by the widget, if it runs. music.pid holds `PID
    STARTTIME`; both must match the live process (so a reused pid is not mistaken for it) and
    its command line must be f75ctl music. A bare `PID` (older file) is accepted only through
    the command line check."""
    try:
        fields = (cfg.STATE_DIR / "music.pid").read_text().split()
        pid = int(fields[0])
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError, IndexError):
        return None
    if len(fields) > 1 and fields[1] != proc_start_time(pid):
        return None
    return pid if b"f75ctl" in cmdline and b"music" in cmdline else None


def music_following_theme() -> int | None:
    """The pid of the visualiser if it shows the theme colour behind the bars."""
    try:
        background = (cfg.STATE_DIR / "music.background").read_text().strip()
    except (OSError, ValueError):
        return None
    return music_pid() if background == "theme" else None


# ---- apply ----------------------------------------------------------------------------------

def _pack(keys: dict) -> str:
    """The colours of the 80 keys in slot order as hex digits, or just one if all are equal."""
    colours = [hexstr(keys[slot])[1:] for slot in KEY_SLOTS]
    return colours[0] if len(set(colours)) == 1 else "".join(colours)


def shown_keys(state: dict) -> dict | None:
    """{slot: rgb} the keyboard showed after the last apply, or None if it showed an effect or
    the rainbow, which have no colours to start from or compare with."""
    text, rgb = state.get("keys"), state.get("target_rgb")
    if "keys" not in state and state.get("effect", "static") == "static" \
            and not state.get("rainbow") and isinstance(rgb, list) \
            and all(isinstance(c, int) for c in rgb):
        text = "".join(f"{c:02x}" for c in rgb)     # version 2 knew only one-colour keys
    if not isinstance(text, str) or not re.fullmatch(r"([0-9A-Fa-f]{6}|[0-9A-Fa-f]{480})", text):
        return None
    if len(text) == 6:
        text *= len(KEY_SLOTS)
    return {slot: tuple(bytes.fromhex(text[i * 6:i * 6 + 6])) for i, slot in enumerate(KEY_SLOTS)}


def _table(entries) -> dict:
    """{slot: rgb} for the keys among the entries of kb.read_table."""
    return {e[0]: e[1:] for e in entries if e[0] in KEY_SLOTS}


def _dominant(entries):
    values = [rgb for rgb in _table(entries).values() if any(rgb)]
    if not values:
        return None, 0
    value, count = Counter(values).most_common(1)[0]
    return value, count / len(values)


def live_brightness(kb, shown: dict | None, fallback: int) -> int:
    """The brightness level the keys are showing now, from page 0 of the table, if it holds
    the colours we last set; else fallback."""
    if shown is None:
        return fallback
    return lighting.infer_level(_table(kb.read_table(pages=1)), shown) or fallback


def verify(kb, keys: dict, brightness: int) -> bool:
    stored = _table(kb.read_table())
    return lighting.share_shown(stored, keys, brightness, VERIFY_TOLERANCE) >= 0.95


class _Plan:
    """What this apply should show, from the files as they are now."""

    def __init__(self, args):
        self.config = config = load_config()
        self.state = state = cfg.load_state()
        self.theme = cfg.theme_slug() or args.theme or state.get("theme") or "unknown"
        if args.color and (args.dry_run or not args.pin):    # a pinned one is the look by now
            look = _once(config, args.color, args.exact)
        else:
            look = current(config, state if args.keep_picked else None)
        self.picked = look.once
        # only a still keyboard shows the look's pattern; effects take its main colour
        still = config["effect"] == "static" and not config["rainbow"]
        self.keys = look.keys if still else None
        self.pattern = still and look.pattern
        self.sweep = looks.sweep(look.look)     # which way a change to it runs
        self.target = look.keys[KEY_SLOTS[0]] if still and not look.pattern else look.main
        self.accent, self.source = look.accent, look.source
        self.summary = (f"theme={self.theme} accent={hexstr(self.accent)} ({self.source}) "
                        f"target={hexstr(self.target)} {describe(self.target)}"
                        + (f" look={look.id or look.look['kind']}" if look.id != "theme" else ""))


def _record_devices() -> None:
    # udev runs apply on every plug and unplug; the widget watches this file
    try:
        cfg.save_devices(present())
    except OSError as exc:
        cfg.log(f"could not write {cfg.DEVICES_FILE}: {exc}")


def _hand_to_music(plan) -> bool:
    """True if the music visualiser took the new colour."""
    if not plan.picked and (pid := music_following_theme()):
        # music holds the keyboard: have it reload the background colour between frames,
        # instead of waiting 15 s for the lock; it applies the look itself when it stops
        try:
            os.kill(pid, signal.SIGHUP)
            cfg.log(f"{plan.summary} result=music background")
            return True
        except OSError:
            pass
    return False


def _open_logged(plan):
    """The open keyboard, or the Outcome when it can't be opened (logged)."""
    try:
        return open_keyboard(plan.config["device_prefer"])
    except NotFound as exc:
        cfg.log(f"{plan.summary} result=skipped ({exc})")
        return Outcome(EXIT_SKIPPED, "keyboard not connected")
    except Busy:
        # music mode or f75ctl holds the keyboard; they hand back with `apply` when done
        cfg.log(f"{plan.summary} result=deferred (keyboard busy)")
        return Outcome(EXIT_SKIPPED, "keyboard busy")
    except OSError as exc:
        # e.g. no access to the hidraw node before the 'aula' group applies
        cfg.log(f"{plan.summary} result=failed ({exc})")
        return Outcome(1, "no access to the keyboard" if isinstance(exc, PermissionError)
                       else "keyboard apply failed")


def stored_brightness(state: dict, config: dict) -> int:
    try:
        level = int(state.get("brightness", config["default_brightness"]))
    except (TypeError, ValueError, OverflowError):
        level = config["default_brightness"]      # corrupt state.json
    return min(max(level, 1), 5)


def _choose_brightness(args, kb, state, config) -> int:
    stored = stored_brightness(state, config)
    if args.brightness is not None:
        return min(max(args.brightness, 1), 5)
    # Only still colours can be read back: an animated effect shows the keys dimmed part of
    # the time, which would read as a lower level. See shown_keys
    if config["rainbow"] or args.stored_brightness or kb.transport != "wired":
        return stored
    try:
        return live_brightness(kb, shown_keys(state), stored)
    except Rejected as exc:
        cfg.log(f"could not read the brightness, using {stored}: {exc}")
        return stored


def _holds_table(args, kb, plan) -> bool:
    """Whether the keyboard still holds this pattern's table, so that a new brightness needs
    only the effect. The state must say we wrote it, and the keys must show it right now: after
    a replug, the keyboard's own Fn keys or another program they don't. Page 0 has only Esc and
    F1-F12, so f75ctl's own table commands also clear the mark (see cli.py). The dongle can't
    be asked, so it always gets the table."""
    if (args.brightness is None or kb.transport != "wired" or plan.state.get("table") is not True
            or shown_keys(plan.state) != plan.keys):
        return False
    try:
        stored = _table(kb.read_table(pages=1))
    except Rejected:
        return False
    level = lighting.infer_level(stored, plan.keys)
    return level is not None and lighting.share_shown(stored, plan.keys, level,
                                                      SAME_TOLERANCE) == 1


def _write(args, kb, plan, brightness) -> str:
    """Show the plan (through a transition where possible), set the clock and verify.
    Returns the verify result: "n/a", "skipped", "True" or "False"."""
    config, old = plan.config, shown_keys(plan.state)
    effect = (lighting.pattern(brightness) if plan.pattern else
              lighting.Effect(config["effect"], None if config["rainbow"] else plan.target,
                              brightness, config["speed"], config["direction"],
                              rainbow=config["rainbow"]))
    changed = sum(old[s] != plan.keys[s] for s in old) if old and plan.keys else 0
    # Starting a stream of live frames darkens all the keys for a moment. That is fine once for
    # a new look, but not at every stroke of a brush, so edits are written without animation.
    if changed > FEW_KEYS and not args.edit and kb.transport == "wired":
        transition.run(kb, old, plan.keys, effect, config["transition"],
                       config["transition_time"], plan.sweep)
    elif plan.pattern and _holds_table(args, kb, plan):
        kb.light(effect)
    else:
        if (kb.transport != "wired" and plan.pattern and changed > FEW_KEYS and not args.edit
                and len(set(old.values())) > 1):
            # The dongle takes 0.7 s for a table, and a table that is showing changes row by row
            # meanwhile. Behind one colour it can't be seen, and then all the keys change at once.
            kb.light(lighting.Effect("static", plan.target, brightness))
        transition.show(kb, plan.keys, effect)
    if kb.transport != "wired":
        return "n/a"
    if config["lcd_clock"] and not args.edit:       # it would add a third to every stroke
        kb.set_clock(clock_payload())
    if args.verify and plan.keys:
        return str(verify(kb, plan.keys, brightness))
    return "skipped"


def _save_and_log(kb, plan, brightness, verified):
    config = plan.config
    cfg.update_state(
        version=STATE_VERSION, theme=plan.theme, accent=hexstr(plan.accent),
        accent_source=plan.source, target=hexstr(plan.target), target_rgb=list(plan.target),
        keys=_pack(plan.keys) if plan.keys else "", table=plan.pattern,
        brightness=brightness, effect=config["effect"], rainbow=config["rainbow"],
        picked=plan.picked,       # a colour chosen for now: effect, speed and brightness keep it
        transport=kb.transport, device_path=kb.path)
    cfg.log(f"{plan.summary} brightness={brightness} effect={config['effect']} "
            f"transport={kb.transport} verified={verified} result=ok")


def apply(args) -> Outcome:
    """Show what the files (and args, see build_parser) say. Every way this can end is logged."""
    try:
        if args.color:
            parse_color(args.color)     # before it replaces the rainbow or the look
        if not args.dry_run:
            _record_devices()
            if args.color:
                cfg.save_rainbow(False)     # a colour picked on purpose replaces the rainbow
                if args.pin:
                    target, _, _ = resolve_target(load_config(), args.color, args.exact)
                    cfg.save_look({"kind": "solid", "color": hexstr(target)})
        plan = _Plan(args)
    except (ValueError, OSError, RuntimeError) as exc:
        cfg.log(f"apply failed: {exc}")
        return Outcome(1, "could not read the theme colour")
    if args.dry_run:
        print(plan.summary)
        return Outcome()
    if _hand_to_music(plan):
        return Outcome()
    kb = _open_logged(plan)
    if isinstance(kb, Outcome):
        return kb
    try:
        with kb:
            # another apply may have run while this one waited for the keyboard: a look,
            # effect or brightness it set must not be undone by what was read before
            plan = _Plan(args)
            brightness = _choose_brightness(args, kb, plan.state, plan.config)
            try:
                verified = _write(args, kb, plan, brightness)
            except BaseException:
                if plan.state.get("table"):
                    cfg.update_state(table=False)       # it may hold half of the new one
                raise
            _save_and_log(kb, plan, brightness, verified)
    except NotFound as exc:         # the dongle is in, but the keyboard is off or on another mode
        cfg.log(f"{plan.summary} transport={kb.transport} result=skipped ({exc})")
        return Outcome(EXIT_SKIPPED, "keyboard not connected")
    except (Rejected, OSError, ValueError, RuntimeError) as exc:
        cfg.log(f"{plan.summary} transport={kb.transport} result=failed ({exc})")
        return Outcome(1, "keyboard apply failed")
    if verified == "False":
        return Outcome(1, "the keys don't show the new colours")
    if args.unpin and not args.pin:
        forget_colour()         # only now: a failed apply keeps the old colour
        if plan.picked:
            cfg.update_state(picked=True)       # it is still on the keys
    return Outcome()


def reapply(**changes) -> Outcome:
    """`f75ctl theme apply` with these arguments changed."""
    args = build_parser().parse_args(["apply"])
    vars(args).update(changes)
    return apply(args)


def set_speed(speed: int) -> Outcome:
    cfg.save_speed(speed)
    if load_config()["effect"] == "static":     # it has no speed: nothing to show
        cfg.update_state()
        return Outcome()
    return reapply(keep_picked=True)


def set_brightness(level: int) -> Outcome:
    level = min(max(level, 1), 5)
    cfg.update_state(brightness=level)
    return reapply(brightness=level, keep_picked=True)


# ---- commands -------------------------------------------------------------------------------

def _exit(args, outcome: Outcome) -> int:
    """A missing keyboard or a busy one returns 0, which the theme hook and the systemd service
    rely on; with --strict, EXIT_SKIPPED."""
    return 0 if outcome.code == EXIT_SKIPPED and not args.strict else outcome.code


def cmd_apply(args) -> int:
    return _exit(args, apply(args))


def cmd_look(args) -> int:
    if args.look is None:
        config = load_config()
        look, look_id = cfg.load_look(config)
        entry = look_entry(look, look_id, all_looks())
        print(entry["id"] if entry else json.dumps(look))
        return 0
    choose_look(args.look)
    return _exit(args, reapply())


def cmd_looks(args) -> int:
    entries = all_looks()
    if args.json:
        print(json.dumps(entries))
        return 0
    now = look_entry(*cfg.load_look(load_config()), entries)
    width = max(len(e["id"]) for e in entries)
    for e in entries:
        motion = f"  ({'rainbow ' * e['rainbow']}{e['effect']} {e['speed']})"
        print(f"{'*' if e is now else ' '} {e['id']:<{width}}  {e['name']}"
              + ("" if e["builtin"] else motion))
    return 0


def cmd_save_look(args) -> int:
    print(save_look_as(args.name))
    return 0


def cmd_rename_look(args) -> int:
    rename_look(args.id, args.name)
    return 0


def cmd_delete_look(args) -> int:
    delete_look(args.id)
    return 0


def cmd_set_effect(args) -> int:
    cfg.save_effect(None if args.effect == "default" else args.effect, args.speed)
    return _exit(args, reapply(keep_picked=True))


def cmd_set_speed(args) -> int:
    return _exit(args, set_speed(args.speed))


def cmd_set_rainbow(args) -> int:
    cfg.save_rainbow(args.state == "on", args.speed)
    return _exit(args, reapply(keep_picked=True))


def cmd_reset(args) -> int:
    choose_theme()
    return _exit(args, reapply())


def choices() -> dict:
    """The names the widget offers, from the library's own lists."""
    return {"effects": [m for m in lighting.MODES if m not in cfg.NO_COLOR_EFFECTS],
            "bars": [b for b in music.BAR_COLORS if b != "off"],
            "backgrounds": ["off", "theme", *[b for b in music.BACKGROUNDS if b != "off"]]}


def cmd_choices(args) -> int:
    print(json.dumps(choices()))
    return 0


def cmd_palette(args) -> int:
    colors = cfg.theme_colors()
    config = cfg.load_config()
    target, accent, _ = resolve_target(config)
    for source, led in theme_palette(config, colors, (hexstr(accent), hexstr(target))):
        print(source, led)
    return 0


def cmd_set_transition(args) -> int:
    cfg.save_transition(args.style)
    cfg.update_state()
    return 0


def cmd_unpin(args) -> int:
    forget_colour()
    return 0


def cmd_set_brightness(args) -> int:
    return _exit(args, set_brightness(args.brightness))


def cmd_read(args) -> int:
    with open_keyboard(cfg.load_config()["device_prefer"]) as kb:
        entries = kb.read_table()
    print(f"device={kb.path} transport={kb.transport} slots={len(entries)}")
    for start in range(0, len(entries), 16):
        print(f"{start:3d}: " + " ".join(f"{s}:{r:02x}{g:02x}{b:02x}"
                                         for s, r, g, b in entries[start:start + 16]))
    return 0


def _read_keys(config):
    with open_keyboard(config["device_prefer"]) as kb:
        return _dominant(kb.read_table())


def cmd_status(args) -> int:
    config, state = load_config(), cfg.load_state()
    try:
        target, accent, source = resolve_target(config)
    except Exception as exc:  # noqa: BLE001
        if args.json:
            print(json.dumps({"error": str(exc)}))
        else:
            print(f"theme error: {exc}", file=sys.stderr)
        return 1
    look, look_id = cfg.load_look(config)
    entry = look_entry(look, look_id, all_looks())
    look_id, pin = entry["id"] if entry else "", pinned(look)
    devices = sorted(present())
    if args.json:
        status = {
            "theme": cfg.theme_slug() or "unknown", "theme_dir": str(cfg.THEME_DIR),
            "look": look, "look_id": look_id, "pin": pin and {"color": pin, "exact": True},
            "accent": hexstr(accent), "accent_source": source,
            "target": hexstr(target), "target_description": describe(target),
            "effect": config["effect"], "effect_source": config["effect_source"],
            "rainbow": config["rainbow"],
            "speed": config["speed"], "transition": config["transition"],
            "transition_time": config["transition_time"], "devices": devices,
            "config": {"direction": config["direction"], "prefer": config["device_prefer"],
                       "lcd_clock": config["lcd_clock"],
                       "theme_overrides": len(config["theme_overrides"])},
            "state": {k: state.get(k) for k in ("brightness", "transport", "target", "effect")},
        }
        if args.read_table:
            stored, share = _read_keys(config)
            status["keys"] = {"color": hexstr(stored) if stored else None, "share": share}
        print(json.dumps(status))
        return 0
    print(f"theme: {cfg.theme_slug() or 'unknown'} ({cfg.THEME_DIR})")
    print(f"look: {look_id or json.dumps(look)}")
    if pin:
        print(f"pin: {pin} exact (overrides the theme)")
    print(f"accent: {hexstr(accent)} ({source})")
    print(f"target: {hexstr(target)} {describe(target)}")
    print(f"effect: {config['effect']} ({config['effect_source']})")
    print(f"rainbow: {'on' if config['rainbow'] else 'off'}")
    print(f"speed: {config['speed']}")
    print(f"transition: {config['transition']} {config['transition_time']:g}s")
    print(f"devices: {','.join(devices) or 'none'}")
    print(f"config: direction={config['direction']} prefer={config['device_prefer']} "
          f"lcd_clock={config['lcd_clock']} theme_overrides={len(config['theme_overrides'])}")
    print(f"state: brightness={state.get('brightness', '?')} transport={state.get('transport', '?')} "
          f"target={state.get('target', '?')} effect={state.get('effect', '?')}")
    if args.read_table:
        stored, share = _read_keys(config)
        print(f"keys now: {hexstr(stored) if stored else 'off'} ({share:.0%} of lit keys)")
    return 0


def build_parser():
    import argparse             # slow to import, and the widget's status has no use for it
    p = argparse.ArgumentParser(prog="f75ctl theme",
                                description="Show a look on an AULA F75 Max, in the colours "
                                "of the active Omarchy theme.")
    sub = p.add_subparsers(dest="command", required=True)
    strict = argparse.ArgumentParser(add_help=False)
    strict.add_argument("--strict", action="store_true",
                        help=f"exit {EXIT_SKIPPED} when nothing was applied because the keyboard "
                        "is missing or busy (default: 0, which the hook and service rely on)")
    a = sub.add_parser("apply", help="show the current look", parents=[strict])
    a.add_argument("theme", nargs="?", help="theme name for logging")
    a.add_argument("--dry-run", action="store_true", help="print the target colour only")
    a.add_argument("--color", help="show this colour until the next theme change")
    a.add_argument("--exact", action="store_true", help="with --color, use it as written")
    a.add_argument("--pin", action="store_true",
                   help="with --color, keep it as the look, across theme changes")
    a.add_argument("--unpin", action="store_true",
                   help="afterwards, forget a colour kept with --pin (not with --pin)")
    a.add_argument("--brightness", type=int, help="force a brightness level 1-5")
    a.add_argument("--stored-brightness", action="store_true",
                   help="use the last applied brightness instead of reading it from the keys")
    a.add_argument("--verify", action="store_true", help="read the keys back afterwards (wired)")
    # keep_picked: a colour chosen for now survives a change of motion or brightness.
    # edit: the look is being edited in the panel (see _write)
    a.set_defaults(func=cmd_apply, keep_picked=False, edit=False)
    k = sub.add_parser("look", help="show a look and keep it (no argument: print the current "
                       "one)", parents=[strict])
    k.add_argument("look", nargs="?", metavar="ID|JSON|next|previous",
                   help="a look from `looks`, or a look object")
    k.set_defaults(func=cmd_look)
    k = sub.add_parser("looks", help="list the built-in and saved looks (* = current)")
    k.add_argument("--json", action="store_true")
    k.set_defaults(func=cmd_looks)
    k = sub.add_parser("save-look", help="save the current look and motion; prints its id")
    k.add_argument("name")
    k.set_defaults(func=cmd_save_look)
    k = sub.add_parser("rename-look", help="rename a saved look (the id stays)")
    k.add_argument("id")
    k.add_argument("name")
    k.set_defaults(func=cmd_rename_look)
    k = sub.add_parser("delete-look", help="delete a saved look")
    k.add_argument("id")
    k.set_defaults(func=cmd_delete_look)
    e = sub.add_parser("set-effect", help="show the look's main colour as this effect and apply "
                       "(\"default\" returns to the config's effect)", parents=[strict])
    e.add_argument("effect", choices=["default", *[m for m in lighting.MODES
                                                   if m not in cfg.NO_COLOR_EFFECTS]])
    e.add_argument("--speed", type=int, choices=range(6), help="effect speed 0-5")
    e.set_defaults(func=cmd_set_effect)
    v = sub.add_parser("set-speed", help="effect speed 0-5, and apply", parents=[strict])
    v.add_argument("speed", type=int, choices=range(6))
    v.set_defaults(func=cmd_set_speed)
    r = sub.add_parser("set-rainbow", help="turn the firmware's rainbow flag on or off for the "
                       "current effect, and apply", parents=[strict])
    r.add_argument("state", choices=["on", "off"])
    r.add_argument("--speed", type=int, choices=range(6), help="effect speed 0-5")
    r.set_defaults(func=cmd_set_rainbow)
    t = sub.add_parser("set-transition", help="how the keys change colour over the cable")
    t.add_argument("style", choices=transition.STYLES)
    t.set_defaults(func=cmd_set_transition)
    sub.add_parser("palette", help="the theme's colours as the keys would show them").set_defaults(
        func=cmd_palette)
    sub.add_parser("reset", help="back to the theme's one colour, without the rainbow",
                   parents=[strict]).set_defaults(func=cmd_reset)
    c = sub.add_parser("choices", help="the effect, bar and background names (JSON)")
    c.add_argument("--json", action="store_true", help="accepted for clarity; always JSON")
    c.set_defaults(func=cmd_choices)
    sub.add_parser("unpin", help="forget a colour kept with --pin (does not apply)").set_defaults(
        func=cmd_unpin)
    sub.add_parser("read", help="dump the live LED table (wired)").set_defaults(func=cmd_read)
    s = sub.add_parser("status", help="show theme, target and state")
    s.add_argument("--read-table", action="store_true", help="also read the keys (wired)")
    s.add_argument("--json", action="store_true", help="print one JSON object (for the bar widget)")
    s.set_defaults(func=cmd_status)
    b = sub.add_parser("set-brightness", help="set brightness 1-5 and reapply", parents=[strict])
    b.add_argument("brightness", type=int)
    b.set_defaults(func=cmd_set_brightness)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (NotFound, Busy, Rejected, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    except (ValueError, RuntimeError) as exc:      # includes tomllib.TOMLDecodeError
        print(f"f75ctl theme: {exc}", file=sys.stderr)
        return 1
