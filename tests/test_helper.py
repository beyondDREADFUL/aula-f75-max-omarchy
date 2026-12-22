"""The widget's helper: theme/widget.py in this process with a stand-in keyboard, and
bin/aula-f75 itself in a copy of the tree that can't find any keyboard."""
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from aula_f75.device import Busy, NotFound, Rejected
from theme import config as cfg
from theme import looks, widget
from test_patterns import OWN, Keys, OnKeys

REPO = Path(__file__).resolve().parent.parent
PALETTES = {        # accent, red, yellow, green, cyan, blue, magenta
    "gruvbox": "#7daea3 #ea6962 #d8a657 #a9b665 #89b482 #7daea3 #d3869b",
    "catppuccin-latte": "#1e66f5 #d20f39 #df8e1d #40a02b #179299 #1e66f5 #ea76cb"}
SAVED = [{"id": "my-desk", "name": "My desk", "effect": "static", "speed": 3, "rainbow": False,
          "look": {"kind": "zones", "zones": {
              "letters": "#FF7A1A", "numbers": "#FFD9B0", "function": "#5B2BFF",
              "modifiers": "#5B2BFF", "navigation": "#FF2D95", "accents": "#FF2D95"}}},
         {"id": "night", "name": "Late night", "effect": "breath", "speed": 1, "rainbow": False,
          "look": {"kind": "solid", "color": "#FF3A10", "keys": {"esc": "#FFFFFF"}}}]


class Helper(OnKeys):
    def setUp(self):
        super().setUp()
        self.present = {"wired": "/dev/hidraw1"}

    def ask(self, *argv, kb=None, error=None):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch(
                "theme.controller.open_keyboard", side_effect=error, return_value=kb or self.kb):
            code = widget.main(list(argv))
        self.assertEqual(out.getvalue().count("\n"), 1)
        answer = json.loads(out.getvalue())
        self.assertEqual(answer["ok"], code == 0)
        if code:
            self.assertEqual(set(answer), {"ok", "error"})
        return answer

    def error(self, *argv, **kw):
        return self.ask(*argv, **kw)["error"]


class Contract(Helper):
    def test_status_is_what_the_panel_was_written_against(self):
        for path in sorted((REPO / "tests/fixtures").glob("status-*.json")):
            want = json.loads(path.read_text())
            name = want["theme"]["name"]
            names = ("accent", "red", "yellow", "green", "cyan", "blue", "magenta")
            self.theme("".join(f'{k} = "{v}"\n' for k, v in zip(names, PALETTES[name].split())), name)
            shutil.copy(REPO / "config.example.toml", cfg.CONFIG_FILE)
            cfg.LOOKS_FILE.parent.mkdir(exist_ok=True)
            cfg.LOOKS_FILE.write_text(json.dumps({"looks": SAVED}))
            cfg.save_look(want["look"], want["lookId"])
            cfg.update_state(brightness=want["brightness"])
            got = self.ask("status")
            self.assertEqual(set(got), set(want) | {"transitionTime"})      # added in 3.1
            for field in want:
                self.assertEqual(got[field], want[field], (name, field))

    def test_every_changing_command_answers_with_the_status(self):
        def field(*argv):
            *argv, name = argv
            return self.ask(*argv)[name]
        self.assertEqual(field("look", "sunset", "lookId"), "sunset")
        self.assertEqual(field("save", "Mine", "lookId"), "mine")       # though equal to sunset
        self.assertEqual(field("rename", "mine", "Yours", "lookName"), "Yours")
        self.assertEqual(field("delete", "mine", "lookId"), "sunset")
        self.assertEqual(field("look", OWN, "lookId"), "")
        self.assertEqual(field("effect", "breath", "1", "speed"), 1)
        self.assertEqual(field("speed", "4", "speed"), 4)
        self.assertIs(field("rainbow", "on", "rainbow"), True)
        self.assertEqual(field("transition", "explode", "transition"), "explode")
        self.assertEqual(field("brightness", "2", "brightness"), 2)
        got = self.ask("reset")
        self.assertEqual((got["lookId"], got["rainbow"], got["effect"], got["followsTheme"]),
                         ("theme", False, "breath", True))

    def test_a_colour_for_now_is_what_the_panel_shows(self):
        self.do("apply", "--color", "#ffffff", "--exact")
        self.assertEqual(self.ask("status")["lookId"], "white")

    def test_strokes_from_the_panel_are_not_animated(self):
        self.ask("look", "sunset")
        self.kb.events.clear()
        self.ask("look", OWN)
        self.assertEqual(self.kb.events, ["table", "custom"])

    def test_a_saved_look_without_its_motion(self):
        self.ask("look", "sunset")
        self.ask("effect", "breath", "1")
        self.ask("save", "Night")
        got = self.ask("look", "night")
        self.assertEqual(got["effect"], "breath")
        got = self.ask("look", json.dumps(got["look"]), "night")
        self.assertEqual((got["lookId"], got["effect"]), ("night", "static"))
        self.assertEqual(self.ask("look", OWN, "night")["lookId"], "")

    def test_battery(self):
        self.assertIn("dongle", self.error("battery"))
        self.present = {"wireless": "/dev/hidraw2"}
        self.assertEqual(self.ask("battery", kb=mock.MagicMock(
            __enter__=lambda kb: mock.Mock(battery=lambda: 80))), {"ok": True, "percent": 80})
        self.assertEqual(self.error("battery", error=Rejected("nak")), "no battery reading")
        self.assertEqual(self.error("battery", error=Busy("x")), "keyboard busy")


