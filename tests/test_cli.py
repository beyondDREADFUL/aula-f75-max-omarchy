"""f75ctl's own promises: --dry-run sends nothing, bad input is an error message and never
half a write."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from aula_f75 import cli, device, hidraw, keymap, lcd
from aula_f75.device import Dongle, Unsupported
from theme import config as cfg
from theme import controller


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as exc:       # argparse
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class DryRun(unittest.TestCase):
    """Nothing may reach the keyboard, even when one is connected."""

    def setUp(self):
        for target, name in ((cli, "open_keyboard"), (controller, "open_keyboard"),
                             (hidraw, "Device")):
            p = mock.patch.object(target, name, side_effect=AssertionError("opened the keyboard"))
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(hidraw, "find", return_value="/dev/hidraw7")
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(controller, "main", side_effect=AssertionError("applied the theme"))
        p.start()
        self.addCleanup(p.stop)

    def test_gif(self):
        with mock.patch.object(lcd, "image_blob", return_value=(bytes(lcd.CHUNK * 2), 1)):
            code, out, _ = run("--dry-run", "gif", "cat.gif")
        self.assertEqual(code, 0)
        self.assertIn("04 72 01 00 00 00 00 00 02", out)

    def test_theme(self):
        code, _, err = run("--dry-run", "theme", "apply")
        self.assertEqual(code, 2)
        self.assertIn("f75ctl theme apply --dry-run", err)


class BadInput(unittest.TestCase):
    def assertError(self, *argv):
        code, _, err = run("--dry-run", *argv)
        self.assertIn(code, (1, 2), argv)
        self.assertIn("f75ctl", err)
        self.assertNotIn("Traceback", err)

    def test_values(self):
        self.assertError("keycolors", "esc=red")
        self.assertError("keycolors", "esc")
        self.assertError("music", "--test", "--fps", "0")
        self.assertError("music", "--test", "--fps", "-5")
        self.assertError("music", "--test", "--background", "white", "--background-brightness", "300")
        self.assertError("remap", "f1=a,b", "--delay", "70000")
        self.assertError("remap", "f1=a,b", "--delay", "-1")

    def test_gif_without_pillow(self):
        with mock.patch.dict(sys.modules, {"PIL": None}):
            code, _, err = run("--dry-run", "gif", "cat.gif")
        self.assertEqual(code, 1)
        self.assertIn("python-pillow", err)


class PartialWrites(unittest.TestCase):
    def dongle(self):
        kb = Dongle.__new__(Dongle)
        kb.dev, kb.path, kb._lock_fd = mock.Mock(), "", -1
        kb.dev.read.return_value = None
        return kb

    def write(self, kb, *argv):
        args = cli.build_parser().parse_args(argv)
        with mock.patch.object(device.time, "sleep"):
            args.fn(kb, args)

    def test_fn_layer_macros_over_the_dongle_leave_the_macro_store(self):
        kb = self.dongle()
        with self.assertRaises(Unsupported):
            self.write(kb, "macro", "f1=a,b", "--fn-layer")
        kb.dev.write.assert_not_called()

    def test_macros_that_do_not_fit_are_refused_before_the_first_packet(self):
        long = ",".join(["a"] * 60)
        kb = self.dongle()
        with self.assertRaisesRegex(ValueError, "too long"):
            self.write(kb, "remap", *(f"{n}={long}" for n in range(10)))
        kb.dev.write.assert_not_called()
        printer = cli._dry_keyboard()
        with redirect_stdout(io.StringIO()) as out, self.assertRaisesRegex(ValueError, "too long"):
            self.write(printer, "remap", *(f"{n}={long},{long}" for n in range(10)))
        self.assertEqual(out.getvalue(), "")


class Images(unittest.TestCase):
    def setUp(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("needs pillow")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.frames = [Image.new("RGB", (8, 8), c) for c in ("red", "blue", "lime")]

    def save(self, name, **kw):
        path = self.dir / name
        self.frames[0].save(path, save_all=True, append_images=self.frames[1:], **kw)
        return str(path)

    def test_animated_png(self):
        blob, frames = lcd.image_blob(self.save("a.png", duration=100))   # float durations
        self.assertEqual((frames, blob[0], list(blob[1:4])), (3, 3, [50, 50, 50]))

    def test_gif_without_a_delay_plays_at_the_usual_100_ms(self):
        self.assertEqual(list(lcd.image_blob(self.save("a.gif", duration=0))[0][1:4]), [50] * 3)
        self.assertEqual(list(lcd.image_blob(self.save("b.gif", duration=40))[0][1:4]), [20] * 3)


class BadConfig(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.toml"
            path.write_text(text)
            with mock.patch.object(cfg, "STATE_DIR", Path(tmp)), \
                    mock.patch.object(cfg, "LOG_FILE", Path(tmp) / "log"):
                return cfg.load_config(path)

    def test_never_raises_and_keeps_the_rest(self):
        for bad in ('device = "wired"\n', 'lighting = "breath"\n', 'lcd = true\n', 'color = 3\n'):
            config = self.load(bad + '[theme_overrides]\nnord = "#112233"\n')
            self.assertEqual(config["theme_overrides"], {"nord": "#112233"}, bad)
        config = self.load("[lighting]\ndefault_brightness = inf\n")
        self.assertEqual(config["default_brightness"], 5)

    def test_nan_is_not_a_limit(self):
        config = self.load("[color]\nmin_lightness = nan\n")
        self.assertEqual(config["min_lightness"], cfg.DEFAULTS["min_lightness"])


if __name__ == "__main__":
    unittest.main()
