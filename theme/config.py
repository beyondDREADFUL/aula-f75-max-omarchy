"""Paths, config file and persisted state."""
from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import tomllib
from datetime import datetime
from pathlib import Path

from aula_f75.lighting import MODES
from aula_f75.transition import STYLES

HOME = Path.home()
THEME_DIR = HOME / ".local/state/omarchy/current/theme"
THEME_NAME_FILE = HOME / ".local/state/omarchy/current/theme.name"
CONFIG_FILE = HOME / ".config/omarchy/aula-f75/config.toml"
STATE_DIR = HOME / ".local/state/omarchy/aula-f75"
STATE_FILE = STATE_DIR / "state.json"
PIN_FILE = STATE_DIR / "pin.json"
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
    except (OSError, ValueError):
        return None


def _atomic_write(path: Path, text: str) -> None:
    """Write text to path through a unique temp file in STATE_DIR (0600), so concurrent
    writers never share a temp name; the temp file is removed on error."""
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(dir=STATE_DIR, prefix=path.name + ".", suffix=".tmp")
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


def load_state() -> dict:
    state = _read_json(STATE_FILE)
    return state if isinstance(state, dict) else {}


def save_state(state: dict) -> None:
    _write_json(STATE_FILE, state)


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


def load_pin() -> dict | None:
    """The pinned colour, if any: {"color": "#RRGGBB", "exact": bool}."""
    pin = _read_json(PIN_FILE)
    if isinstance(pin, dict) and isinstance(pin.get("color"), str):
        return {"color": pin["color"], "exact": bool(pin.get("exact"))}
    return None


def save_pin(color: str, exact: bool) -> None:
    _write_json(PIN_FILE, {"color": color, "exact": exact})


def clear_pin() -> None:
    PIN_FILE.unlink(missing_ok=True)


def effect_override() -> dict:
    """The effect and speed chosen in the widget, which take precedence over [lighting]:
    {"effect": name, "speed": 0-5, "transition": style, "rainbow": True}, a key missing when
    not chosen. The rainbow is a flag on whatever effect runs (not off or custom)."""
    data = _read_json(EFFECT_FILE)
    if not isinstance(data, dict):
        return {}
    chosen = {}
    if data.get("effect") in MODES and data["effect"] not in NO_COLOR_EFFECTS:
        chosen["effect"] = data["effect"]
    if isinstance(data.get("speed"), int) and 0 <= data["speed"] <= 5:
        chosen["speed"] = data["speed"]
    if data.get("transition") in STYLES:
        chosen["transition"] = data["transition"]
    if data.get("rainbow") is True:
        chosen["rainbow"] = True
    return chosen


def save_transition(style: str) -> None:
    """Store the widget's transition style, keeping its effect choice."""
    data = _read_data()
    data["transition"] = style
    _write_json(EFFECT_FILE, data)


def _store(data: dict) -> None:
    if data:
        _write_json(EFFECT_FILE, data)
    else:
        EFFECT_FILE.unlink(missing_ok=True)


def _read_data() -> dict:
    data = _read_json(EFFECT_FILE)
    return data if isinstance(data, dict) else {}


def clear_rainbow() -> None:
    """Turn the rainbow off. The effect, speed and transition stay."""
    data = _read_data()
    if data.pop("rainbow", None) is not None:
        _store(data)


def save_rainbow(on: bool, speed: int | None = None) -> None:
    """Set or clear the rainbow flag. Turning it on with no saved effect saves the config's
    effect, so the current effect is kept. The transition and speed are kept."""
    data = _read_data()
    if on:
        data["rainbow"] = True
        if data.get("effect") not in MODES or data["effect"] in NO_COLOR_EFFECTS:
            data["effect"] = load_config()["effect"]
    else:
        data.pop("rainbow", None)
    if speed is not None:
        data["speed"] = min(max(int(speed), 0), 5)
    _store(data)


def save_effect(name: str | None, speed: int | None = None) -> None:
    """Store the widget's effect (and speed), or None to go back to the config. The
    transition choice and the rainbow flag are kept."""
    old = effect_override()
    data = {}
    if name is not None:
        data["effect"] = name
        if speed is not None:
            data["speed"] = min(max(int(speed), 0), 5)
        elif "speed" in old:
            data["speed"] = old["speed"]       # changing the effect keeps the chosen speed
    if old.get("rainbow"):
        data["rainbow"] = True
    if "transition" in old:
        data["transition"] = old["transition"]
    _store(data)


def theme_slug() -> str | None:
    try:
        return THEME_NAME_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def theme_accent() -> tuple[str, str]:
    """(colour string, key it came from) from the active theme's colors.toml."""
    data = tomllib.loads((THEME_DIR / "colors.toml").read_text(encoding="utf-8"))
    for key in ("accent", "blue", "magenta", "red"):
        if isinstance(data.get(key), str):
            return data[key], key
    raise RuntimeError("no usable accent colour in colors.toml")
