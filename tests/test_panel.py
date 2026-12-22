"""The panel against the helper's real answers: dev/panel-test.qml clicks through ui/LooksPanel.qml
off screen, and compares ui/Looks.js with theme/looks.py. Needs Omarchy's shell; skipped elsewhere."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aula_f75 import transition
from aula_f75.layout import KEY_SLOTS
from theme import config as cfg
from theme import looks
from theme.color import hexstr, parse_color
from test_helper import PALETTES, REPO, SAVED, Helper

SHELL = Path(os.environ.get("OMARCHY_PATH", "/usr/share/omarchy")) / "shell"
PALETTE = {**PALETTES, "lumon": "#8bc9eb #4d86b0 #5e95bc #6fb8e3 #b4e4f6 #6fb8e3 #8bc9eb",
           "vantablack": "#8d8d8d #a4a4a4 #cecece #b6b6b6 #b0b0b0 #8d8d8d #9b9b9b"}
PAINTED = {"kind": "solid", "color": "dim", "keys": {
    **dict.fromkeys("wasd", "#FF2D95"), "esc": "#FFFFFF", "space": "accent", "enter": "#FFC800"}}
# theme, look, brightness, effect, connected
CASES = {"zones": ("lumon", "layers", 4), "gradient": ("gruvbox", "sunset", 3),
         "painted": ("lumon", PAINTED), "breath": ("lumon", "sunset", 5, "breath"),
         "wireless": ("lumon", "duo", 2, "", "wireless"), "offline": ("lumon", "theme", 5, "", ""),
         "latte": ("catppuccin-latte", "layers"), "vantablack": ("vantablack", "layers"),
         "music": ("lumon", "theme")}


BETWEEN = [("wave", 0.3), ("wave", 0.7), ("fade", 0.4), ("explode", 0.5)]      # as in panel-test.qml


class Panel(Helper):
    def sample(self, theme, look, brightness=5, effect="", device="wired"):
        names = ("accent", "red", "yellow", "green", "cyan", "blue", "magenta")
        self.theme("".join(f'{k} = "{v}"\n' for k, v in zip(names, PALETTE[theme].split())), theme)
        shutil.copy(REPO / "config.example.toml", cfg.CONFIG_FILE)
        cfg.LOOKS_FILE.parent.mkdir(exist_ok=True)
        cfg.LOOKS_FILE.write_text(json.dumps({"looks": SAVED}))
        self.present = {"wired": "/dev/hidraw1"}
        self.ask("effect", "static")
        self.ask("look", look if isinstance(look, str) else json.dumps(look))
        self.ask("brightness", str(brightness))
        if effect:
            self.ask("effect", effect, "2")
        self.present = {device: "/dev/hidraw1"} if device else {}
        return self.ask("status")

    def test_clicks_send_the_right_commands(self):
        if not (SHELL.is_dir() and shutil.which("quickshell") and shutil.which("jq")):
            self.skipTest("needs quickshell, jq and Omarchy's shell")
        samples = {name: self.sample(*case) for name, case in CASES.items()}
        with mock.patch("theme.controller.music_pid", return_value=1):
            samples["music"] = self.ask("status")
        for sample in samples.values():         # the sweeps, for the panel's own to be compared with
            sample["sweeps"] = {e["id"]: [looks.sweep(e["look"])[s] for s in KEY_SLOTS]
                                for e in sample["looks"]}
        ends = (samples["zones"]["looks"][0]["keys"], samples["zones"]["looks"][7]["keys"])
        old, new = ([parse_color(c) for c in keys] for keys in ends)
        samples["zones"]["between"] = [
            [hexstr(transition.mix((transition.delays(style, dict(zip(KEY_SLOTS, samples["zones"]["sweeps"]["sunset"])))
                                    or {}).get(s), t, a, b)) for s, a, b in zip(KEY_SLOTS, old, new)]
            for style, t in BETWEEN]
        # dev/render draws with the real Omarchy, not this test's home
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "samples.json"
            path.write_text(json.dumps(samples))
            out = subprocess.run(
                [REPO / "dev/render", REPO / "dev/panel-test.qml", Path(tmp) / "panel.png", "--wait", "20000",
                 "--theme", "tokyo-night", "--set", f"fixtures=@{path}"],
                capture_output=True, text=True, timeout=60)
        lines = out.stdout.splitlines()
        self.assertIn("done", lines, out.stdout + out.stderr)
        self.assertGreater(sum(line.startswith("ok ") for line in lines), 30)
        self.assertEqual([line for line in lines if not line.startswith("ok ") and line != "done"
                          and "(drawn at" not in line], [])


if __name__ == "__main__":
    unittest.main()
