"""The widget's helper, bin/aula-f75, with a stand-in f75ctl."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent / "bin/aula-f75"
F75CTL = """#!/bin/bash
echo "$*" >>"$HOME/calls"
case "$*" in
"theme choices --json") echo '{"effects":[],"bars":["rainbow"],"backgrounds":["off"]}' ;;
music*) trap exit TERM; echo "music: test; Ctrl+C to stop"; while :; do sleep 0.05; done ;;
esac
"""


class MusicLock(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        ctl = self.home / ".local/bin/f75ctl"
        ctl.parent.mkdir(parents=True)
        ctl.write_text(F75CTL)
        ctl.chmod(0o755)
        self.addCleanup(self.helper, "music", "stop")

    def helper(self, *args):
        out = subprocess.run([str(HELPER), *args], env={**os.environ, "HOME": str(self.home)},
                             capture_output=True, text=True, timeout=30)
        return json.loads(out.stdout)

    def calls(self):
        return (self.home / "calls").read_text()

    def test_commands_are_refused_while_music_plays(self):
        self.assertTrue(self.helper("music", "start")["ok"])
        for command in (["brightness", "3"], ["reset"], ["rainbow", "on"], ["effect", "breath"],
                        ["apply", "--exact", "#FF0000"]):
            self.assertEqual(self.helper(*command),
                             {"ok": False, "error": "music is driving the keys"})
        self.assertNotIn("--strict", self.calls())
        self.helper("music", "stop")
        self.assertTrue(self.helper("brightness", "3")["ok"])

    def test_toggle(self):
        self.assertEqual(self.helper("music", "toggle", "--bars", "rainbow"),
                         {"ok": True, "music": True})
        self.assertEqual(self.helper("music", "toggle", "--bars", "rainbow"),
                         {"ok": True, "music": False})


if __name__ == "__main__":
    unittest.main()
