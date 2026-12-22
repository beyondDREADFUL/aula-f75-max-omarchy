"""The bar widget's helper (bin/aula-f75): one command, one line of JSON.

    status                              everything the panel shows
    look ID | look JSON [ID]            show a built-in or saved look, or this look object, which
                                        may be the one with that id without its motion
    save NAME | rename ID NAME | delete ID      saved looks
    effect NAME [SPEED] | rainbow on|off | speed 0-5 | transition STYLE | brightness 1-5
    reset                               the theme's one colour, without the rainbow
    music start|stop|toggle [--bars NAME] [--background NAME]
    battery                             {"ok": true, "percent": N}

A command that changes something answers with the full status, or {"ok": false, "error": ...}
and exit code 1. The work is done by controller.py; this file checks the input, runs the music
visualiser and puts the status together.
"""
from __future__ import annotations

import json
import os
import re
import signal
import sys
import time
from pathlib import Path

from aula_f75 import music
from aula_f75.device import Busy, NotFound, Rejected
from aula_f75.layout import KEY_SLOTS
from aula_f75.transition import STYLES

from . import config as cfg
from . import controller, looks
from .color import hexstr

# the panel's still picture of the bars: a level for each column
SAMPLE = (.35, .8, .95, .7, .5, .62, .9, .75, .4, .3, .55, .7, .45, .25, .15)
# these would wait for the keyboard while music holds it, and "music stop" behind them
NOT_DURING_MUSIC = ("effect", "rainbow", "speed", "brightness", "reset")


class Failed(Exception):
    """The command did not work; the message is for the user."""


# ---- status ---------------------------------------------------------------------------------

def _keys(colours: dict) -> list[str]:
    return [hexstr(colours[slot])[1:] for slot in KEY_SLOTS]


def _music_status(main: str, choices: dict) -> dict:
    bars, background = _music_choice(choices)
    options = music.Options(bars=bars, background=main[1:] if background == "theme" else background)
    return {"on": controller.music_pid() is not None, "bars": bars, "background": background,
            "keys": _keys(music.bars_frame(SAMPLE, options))}


def status() -> dict:
    config, state = controller.load_config(), cfg.load_state()
    try:
        shown = controller.current(config, state)
    except (OSError, ValueError, RuntimeError) as exc:
        raise Failed("could not read the theme colour") from exc
    entries, choices = controller.all_looks(), controller.choices()
    entry = controller.look_entry(shown.look, shown.id, entries) or {"id": "", "name": ""}
    main = hexstr(shown.main)
    return {
        "ok": True,
        "theme": {"name": cfg.theme_slug() or "unknown",
                  "roles": {role: hexstr(rgb) for role, rgb in shown.roles.items()}},
        "look": shown.look, "lookId": entry["id"], "lookName": entry["name"],
        "followsTheme": looks.follows_theme(shown.look),
        "keys": _keys(shown.keys), "main": main,
        "effect": config["effect"], "speed": config["speed"], "rainbow": config["rainbow"],
        "transition": config["transition"], "transitionTime": config["transition_time"],
        "brightness": controller.stored_brightness(state, config),
        "devices": sorted(controller.present()),
        "music": _music_status(main, choices),
        "looks": [{**e, "keys": _keys(looks.render(e["look"], shown.roles))} for e in entries],
        "choices": choices,
    }


# ---- commands -------------------------------------------------------------------------------

def _done(outcome: controller.Outcome) -> None:
    if outcome.code:
        raise Failed(outcome.error)


def _digit(text: str, low: int, high: int, what: str) -> int:
    if not re.fullmatch(r"[0-9]", text) or not low <= int(text) <= high:
        raise Failed(f"{what} must be {low}-{high}")
    return int(text)


def _known(name: str, names, what: str) -> str:
    if name not in names:
        raise Failed(f"unknown {what} {name[:40]}")
    return name


def look(which, look_id=""):
    edited = which.lstrip().startswith("{")     # from the panel's editor, one at every stroke
    if controller.music_pid():
        if not edited:
            raise Failed("music is driving the keys")
        controller.choose_look(which, look_id)  # a stroke made as music began: shown after it
        return
    controller.choose_look(which, look_id)
    _done(controller.reapply(edit=edited))


def save(name):
    controller.save_look_as(name)


def rename(look_id, name):
    controller.rename_look(look_id, name)


def delete(look_id):
    controller.delete_look(look_id)


def effect(name, speed=None):
    _known(name, controller.choices()["effects"], "effect")
    cfg.save_effect(name, None if speed is None else _digit(speed, 0, 5, "speed"))
    _done(controller.reapply(keep_picked=True))


def rainbow(state):
    cfg.save_rainbow(_known(state, ("on", "off"), "rainbow state") == "on")
    _done(controller.reapply(keep_picked=True))


def speed(value):
    _done(controller.set_speed(_digit(value, 0, 5, "speed")))


def transition(style):
    cfg.save_transition(_known(style, STYLES, "transition"))
    cfg.update_state()


def brightness(level):
    _done(controller.set_brightness(_digit(level, 1, 5, "brightness")))


def reset():
    controller.choose_theme()
    _done(controller.reapply())


def battery():
    if set(controller.present()) != {"wireless"}:
        raise Failed("battery is only reported over the 2.4 GHz dongle")
    try:
        with controller.open_keyboard("wireless") as kb:
            return {"ok": True, "percent": kb.battery()}
    except (Rejected, OSError) as exc:
        raise Failed("no battery reading") from exc


# ---- music ----------------------------------------------------------------------------------

