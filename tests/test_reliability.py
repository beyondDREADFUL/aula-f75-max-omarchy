"""Rejected and lost packets, waiting for the lock, and what music leaves behind."""
import errno
import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from aula_f75 import cli, device, lighting, music, transition
from aula_f75.device import Rejected, Wired
from aula_f75.layout import KEY_SLOTS
from theme import config as cfg
from theme import controller
import test_theme
from test_theme import FakeKb

RED, BLUE = (255, 0, 0), (0, 0, 255)


def every(rgb):
    return dict.fromkeys(KEY_SLOTS, rgb)


class FlakyDevice:
    """A hidraw stand-in that acks everything, except the calls listed in `faults`:
    {call number: "nak" or an errno}, counting set_feature calls from 1."""

    def __init__(self, faults=None, always=None):
        self.faults, self.always, self.sent, self.calls, self.nak = faults or {}, always, [], 0, False

    def set_feature(self, payload, size=64):
        self.calls += 1
        fault = self.always or self.faults.get(self.calls)
        self.nak = fault == "nak"
        if fault and not self.nak:
            raise OSError(fault, "injected")
        self.sent.append(bytes(payload).ljust(64, b"\0"))

    def get_feature(self, size=64):
        last = self.sent[-1]
        return last[:2] + (b"\x00\xff" if self.nak else b"\x00\x01") + last[4:]

    def close(self):
        pass


def wired(dev):
    kb = Wired.__new__(Wired)
    kb.dev, kb.path, kb._lock_fd = dev, "(test)", -1
    return kb


class NoSleep(unittest.TestCase):
    def setUp(self):
        self.now = 0.0

        def sleep(seconds):
            self.now += seconds
        for name, fake in (("sleep", sleep), ("monotonic", lambda: self.now)):
            p = mock.patch.object(device.time, name, fake)
            p.start()
            self.addCleanup(p.stop)


class LostPackets(NoSleep):
    def test_reading_the_table_is_retried(self):
        # theme.log: "keyboard rejected 04 18 (reply 04 18 00 ff ...)", nothing applied
        kb = wired(FlakyDevice({1: "nak"}))
        self.assertEqual(len(kb.read_table(pages=1)), 16)

    def test_a_stalled_packet_is_retried(self):
        # theme.log: "[Errno 110] Connection timed out"
        for error in (errno.ETIMEDOUT, errno.EPIPE):
            dev = FlakyDevice({2: error})
            wired(dev).light(lighting.Effect("static", RED))
            self.assertEqual(dev.sent[-1][:2], b"\x04\xf0")

    def test_a_half_sent_transaction_is_waited_out(self):
        # seen: after a lost data packet every 04 18 is rejected for about 2.2 s
        dev = FlakyDevice({3: errno.EPIPE, **dict.fromkeys(range(4, 9), "nak")})
        wired(dev).light(lighting.Effect("static", RED))
        self.assertEqual(dev.sent[-1][:2], b"\x04\xf0")

    def test_a_keyboard_that_never_recovers_is_given_up_in_time(self):
        # other applies wait 15 s for the lock, and systemd stops the service after 60 s
        kb = wired(FlakyDevice(always="nak"))
        with self.assertRaises(Rejected):
            kb.light(lighting.Effect("static", RED))
        self.assertLess(self.now, 7)
        dev = FlakyDevice()

        def stalled(payload, size=64):
            self.now += 5              # the kernel's USB control timeout
            raise OSError(errno.ETIMEDOUT, "injected")
        dev.set_feature = stalled
        start = self.now
        with self.assertRaises(Rejected):
            wired(dev).light(lighting.Effect("static", RED))
        self.assertLess(self.now - start, 12)

    def test_a_stalled_first_frame_still_sets_the_colour(self):
        dev = FlakyDevice({3: errno.ETIMEDOUT})
        effect = lighting.Effect("static", BLUE)
        transition.run(wired(dev), every(RED), every(BLUE), effect, "wave", 0.1)
        self.assertIn(effect.payload(), [p[:16] for p in dev.sent])

    def test_an_unplugged_keyboard_is_not_retried(self):
        dev = FlakyDevice(always=errno.ENODEV)
        with self.assertRaises(OSError):
            wired(dev).light(lighting.Effect("static", RED))
        self.assertEqual(dev.calls, 1)

    def test_a_rejected_transition_still_sets_the_colour(self):
        # call 11 is the first packet after the opening frame (10 packets)
        dev = FlakyDevice({11: "nak"})
        effect = lighting.Effect("static", BLUE)
        transition.run(wired(dev), every(RED), every(BLUE), effect, "wave", 0.1)
        self.assertIn(effect.payload(), [p[:16] for p in dev.sent])
        self.assertEqual(dev.sent[-1][:2], b"\x04\xf0")

    def test_a_lost_music_packet_costs_one_frame(self):
        # music.log: "f75ctl: [Errno 32] Broken pipe" ended the visualiser
        dev = FlakyDevice({4: errno.EPIPE})
        kb = wired(dev)
        kb.frame({1: RED})
        kb.frame({1: BLUE})
        self.assertEqual(dev.calls, 20)

    def test_a_keyboard_that_takes_no_frames_ends_the_stream(self):
        kb = wired(FlakyDevice(always=errno.EPIPE))
        with self.assertRaises(OSError):
            for _ in range(100):
                kb.frame({1: RED})