class Errors(Helper):
    def test_keyboard_problems(self):
        self.assertEqual(self.error("look", "sunset", error=NotFound("x")), "keyboard not connected")
        self.assertEqual(self.ask("status")["lookId"], "sunset")        # remembered
        self.assertEqual(self.error("brightness", "2", error=Busy("x")), "keyboard busy")
        self.kb.fail = Rejected("nak")
        self.assertEqual(self.error("reset"), "keyboard apply failed")

    def test_bad_input_touches_nothing(self):
        for argv in ([], ["nope"], ["status", "x"], ["look"], ["look", "nope"], ["look", "{"],
                     ["look", "{" + '"a":[' * 3000], ["look", '{"a":"' + "x" * 17000 + '"}'],
                     ["look", '{"kind":"solid","color":7}'],
                     ["look", '{"kind":"solid","color":"' + "z" * 9000 + '"}'], ["save", ""], ["save", "x" * 41],
                     ["rename", "theme", "x"], ["delete", "theme"], ["effect", "off"],
                     ["effect", "breath", "9"], ["effect", "breath", "x"], ["speed", "-1"],
                     ["speed", "٣"], ["brightness", "0"], ["brightness", "6"], ["rainbow", "maybe"],
                     ["transition", "x; rm"], ["music"], ["music", "dance"],
                     ["music", "start", "--bars"], ["music", "start", "--bars", "off"],
                     ["music", "start", "--background", "../x"], ["music", "start", "--x", "y"]):
            self.assertTrue(0 < len(self.error(*argv)) <= 120, argv)
        self.assertEqual(self.kb.events, [])
        self.assertFalse(any(p.exists() for p in (cfg.LOOK_FILE, cfg.LOOKS_FILE, cfg.EFFECT_FILE)))

    def test_no_theme(self):
        (self.state / "theme/colors.toml").unlink()
        self.assertEqual(self.error("status"), "could not read the theme colour")
        cfg.save_look(looks.clean(json.loads(OWN)))
        self.assertEqual(self.ask("status")["look"]["color"], "#0000FF")


F75CTL = """#!/bin/bash
echo "$*" >>"$HOME/calls"
[ -e "$HOME/broken" ] && { echo "f75ctl: music needs cava: sudo pacman -S cava" >&2; exit 1; }
trap 'echo usr1 >>"$HOME/calls"; exit' USR1
trap 'echo term >>"$HOME/calls"; exit' TERM
echo "music: test; Ctrl+C to stop"
while :; do sleep 0.05; done
"""


