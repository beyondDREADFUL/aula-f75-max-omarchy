"""Paths, config file and persisted state.

What the user chose is in look.json and effect.json (and looks.json, their saved looks); what
the keyboard last showed is in state.json. A choice is written before it is applied, so a
keyboard that is unplugged shows it when it comes back.
"""
from __future__ import annotations

import fcntl
import json
import math
import os
import re
import sys
import tomllib
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from aula_f75.lighting import MODES
from aula_f75.transition import STYLES

from . import looks
from .color import hexstr, parse_color, vivid

HOME = Path.home()
THEME_DIR = HOME / ".local/state/omarchy/current/theme"
THEME_NAME_FILE = HOME / ".local/state/omarchy/current/theme.name"
CONFIG_FILE = HOME / ".config/omarchy/aula-f75/config.toml"
LOOKS_FILE = HOME / ".config/omarchy/aula-f75/looks.json"       # the user's saved looks
STATE_DIR = HOME / ".local/state/omarchy/aula-f75"
STATE_FILE = STATE_DIR / "state.json"
LOOK_FILE = STATE_DIR / "look.json"      # the current look
PIN_FILE = STATE_DIR / "pin.json"        # how a colour was kept before there were looks
EFFECT_FILE = STATE_DIR / "effect.json"
LOG_FILE = STATE_DIR / "theme.log"
DEVICES_FILE = STATE_DIR / "devices"     # connected transports, watched by the bar widget

DEFAULTS = {
    "color_mode": "theme",          # or "fixed"
    "fixed_color": "#F34820",
    "saturation_floor": 0.55,
    "saturation_gain": 0.5,
    "max_lightness": 0.54,
    "min_lightness": 0.46,
    "device_prefer": "auto",        # auto | wired | wireless
    "effect": "static",             # any lighting mode that takes a colour
    "default_brightness": 5,
    "speed": 3,
    "direction": 0,
    "transition": "wave",           # how the keys change colour over the cable: none, fade,
    "transition_time": 1.0,         #   wave or explode; seconds
    "lcd_clock": True,              # sync the LCD clock on every wired apply
    "theme_overrides": {},
}
# effects that ignore the colour and would hide the accent
NO_COLOR_EFFECTS = {"off", "custom"}
MAX_SAVED = 40            # saved looks; each adds about 1 KB to the widget's status
# words the look command takes beside an id
RESERVED = {*looks.BUILTIN, "next", "previous"}


def log(message: str) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {message}\n"
    try:
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(line)
        if LOG_FILE.stat().st_size > 256 * 1024:
            kept = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-1000:]
            LOG_FILE.write_text("\n".join(kept) + "\n", encoding="utf-8")
    except OSError:
        pass
    if os.environ.get("AULA_F75_VERBOSE") or sys.stderr.isatty():
        print(line, end="", file=sys.stderr)


def _number(value) -> float:
    number = float(value)
    if math.isnan(number):          # it would slip through min() and max()
        raise ValueError("nan is not a number")
    return number


def load_config(path: Path | None = None) -> dict:
    """The config with defaults filled in. Errors are logged, never raised: a bad config
    must not break a theme switch. Keys from v1 that no longer apply are ignored."""
    path = path or CONFIG_FILE      # looked up at call time, so tests can patch it
    config = dict(DEFAULTS)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except Exception as exc:  # noqa: BLE001
        log(f"config parse error: {exc}")
        return config
    for name in ("color", "device", "lighting", "lcd"):
        if not isinstance(data.get(name, {}), dict):
            log(f"config: {name} must be a [{name}] section; ignored")
            del data[name]
    color, device = data.get("color", {}), data.get("device", {})
    lighting, lcd = data.get("lighting", {}), data.get("lcd", {})
    try:
        for k in ("saturation_floor", "saturation_gain", "max_lightness", "min_lightness"):
            if k in color:
                config[k] = min(max(_number(color[k]), 0.0), 1.0)
        config["min_lightness"] = min(config["min_lightness"], config["max_lightness"])
        if "mode" in color:
            config["color_mode"] = str(color["mode"])
        if "fixed_color" in color:
            config["fixed_color"] = str(color["fixed_color"])
        prefer = str(device.get("prefer", "auto")).strip().lower()
        config["device_prefer"] = prefer if prefer in ("auto", "wired", "wireless") else "auto"
        effect = str(lighting.get("effect", "static")).strip().lower()
        if effect not in MODES or effect in NO_COLOR_EFFECTS:
            log(f"invalid lighting.effect {effect!r}; using static")
            effect = "static"
        config["effect"] = effect
        if "default_brightness" in lighting:
            config["default_brightness"] = min(max(int(lighting["default_brightness"]), 1), 5)
        if "speed" in lighting:
            config["speed"] = min(max(int(lighting["speed"]), 0), 5)
        if "transition" in lighting:
            style = str(lighting["transition"]).strip().lower()
            config["transition"] = style if style in STYLES else "wave"
        if "transition_time" in lighting:
            config["transition_time"] = min(max(_number(lighting["transition_time"]), 0.2), 5.0)
        if "direction" in lighting:
            config["direction"] = 1 if int(lighting["direction"]) else 0
        if "clock" in lcd:
            config["lcd_clock"] = bool(lcd["clock"])
    except (TypeError, ValueError, OverflowError) as exc:      # Overflow: int(inf)
        log(f"config value error: {exc}; using defaults for the rest")
    overrides = data.get("theme_overrides", {})
    if isinstance(overrides, dict):
        config["theme_overrides"] = {str(k): str(v) for k, v in overrides.items()}
    return config


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None