class Radio:
    """The dongle's hidraw node. `lost` writes get no reply; after `stale` old replies."""

    def __init__(self, lost=0, light=True, battery=True, stale=()):
        self.lost, self.light, self.battery = lost, light, battery
        self.queue, self.cmds = list(stale), []

    def write(self, msg):
        self.cmds.append(msg[0])
        if self.lost:
            self.lost -= 1
        elif msg[0] == 0x05 and self.light:
            self.queue.append(bytes([5, 0x10, 0, 0]).ljust(32, b"\0"))
        elif msg[0] == 0x20 and self.battery:
            self.queue.append(bytes([0x20, 1, 0, 80]).ljust(32, b"\0"))

    def read(self, size, timeout):
        if self.queue:
            return self.queue.pop(0)
        device.time.sleep(timeout)
        return None


class SilentDongle(NoSleep):
    def light(self, **radio):
        kb = device.Dongle.__new__(device.Dongle)
        kb.dev, kb.path, kb._lock_fd = Radio(**radio), "(test)", -1
        kb.light(lighting.Effect("static", RED))
        return kb.dev.cmds

    def test_an_answered_command_is_sent_once(self):
        self.assertEqual(self.light(), [5])

    def test_a_lost_reply_is_sent_again(self):
        # seen: 1-2 % of the replies don't arrive
        self.assertEqual(self.light(lost=2), [5, 5, 5])

    def test_an_old_reply_is_not_taken_for_this_one(self):
        self.assertEqual(self.light(lost=1, stale=[bytes([5, 0x10, 0, 0])]), [5, 5])

    def test_an_unrelated_report_is_not_an_answer(self):
        self.assertEqual(self.light(lost=1, stale=[None, bytes([5, 0xA6, 0xFF, 1])]), [5, 5])

    def test_a_keyboard_that_answers_only_the_battery_query_is_there(self):
        self.assertEqual(self.light(light=False), [5, 5, 5, 0x20])

    def test_a_keyboard_that_is_off_is_reported(self):
        # seen: with the switch not on 2.4G nothing answers
        with self.assertRaisesRegex(device.NotFound, "not answering"):
            self.light(light=False, battery=False)
        self.assertLess(self.now, 6)