class Launcher(unittest.TestCase):
    """The installed layout: the packages in ~/.local/share, f75ctl in ~/.local/bin."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.helper_path = self.home / "plugin/bin/aula-f75"
        self.helper_path.parent.mkdir(parents=True)
        shutil.copy(REPO / "bin/aula-f75", self.helper_path)
        self.lib = self.home / ".local/share/aula-f75"
        for package in ("aula_f75", "theme"):
            shutil.copytree(REPO / package, self.lib / package,
                            ignore=shutil.ignore_patterns("__pycache__"))
        # this copy never finds the real keyboard
        with (self.lib / "aula_f75/hidraw.py").open("a") as handle:
            handle.write("\n\ndef nodes():\n    return []\n\n\ndef Device(path):\n    raise OSError\n")
        ctl = self.home / ".local/bin/f75ctl"
        ctl.parent.mkdir(parents=True)
        ctl.write_text(F75CTL)
        ctl.chmod(0o755)
        theme = self.home / ".local/state/omarchy/current/theme"
        theme.mkdir(parents=True)
        (theme / "colors.toml").write_text('accent = "#8bc9eb"\n')
        self.addCleanup(self.helper, "music", "stop")

    def helper(self, *args):
        out = subprocess.run([str(self.helper_path), *args], capture_output=True, text=True,
                             env={**os.environ, "HOME": str(self.home)}, timeout=30)
        self.assertEqual(out.stdout.count("\n"), 1, out.stderr)
        return json.loads(out.stdout)

    def calls(self):
        return (self.home / "calls").read_text().splitlines()

    def test_commands_are_refused_while_music_plays(self):
        self.assertTrue(self.helper("music", "start")["music"]["on"])
        for command in (["brightness", "3"], ["reset"], ["rainbow", "on"], ["effect", "breath"],
                        ["speed", "2"], ["look", "sunset"]):
            self.assertEqual(self.helper(*command),
                             {"ok": False, "error": "music is driving the keys"})
        painted = '{"kind": "solid", "color": "#123456"}'               # as music began
        self.assertEqual(self.helper("look", painted)["look"]["color"], "#123456")
        self.assertEqual(self.helper("save", "Mine")["look"]["color"], "#123456")
        self.assertFalse(self.helper("music", "stop")["music"]["on"])
        self.assertEqual(self.helper("brightness", "3")["error"], "keyboard not connected")

    def test_toggle_and_other_colours(self):
        self.assertTrue(self.helper("music", "toggle", "--bars", "red")["music"]["on"])
        self.helper("music", "start", "--bars", "red")                   # nothing to change
        got = self.helper("music", "start", "--background", "theme")["music"]
        self.assertEqual((got["on"], got["bars"], got["background"]), (True, "red", "theme"))
        self.assertFalse(self.helper("music", "toggle")["music"]["on"])
        self.assertEqual(self.calls(), ["music --color red --background off", "usr1",
                                        "music --color red --background theme", "term"])

    def test_two_starts_at_once_run_one_visualiser(self):
        env = {**os.environ, "HOME": str(self.home)}
        both = [subprocess.Popen([str(self.helper_path), "music", "start"], env=env,
                                 stdout=subprocess.PIPE) for _ in range(2)]
        for proc in both:
            self.assertTrue(json.loads(proc.communicate(timeout=30)[0])["music"]["on"])
        self.assertEqual(len(self.calls()), 1)

    def test_a_visualiser_that_does_not_start_says_why(self):
        (self.home / "broken").touch()
        self.assertEqual(self.helper("music", "start")["error"],
                         "music needs cava: sudo pacman -S cava")
        self.assertFalse(self.helper("status")["music"]["on"])

    def test_packages_from_before_looks(self):
        (self.lib / "theme/looks.py").unlink()
        self.assertIn("run install.sh", self.helper("status")["error"])

    def test_not_installed(self):
        shutil.rmtree(self.lib)
        self.assertIn("install.sh", self.helper("status")["error"])


if __name__ == "__main__":
    unittest.main()