def _music_choice(choices: dict) -> tuple[str, str]:
    """(bars, background) as last chosen."""
    def read(name, allowed, default):
        try:
            value = (cfg.STATE_DIR / name).read_text().strip()
        except (OSError, ValueError):
            return default
        return value if value in allowed else default
    return (read("music.bars", choices["bars"], "rainbow"),
            read("music.background", choices["backgrounds"], "off"))


def _f75ctl() -> str:
    """The command that belongs to these packages: in the repository, or where install.sh puts
    it."""
    for path in (Path(__file__).resolve().parent.parent / "bin/f75ctl",
                 Path.home() / ".local/bin/f75ctl"):
        if os.access(path, os.X_OK):
            return str(path)
    raise Failed("f75ctl is not installed: run install.sh (see README)")


def _signal_and_wait(pid: int, signum: int) -> bool:
    """Send the visualiser a signal; whether it ended within 3 s."""
    try:
        os.kill(pid, signum)
    except ProcessLookupError:
        return True
    for _ in range(60):
        if controller.music_pid() != pid:
            return True
        time.sleep(0.05)
    return False


def _launch(bars: str, background: str) -> None:
    import subprocess           # slow to import, and only this command needs it
    log, pid_file = cfg.STATE_DIR / "music.log", cfg.STATE_DIR / "music.pid"
    # its own session, so it outlives the shell. A theme change can send SIGHUP before the
    # visualiser has its handler, so it starts with that ignored. Unbuffered, so the start line
    # reaches the log at once.
    old = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        with log.open("w") as out:
            proc = subprocess.Popen(
                [_f75ctl(), "music", "--color", bars, "--background", background],
                stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True,
                env={**os.environ, "PYTHONUNBUFFERED": "1"})
    finally:
        signal.signal(signal.SIGHUP, old)
    pid_file.write_text(f"{proc.pid} {controller.proc_start_time(proc.pid) or ''}\n")
    text = ""
    for _ in range(80):         # up to 4 s for its start line, or for it to exit
        text = log.read_text(errors="replace")
        if re.search(r"^music: .*Ctrl\+C to stop", text, re.MULTILINE) and proc.poll() is None:
            return
        if proc.poll() is not None:
            text = log.read_text(errors="replace")
            break
        time.sleep(0.05)
    if proc.poll() is None:
        proc.terminate()
    pid_file.unlink(missing_ok=True)
    error = next((line for line in text.splitlines() if re.search("f75ctl:|error", line, re.I)), "")
    raise Failed(error.removeprefix("f75ctl: ") or "music did not start")


def _music_start(args) -> None:
    choices = controller.choices()
    chosen = dict(zip(("--bars", "--background"), _music_choice(choices)))
    if len(args) % 2 or set(args[::2]) - set(chosen):
        raise Failed("use music start [--bars NAME] [--background NAME]")
    chosen.update(zip(args[::2], args[1::2]))
    bars = _known(chosen["--bars"], choices["bars"], "bar colour")
    background = _known(chosen["--background"], choices["backgrounds"], "background")
    if pid := controller.music_pid():
        if (bars, background) == _music_choice(choices):
            return
        # other colours: SIGUSR1 stops it without handing the keyboard back to the look
        if not _signal_and_wait(pid, signal.SIGUSR1):
            raise Failed("music did not stop")
    _launch(bars, background)
    (cfg.STATE_DIR / "music.background").write_text(background + "\n")
    (cfg.STATE_DIR / "music.bars").write_text(bars + "\n")


def _music_stop() -> None:
    if pid := controller.music_pid():
        _signal_and_wait(pid, signal.SIGTERM)       # it then shows the look again
    (cfg.STATE_DIR / "music.pid").unlink(missing_ok=True)


def play(action, *args):
    with cfg.locked("music.lock"):      # two widgets must not start two visualisers
        if action == "toggle":
            action = "stop" if controller.music_pid() else "start"
        if action == "start":
            _music_start(args)
        elif action == "stop":
            _music_stop()
        else:
            raise Failed("music takes start, stop or toggle")
    cfg.update_state()


# name -> (function, fewest and most arguments)
COMMANDS = {
    "status": (lambda: None, 0, 0), "look": (look, 1, 2), "save": (save, 1, 1),
    "rename": (rename, 2, 2), "delete": (delete, 1, 1), "effect": (effect, 1, 2),
    "rainbow": (rainbow, 1, 1), "speed": (speed, 1, 1), "transition": (transition, 1, 1),
    "brightness": (brightness, 1, 1), "reset": (reset, 0, 0), "music": (play, 1, 5),
    "battery": (battery, 0, 0),
}


def run(argv: list[str]) -> dict:
    name, *args = argv or ["(none)"]
    command, fewest, most = COMMANDS.get(name, (None, 0, 0))
    if command is None:
        raise Failed(f"unknown command {name[:40]}")
    if not fewest <= len(args) <= most:
        raise Failed(f"wrong number of arguments for {name}")
    if name in NOT_DURING_MUSIC and controller.music_pid():
        raise Failed("music is driving the keys")
    return command(*args) or status()


def main(argv=None) -> int:
    try:
        answer = run(sys.argv[1:] if argv is None else argv)
    except Busy:
        answer = {"ok": False, "error": "keyboard busy"}
    except NotFound:
        answer = {"ok": False, "error": "keyboard not connected"}
    except Exception as exc:  # noqa: BLE001 - the panel can only show a line of JSON
        # the text can quote the input, which can be long
        answer = {"ok": False, "error": str(exc)[:120] or type(exc).__name__}
    print(json.dumps(answer))
    return 0 if answer["ok"] else 1