class ApplyRobust(test_theme.Isolated):
    apply = test_theme.Apply.apply

    def test_an_unreadable_brightness_uses_the_stored_one(self):
        cfg.save_state({"brightness": 2, "target_rgb": [255, 0, 0], "effect": "static"})
        kb = FakeKb()
        kb.read_table = mock.Mock(side_effect=Rejected("nak"))
        self.assertEqual(self.apply("apply", "--color", "#ff0000", "--exact", kb=kb)[0], 0)
        self.assertEqual(kb.lit[-1].brightness, 2)

    def test_a_silent_dongle_is_skipped_not_ok(self):
        cfg.save_state({"brightness": 2, "target": "#0000FF"})
        kb = FakeKb("wireless", fail=device.NotFound("the keyboard is not answering"))
        self.assertEqual(self.apply("apply", kb=kb)[0], 0)       # the service must not fail
        self.assertEqual(self.apply("apply", "--strict", kb=kb)[0], 3)
        self.assertIn("result=skipped (the keyboard is not answering", self.log())
        self.assertEqual(cfg.load_state()["target"], "#0000FF")

    def waiting(self, kb, change):
        """An opener that runs `change` first: what another program did while we waited."""
        def opener(*_):
            change()
            return kb
        return mock.patch("theme.controller.open_keyboard", side_effect=opener)

    def test_brightness_set_while_waiting_is_kept(self):
        cfg.save_state({"brightness": 5, "effect": "static"})
        kb = FakeKb("wireless")
        with self.waiting(kb, lambda: cfg.save_state({"brightness": 2, "effect": "static"})):
            self.run_main("apply")
        self.assertEqual(kb.lit[-1].brightness, 2)

    def test_colour_pinned_while_waiting_is_kept(self):
        kb = FakeKb("wireless")
        with self.waiting(kb, lambda: self.pin("#00ff00")):
            self.run_main("apply")
        self.assertEqual(kb.lit[-1].color, (0, 255, 0))
        self.assertEqual(cfg.load_state()["target"], "#00FF00")

    def test_a_theme_applied_while_waiting_beats_the_old_picked_colour(self):
        cfg.save_state({"picked": True, "target": "#FF0000", "effect": "static"})
        kb = FakeKb("wireless")
        with self.waiting(kb, lambda: cfg.save_state({"picked": False, "target": "#0000FF"})):
            self.run_main("set-brightness", "3")
        self.assertNotEqual(kb.lit[-1].color, (255, 0, 0))
        self.assertIs(cfg.load_state()["picked"], False)

    def test_a_bad_colour_keeps_the_rainbow(self):
        cfg.save_rainbow(True)
        self.assertEqual(self.apply("apply", "--color", "nope", kb=FakeKb())[0], 1)
        self.assertIs(cfg.effect_override().get("rainbow"), True)

    def test_stored_brightness_does_not_read_the_keys(self):
        # after music the table still holds full-brightness bars
        cfg.save_state({"brightness": 2, "target_rgb": [255, 0, 0], "effect": "static"})
        kb = FakeKb()
        full = lighting.calibrate(RED, 5)
        kb.read_table = lambda pages=None: [(slot, *full) for slot in KEY_SLOTS]
        self.apply("apply", "--color", "#ff0000", "--exact", "--stored-brightness", kb=kb)
        self.assertEqual(kb.lit[-1].brightness, 2)


class MusicHandback(unittest.TestCase):
    def music(self, **run):
        kb = mock.Mock(transport="wired")
        args = cli.build_parser().parse_args(["music", "--test"])

        def fake_run(kb, opts, on_start, reload):
            on_start("test pattern")
            if "error" in run:
                raise run["error"]
            return 20.0, None
        with mock.patch.object(music, "run", fake_run), redirect_stdout(io.StringIO()), \
                mock.patch.object(controller, "main", return_value=0) as theme:
            try:
                cli.cmd_music(kb, args)
            except OSError as exc:
                self.assertIs(exc, run.get("error"))
            else:
                self.assertNotIn("error", run)
        kb.close.assert_called()
        return theme

    def test_the_stored_brightness_comes_back(self):
        self.assertIn("--stored-brightness", self.music().call_args.args[0])

    def test_the_theme_comes_back_after_an_error(self):
        self.music(error=OSError(errno.EPIPE, "Broken pipe")).assert_called_once()

    def test_a_dry_run_leaves_the_keyboard_alone(self):
        for after in ("theme", "static"):
            with redirect_stdout(io.StringIO()), \
                    mock.patch.object(cli, "open_keyboard") as opened, \
                    mock.patch.object(controller, "main") as theme:
                self.assertEqual(cli.main(["--dry-run", "music", "--test", "--seconds", "0.1",
                                           "--after", after]), 0)
            opened.assert_not_called()
            theme.assert_not_called()


if __name__ == "__main__":
    unittest.main()