def _atomic_write(path: Path, text: str) -> None:
    """Write text to path through a unique temp file beside it (0600), so concurrent writers
    never share a temp name; the temp file is removed on error."""
    import tempfile             # slow to import, and reading the status writes nothing
    path = path.resolve()       # a symlinked dotfile stays a symlink
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


def _write_json(path: Path, data) -> None:
    _atomic_write(path, json.dumps(data, indent=2) + "\n")


_held: set[str] = set()


@contextmanager
def locked(name: str = "choices.lock"):
    """Hold a lock while files are read, changed and written: two widgets, a terminal and an
    apply can do so at once. Nesting is fine. Never held while waiting for the keyboard."""
    if name in _held:
        yield
        return
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(STATE_DIR / name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _held.add(name)
        yield
    finally:
        _held.discard(name)
        os.close(fd)


# ---- what the keyboard last showed ----------------------------------------------------------

def load_state() -> dict:
    state = _read_json(STATE_FILE)
    return state if isinstance(state, dict) else {}


def save_state(state: dict) -> None:
    _write_json(STATE_FILE, state)


def update_state(**changes) -> None:
    """Change these fields and keep the rest. With none it only rewrites the file, which is
    how the widgets learn that something else changed: this is the file they watch."""
    with locked():
        now = datetime.now().astimezone().isoformat(timespec="milliseconds")
        save_state({**load_state(), **changes, "updated_at": now})


def save_devices(transports) -> None:
    """One line, the sorted transports joined by commas, or "none". Rewritten only when it
    changes, and atomically, so the widget's file watcher wakes for real changes only."""
    text = (",".join(sorted(transports)) or "none") + "\n"
    try:
        if DEVICES_FILE.read_text(encoding="utf-8") == text:
            return
    except OSError:
        pass
    _atomic_write(DEVICES_FILE, text)


# ---- the current look -----------------------------------------------------------------------

def load_look(config: dict) -> tuple[dict, str]:
    """(look, the id it was chosen by or ""). The theme's one colour if none was chosen."""
    data = _read_json(LOOK_FILE)
    if isinstance(data, dict):
        try:
            look = looks.clean(data.get("look"))
            return look, data["id"] if isinstance(data.get("id"), str) else ""
        except ValueError as exc:
            log(f"look.json: {exc}; using the theme's colour")
    pin = _read_json(PIN_FILE)
    if isinstance(pin, dict):
        try:
            color = parse_color(pin.get("color"))
            if not pin.get("exact"):
                color = vivid(color, config)
            return {"kind": "solid", "color": hexstr(color)}, ""
        except ValueError as exc:
            log(f"pin.json: {exc}; ignored")
    return looks.clean(looks.DEFAULT), "theme"


def save_look(look: dict, look_id: str = "") -> None:
    """Make this the current look. It ends a one-off colour and replaces an old pin."""
    with locked():
        _write_json(LOOK_FILE, {"id": look_id, "look": look})
        PIN_FILE.unlink(missing_ok=True)
        update_state(picked=False)


# ---- saved looks ----------------------------------------------------------------------------

def clean_name(name) -> str:
    """A name fit to show and store, or ValueError."""
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if not name:
        raise ValueError("a look needs a name")
    if len(name) > looks.MAX_NAME:
        raise ValueError(f"a name can have {looks.MAX_NAME} characters")
    if not name.isprintable():
        raise ValueError("the name has characters that can't be shown")
    return name


def _saved_look(raw) -> dict:
    """An entry of looks.json with every field checked, or ValueError."""
    if not isinstance(raw, dict):
        raise ValueError("not an object")
    look_id, effect, speed = raw.get("id"), raw.get("effect"), raw.get("speed")
    if not isinstance(look_id, str) or not re.fullmatch(r"[a-z0-9-]{1,60}", look_id) \
            or look_id in RESERVED:
        raise ValueError(f"bad id {look_id!r}")
    if not isinstance(effect, str) or effect not in MODES or effect in NO_COLOR_EFFECTS:
        effect = "static"
    return {"id": look_id, "name": clean_name(raw.get("name")),
            "look": looks.clean(raw.get("look")),
            "effect": effect, "speed": speed if type(speed) is int and 0 <= speed <= 5 else 3,
            "rainbow": raw.get("rainbow") is True}


def _read_looks() -> tuple[list[dict], bool]:
    """(the saved looks that can be used, whether the file holds anything else)."""
    data = _read_json(LOOKS_FILE)
    raw = data.get("looks") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return [], LOOKS_FILE.exists()
    found = {}
    for entry in raw:
        try:
            entry = _saved_look(entry)
        except ValueError:
            continue
        if len(found) < MAX_SAVED:
            found.setdefault(entry["id"], entry)
    return list(found.values()), len(found) != len(raw)


def load_looks() -> list[dict]:
    return _read_looks()[0]


def _keep_copy(path: Path) -> None:
    """A copy beside the file, as NAME.bad, NAME.bad2, ... Never over an older one."""
    data, n = path.read_bytes(), 1
    while True:
        copy = path.with_name(f"{path.name}.bad{n if n > 1 else ''}")
        try:
            with copy.open("xb") as handle:
                try:
                    handle.write(data)
                    handle.flush()
                except OSError:
                    copy.unlink()
                    raise
            return
        except FileExistsError:
            n += 1


@contextmanager
def edit_looks():
    """The saved looks as a list to change in place; written back when the block ends."""
    with locked():
        saved, damaged = _read_looks()
        yield saved
        if damaged:             # the user's own work: keep what can't be read
            _keep_copy(LOOKS_FILE.resolve())
        _write_json(LOOKS_FILE, {"looks": saved})
        update_state()


def new_id(name: str, taken) -> str:
    """An id made from the name, unlike every other look's."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", plain)[:40].strip("-") or "look"
    look_id, n = base, 1
    while look_id in taken or look_id in RESERVED:
        n += 1
        look_id = f"{base}-{n}"
    return look_id


# ---- motion ---------------------------------------------------------------------------------

def _motion() -> dict:
    data = _read_json(EFFECT_FILE)
    return data if isinstance(data, dict) else {}


def effect_override() -> dict:
    """The effect and speed chosen in the widget, which take precedence over [lighting]:
    {"effect": name, "speed": 0-5, "transition": style, "rainbow": True}, a key missing when
    not chosen. The rainbow is a flag on whatever effect runs (not off or custom)."""
    data, chosen = _motion(), {}
    effect, speed, style = (data.get(k) for k in ("effect", "speed", "transition"))
    if isinstance(effect, str) and effect in MODES and effect not in NO_COLOR_EFFECTS:
        chosen["effect"] = effect
    if type(speed) is int and 0 <= speed <= 5:
        chosen["speed"] = speed
    if style in STYLES:
        chosen["transition"] = style
    if data.get("rainbow") is True:
        chosen["rainbow"] = True
    return chosen


def _save_motion(**changes) -> None:
    """Set these fields of effect.json, or remove those that are None."""
    with locked():
        data = {k: v for k, v in {**effect_override(), **changes}.items() if v is not None}
        if data == _motion():
            return
        if data:
            _write_json(EFFECT_FILE, data)
        else:
            EFFECT_FILE.unlink(missing_ok=True)


def save_transition(style: str) -> None:
    _save_motion(transition=style)


def save_speed(speed: int) -> None:
    _save_motion(speed=speed)


def save_effect(name: str | None, speed: int | None = None) -> None:
    """The effect, and its speed unless None; no name goes back to the config's for both."""
    if name is None:
        _save_motion(effect=None, speed=None)
    else:
        _save_motion(effect=name, **({} if speed is None else {"speed": speed}))


def save_rainbow(on: bool, speed: int | None = None) -> None:
    """Set or clear the rainbow flag. Turning it on with no saved effect saves the config's
    effect, so the current effect is kept. The transition and speed are kept."""
    changes = {"rainbow": True if on else None}
    if on and "effect" not in effect_override():
        changes["effect"] = load_config()["effect"]
    if speed is not None:
        changes["speed"] = speed
    _save_motion(**changes)


# ---- the theme ------------------------------------------------------------------------------

def theme_slug() -> str | None:
    try:
        return THEME_NAME_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def theme_colors() -> dict:
    return tomllib.loads((THEME_DIR / "colors.toml").read_text(encoding="utf-8"))


def theme_accent() -> tuple[str, str]:
    """(colour string, key it came from) from the active theme's colors.toml."""
    data = theme_colors()
    for key in ("accent", "blue", "magenta", "red"):
        if isinstance(data.get(key), str):
            return data[key], key
    raise RuntimeError("no usable accent colour in colors.toml")
