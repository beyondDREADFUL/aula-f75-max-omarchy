"""install.sh and uninstall.sh in a throwaway home, with sudo and omarchy stubbed, and the
udev rules."""
import json
import os
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ID = "beyond.aula-f75"

STUBS = {
    "sudo": '[ "$1" = tee ] && cat >/dev/null; exit 0',
    "getent": '[ "$1" = passwd ] && echo "u:x:1:1::$HOME:/bin/bash"; '
              '[ "$1" = group ] && echo aula:x:1:; exit 0',
    # like the real one, it knows a new plugin only after a rescan
    "omarchy": '''P=$HOME/.config/omarchy/plugins
case "$1 $2" in
"plugin list") [ -e "$HOME/scanned" ] && echo '[{"id":"beyond.aula-f75","enabled":'"${ENABLED:-false}"'}]' || echo '[]' ;;
"plugin enable") [ -e "$HOME/scanned" ] && [ -z "${BROKEN:-}" ] || exit 1; touch "$HOME/enabled" ;;
"restart shell") touch "$HOME/restarted" ;;
"plugin remove") mv "$P/$3" "$P/.$3.bak.1" ;;
esac''',
    "omarchy-shell": '[ "$2" = rescanPlugins ] && touch "$HOME/scanned"; '
                     '[ "$2" = reloadPlugins ] && { [ -z "${OLD:-}" ] || exit 1; touch "$HOME/reloaded"; }; exit 0',
}


class Scripts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.omarchy = self.home / ".config/omarchy"
        (self.omarchy / "plugins").mkdir(parents=True)
        bin_dir = Path(tmp.name) / "bin"
        bin_dir.mkdir()
        for name, body in STUBS.items():
            (bin_dir / name).write_text("#!/bin/bash\n" + body + "\n")
            (bin_dir / name).chmod(0o755)
        self.env = {**os.environ, "HOME": str(self.home), "PATH": f"{bin_dir}:/usr/bin:/bin"}

    def run_script(self, name, *args, **env):
        return subprocess.run(["bash", str(REPO / name), *args], env={**self.env, **env},
                              capture_output=True, text=True, timeout=60)

    def shell_json(self, bar):
        real = self.home / "dotfiles/shell.json"
        real.parent.mkdir()
        real.write_text(json.dumps(bar, indent=2))
        link = self.omarchy / "shell.json"
        link.symlink_to(real)
        return link, real

    def test_a_first_install_enables_the_widget(self):
        out = self.run_script("install.sh")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue((self.home / "enabled").exists())

    def test_an_upgrade_loads_the_new_widget(self):
        (self.home / "scanned").touch()
        self.assertEqual(self.run_script("install.sh", ENABLED="true").returncode, 0)
        self.assertTrue((self.home / "reloaded").exists())
        self.assertFalse((self.home / "restarted").exists())
        self.run_script("install.sh", ENABLED="true", OLD="1")          # a shell without reload
        self.assertTrue((self.home / "restarted").exists())

    def test_the_installed_widget_is_complete_and_current(self):
        plugin = self.omarchy / "plugins" / ID
        (plugin / "ui").mkdir(parents=True)
        (plugin / "ui/Removed.qml").write_text("")
        self.assertEqual(self.run_script("install.sh").returncode, 0)
        self.assertEqual({p.name for p in (plugin / "ui").iterdir()},
                         {p.name for p in (REPO / "ui").iterdir()})
        # it has the libraries it needs, without the repository
        out = subprocess.run([plugin / "bin/aula-f75", "nope"], env=self.env, cwd="/",
                             capture_output=True, text=True, timeout=20)
        self.assertNotIn("not installed", out.stdout)
        self.assertIn("error", json.loads(out.stdout))

    def test_a_widget_that_cannot_be_enabled_does_not_stop_the_install(self):
        out = self.run_script("install.sh", BROKEN="1")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("omarchy plugin enable " + ID, out.stdout)
        self.assertIn("Done.", out.stdout)

    def test_uninstall_edits_only_its_own_id_and_keeps_a_symlink(self):
        self.run_script("install.sh")
        link, real = self.shell_json([
            {"members": ID}, {"members": f"a, {ID}, b"}, {"members": f"{ID}, b"},
            {"members": f"a, {ID}"}, {"members": f"a, {ID}-extra"}])
        out = self.run_script("uninstall.sh")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(link.is_symlink())
        self.assertEqual([g["members"] for g in json.loads(real.read_text())],
                         ["", "a, b", "b", "a", f"a, {ID}-extra"])

    def test_uninstall_says_where_the_widget_backup_is(self):
        self.run_script("install.sh")
        self.assertIn(f"plugins/.{ID}.bak.1", self.run_script("uninstall.sh").stdout)
        self.run_script("install.sh")
        self.run_script("uninstall.sh", "--purge")
        self.assertEqual(list((self.omarchy / "plugins").iterdir()), [])

    def test_upgrading_the_old_names_keeps_a_symlink(self):
        link, real = self.shell_json([{"id": "beyond.keyboard-accent"}])
        self.run_script("install.sh")
        self.assertTrue(link.is_symlink())
        self.assertEqual(json.loads(real.read_text()), [{"id": ID}])

    def test_purge_waits_for_music_to_stop(self):
        self.run_script("install.sh")
        state = self.home / ".local/state/omarchy/aula-f75"
        # stands in for f75ctl music, which applies the theme and saves state as it stops
        fake = self.home / "f75ctl"
        fake.write_text("#!/bin/bash\n"
                        f"trap 'sleep 1; mkdir -p {state}; echo x > {state}/state.json; exit' TERM\n"
                        "while :; do sleep 0.1; done\n")
        music = subprocess.Popen(["bash", str(fake), "music"])
        self.addCleanup(music.kill)
        (state / "music.pid").write_text(f"{music.pid}\n")
        time.sleep(0.3)
        # reap it when it ends, as its real parent (init) would
        signal.signal(signal.SIGCHLD, lambda *_: music.poll())
        self.addCleanup(signal.signal, signal.SIGCHLD, signal.SIG_DFL)
        self.assertEqual(self.run_script("uninstall.sh", "--purge").returncode, 0)
        music.wait(5)
        self.assertFalse(state.exists())


class UdevRules(unittest.TestCase):
    def test_unplugging_starts_the_service_itself(self):
        # systemd ignores SYSTEMD_WANTS on a remove event
        text = (REPO / "system/65-aula-f75-max.rules").read_text()
        removes = [l for l in text.splitlines() if l.startswith('ACTION=="remove"')]
        self.assertEqual(len(removes), 2)
        for rule in removes:
            self.assertIn('RUN+="/usr/bin/systemctl --no-block start aula-f75.service"', rule)
            self.assertNotIn("SYSTEMD_WANTS", rule)
            self.assertIn('ENV{ID_USB_INTERFACE_NUM}=="03"', rule)


if __name__ == "__main__":
    unittest.main()
