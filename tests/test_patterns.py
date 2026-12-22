"""Looks on a keyboard that behaves like the measured one: what is shown, when the table is
sent, and what survives."""
import json
import unittest
from unittest import mock

from aula_f75 import cli, lighting, transition
from aula_f75.device import Busy, NotFound, Rejected
from aula_f75.layout import KEYS, KEY_SLOTS
from theme import config as cfg
from theme import controller, looks
import test_reliability
import test_theme
from test_theme import FakeKb

RED, BLUE = (255, 0, 0), (0, 0, 255)
OWN = json.dumps({"kind": "solid", "color": "#0000FF", "keys": {"w": "#FF0000", "f1": "#FFFFFF"}})
OTHER_THEME = 'accent = "#00ff00"\nred = "#ff0000"\n'


class Keys(FakeKb):
    """Keeps the stored table apart from what the keys show, as the keyboard does."""

    def __init__(self, transport="wired"):
        super().__init__(transport)
        self.table, self.live, self.events, self.fail_fast = {}, {}, [], False

    def light(self, effect, fast=False):
        super().light(effect)
        self.events.append(("fast " if fast else "") + effect.mode)
        colours = (self.table if effect.mode == "custom" else
                   dict.fromkeys(KEY_SLOTS, effect.color) if effect.mode == "static" and effect.color else {})
        self.live = {s: lighting.calibrate(c, effect.brightness) for s, c in colours.items()}

    def key_colors(self, table, brightness=5, fast=False):
        if fast and self.fail_fast:
            raise Rejected("nak")
        self.events.append("fast table" if fast else "table")
        self.table = {s: tuple(table[s * 4 + 1:s * 4 + 4]) for s in KEY_SLOTS}
        self.light(lighting.pattern(brightness), fast)

    def frame(self, colours):
        self.events.append("frame")
        self.last_frame = colours

    def read_table(self, pages=9):
        return [(s, *self.live.get(s, (0, 0, 0))) for s in range(pages * 16)]


class OnKeys(test_theme.Isolated):
    apply = test_theme.Apply.apply

    def setUp(self):
        super().setUp()
        p = mock.patch("time.sleep")
        p.start()
        self.addCleanup(p.stop)
        self.kb = Keys()

    def do(self, *argv, kb=None):
        """The events of one f75ctl theme command, which must succeed."""
        kb = kb or self.kb
        kb.events.clear()
        self.assertEqual(self.apply(*argv, kb=kb)[0], 0, self.log())
        return kb.events

    def theme(self, text=OTHER_THEME, name="other"):
        (self.state / "theme/colors.toml").write_text(text)
        (self.state / "theme.name").write_text(name)

    def assertShown(self, look, level=5, kb=None):
        look = looks.clean(look if isinstance(look, dict) else looks.BUILTIN[look][1])
        want = looks.render(look, controller.theme_roles(controller.load_config())[0])
        self.assertEqual((kb or self.kb).live,
                         {s: lighting.calibrate(c, level) for s, c in want.items()})


class Survives(OnKeys):
    def test_theme_change_recolours_a_theme_look(self):
        self.do("look", "duo")
        self.assertShown("duo")
        before = self.kb.live
        self.theme()
        self.do("apply")
        self.assertShown("duo")
        self.assertNotEqual(self.kb.live, before)

    def test_theme_change_leaves_own_colours(self):
        self.do("look", OWN)
        before = self.kb.live
        self.theme()
        self.do("apply")
        self.assertEqual(self.kb.live, before)
        self.assertEqual(self.kb.live[KEYS["w"][0]], lighting.calibrate(RED))

    def test_replugging(self):
        self.do("look", OWN)
        fresh = Keys()                      # shows something else until told
        self.assertIn("table", self.do("apply", kb=fresh))
        self.assertShown(json.loads(OWN), kb=fresh)

    def test_an_effect_and_back(self):
        self.do("look", "sunset")
        self.assertEqual(self.do("set-effect", "breath"), ["breath"])
        self.assertEqual(self.kb.lit[-1].color, (255, 176, 0))       # the look's main colour
        self.assertEqual(cfg.load_state()["keys"], "")
        self.assertIn("table", self.do("set-effect", "static"))
        self.assertShown("sunset")

    def test_the_rainbow_and_back(self):
        self.do("look", "sunset")
        self.assertEqual(self.do("set-rainbow", "on"), ["static"])
        self.do("set-rainbow", "off")
        self.assertShown("sunset")

    def test_music(self):
        self.do("look", "sunset")
        self.do("set-brightness", "2")
        self.kb.live = dict.fromkeys(KEY_SLOTS, (168, 0, 0))         # the last bars
        self.do("apply", "--stored-brightness")
        self.assertShown("sunset", 2)

    def test_unplugged_keyboard_shows_the_choice_later(self):
        code, _ = self.apply("look", "sunset", "--strict", error=NotFound("no keyboard"))
        self.assertEqual(code, 3)
        self.do("apply")
        self.assertShown("sunset")

    def test_over_the_dongle(self):
        kb = Keys("wireless")
        self.assertEqual(self.do("look", "duo", kb=kb), ["table", "custom"])
        self.assertShown("duo", kb=kb)
        # nothing can be read back, so the table is always sent
        self.assertEqual(self.do("set-brightness", "2", kb=kb), ["table", "custom"])

    def test_over_the_dongle_a_table_arrives_behind_one_colour(self):
        kb = Keys("wireless")
        self.do("look", "duo", kb=kb)
        self.assertEqual(self.do("look", "sunset", kb=kb), ["static", "table", "custom"])
        self.assertShown("sunset", kb=kb)
        self.do("look", "white", kb=kb)         # one colour is already showing
        self.assertEqual(self.do("look", "sunset", kb=kb), ["table", "custom"])

    def test_a_look_with_own_colours_needs_no_theme(self):
        (self.state / "theme/colors.toml").unlink()
        self.do("look", OWN)
        self.assertEqual(self.apply("look", "duo", kb=self.kb)[0], 1)


class Choosing(OnKeys):
    def test_a_pattern_stops_an_effect_that_would_hide_it(self):
        self.do("set-effect", "breath")
        self.do("look", "white")
        self.assertEqual(controller.load_config()["effect"], "breath")
        self.do("look", "sunset")
        self.assertEqual(controller.load_config()["effect"], "static")

    def test_a_look_turns_the_rainbow_off(self):
        self.do("set-rainbow", "on")
        self.do("look", "theme")
        self.assertNotIn("rainbow", cfg.effect_override())

    def test_a_saved_look_brings_its_motion(self):
        self.do("look", "sunset")
        self.do("set-effect", "ripples", "--speed", "1")
        self.do("save-look", "Calm")
        self.do("reset")
        self.do("set-effect", "static", "--speed", "4")
        self.do("look", "calm")
        c = controller.load_config()
        self.assertEqual((c["effect"], c["speed"], self.kb.lit[-1].mode), ("ripples", 1, "ripples"))

    def test_a_look_of_one_colour_uses_the_static_effect(self):
        same = {"kind": "gradient", "stops": ["#FF0000", "#FF0000"], "direction": "right"}
        self.do("look", json.dumps(same))
        self.assertEqual(self.kb.lit[-1].mode, "static")
        self.do("look", json.dumps({"kind": "solid", "color": "#FF0000",
                                    "keys": dict.fromkeys(KEYS, "#110000")}))
        # not the main colour, which would be the red below
        self.assertEqual((self.kb.lit[-1].mode, self.kb.lit[-1].color), ("static", (17, 0, 0)))

    def test_next_and_previous(self):
        ids = list(looks.BUILTIN)
        self.do("look", "previous")
        self.assertEqual(self.run_main("look")[1].strip(), ids[-1])
        self.do("look", "next")
        self.do("look", "next")
        self.assertEqual(self.run_main("look")[1].strip(), ids[1])
        self.do("look", OWN)
        self.assertEqual(json.loads(self.run_main("look")[1]), looks.clean(json.loads(OWN)))
        self.do("look", "next")
        self.assertEqual(self.run_main("look")[1].strip(), ids[0])

    def test_bad_looks_change_nothing(self):
        for bad in ("nope", "{", '{"kind": 1}', "{" + '"a":[' * 5000, '{"x":"' + "y" * 20000 + '"}'):
            with mock.patch("sys.stderr"):
                self.assertEqual(self.apply("look", bad, kb=self.kb)[0], 1)
        self.assertEqual(self.kb.events, [])
        self.assertFalse(cfg.LOOK_FILE.exists())

    def test_a_colour_for_now_ends_at_the_next_theme_change(self):
        self.do("look", "sunset")
        self.do("apply", "--color", "#0000ff", "--exact")
        self.do("set-brightness", "4")
        self.assertEqual(self.kb.lit[-1].color, BLUE)
        self.theme()
        self.do("apply")
        self.assertShown("sunset", 4)

    def test_choosing_a_look_unplugged_ends_a_colour_for_now(self):
        self.do("apply", "--color", "#0000ff", "--exact")
        self.apply("look", "sunset", error=NotFound("no keyboard"))
        self.do("set-brightness", "4")
        self.assertShown("sunset", 4)

    def test_pin_commands(self):
        self.pin("#304860", exact=False)
        self.do("apply")
        colour = self.kb.lit[-1].color
        self.do("set-brightness", "3")
        self.theme()
        self.do("apply")
        self.assertEqual(self.kb.lit[-1].color, colour)
        self.do("unpin")
        self.assertEqual(self.look(), looks.DEFAULT)
        self.do("look", "sunset")
        self.do("unpin")                                # a pattern is not a pin
        self.assertEqual(self.look()["kind"], "gradient")
        self.assertEqual(self.do("apply", "--pin", "--color", "#0000ff", "--exact", "--dry-run"), [])
        self.assertEqual(self.look()["kind"], "gradient")


class TableShortcut(OnKeys):
    def setUp(self):
        super().setUp()
        self.do("look", "sunset")

    def test_a_new_brightness_sends_only_the_effect(self):
        self.assertEqual(self.do("set-brightness", "2"), ["custom"])
        self.assertShown("sunset", 2)

    def test_not_when_the_keys_show_something_else(self):
        self.kb.light(lighting.Effect("static", RED))           # f75ctl light, Fn keys, a replug
        self.assertEqual(self.do("set-brightness", "2"), ["table", "custom"])

    def test_not_after_f75ctl_wrote_another_table(self):
        # the same top row, which is all that page 0 shows
        args = mock.Mock(assign=["w=00ff00"], default="000000", brightness=5, dry_run=False)
        cli.cmd_keycolors(mock.Mock(), args)
        self.assertEqual(self.do("set-brightness", "2"), ["table", "custom"])

    def test_not_after_a_failed_write(self):
        with mock.patch.object(self.kb, "key_colors", side_effect=Rejected("nak")):
            self.assertEqual(self.apply("look", "ocean", kb=self.kb)[0], 1)
        cfg.save_look(looks.clean(looks.BUILTIN["sunset"][1]))
        self.assertEqual(self.do("set-brightness", "2"), ["table", "custom"])

    def test_not_when_the_top_row_is_dark(self):
        self.do("look", '{"kind": "solid", "color": "#000000", "keys": {"w": "#FF0000"}}')
        self.assertEqual(self.do("set-brightness", "2"), ["table", "custom"])


class Brightness(OnKeys):
    def level_after(self, look, level, change=None):
        """The level an apply keeps after the user chose `level` with the Fn keys."""
        self.do("look", look)
        self.kb.light(lighting.pattern(level))
        for slot, rgb in (change or {}).items():
            self.kb.live[slot] = rgb
        self.do("apply")
        return cfg.load_state()["brightness"]

    def test_read_from_patterns(self):
        for look in ("duo", "layers", "focus", "arena", "sunset", "spectrum"):
            for level in range(1, 6):
                self.assertEqual(self.level_after(look, level), level, (look, level))

    def test_a_few_odd_keys_do_not_matter(self):
        self.assertEqual(self.level_after("sunset", 3, {3: (0, 0, 0), 7: (9, 200, 9)}), 3)

    def test_unknown_colours_keep_the_stored_level(self):
        self.assertEqual(self.level_after("sunset", 3, dict.fromkeys(range(1, 14), (9, 200, 9))), 5)
        self.assertEqual(self.level_after("sunset", 3, dict.fromkeys(range(1, 14), (0, 0, 0))), 5)

    def test_a_dark_row_can_not_tell(self):
        black = dict.fromkeys(KEY_SLOTS, (0, 0, 0))
        self.assertIsNone(lighting.infer_level(black, black))


class Animated(OnKeys):
    def test_pattern_frames_and_order(self):
        self.do("look", "sunset")
        old = self.kb.live
        self.kb.events.clear()
        frames = []
        with mock.patch.object(self.kb, "frame", side_effect=lambda c: (
                frames.append(dict(c)), self.kb.events.append("frame"))):
            self.do("look", "ocean")
        # old frame, the new table and its effect at live pacing, then only frames
        self.assertEqual(self.kb.events[:3], ["frame", "fast table", "fast custom"])
        self.assertEqual(set(self.kb.events[3:]), {"frame"})
        self.assertEqual((frames[0], frames[-1]), (old, self.kb.live))
        self.assertShown("ocean")

    def test_between_one_colour_and_a_pattern(self):
        self.do("apply")
        self.assertEqual(self.do("look", "sunset")[:3], ["frame", "fast table", "fast custom"])
        self.assertEqual(self.do("look", "theme")[:2], ["frame", "fast static"])

    def test_the_change_runs_along_the_new_look(self):
        self.do("apply")
        for look in ("sunset", "candy", "duo"):
            with mock.patch("theme.controller.transition.run") as run:
                self.do("look", look)
            self.assertEqual(run.call_args.args[-1], looks.sweep(looks.clean(looks.BUILTIN[look][1])))

    def test_a_rejected_table_is_written_plainly(self):
        self.do("apply")
        self.kb.fail_fast = True
        self.assertEqual(self.do("look", "sunset"), ["frame", "table", "custom"])
        self.assertShown("sunset")

    def test_a_frame_rejected_half_way_still_ends_on_the_look(self):
        kb = mock.Mock(transport="wired")
        kb.frame.side_effect = [None, None, Rejected("nak")]
        new = dict.fromkeys(KEY_SLOTS, BLUE)
        transition.run(kb, dict.fromkeys(KEY_SLOTS, RED), new, lighting.pattern(3))
        self.assertEqual(kb.key_colors.call_args, mock.call(lighting.color_table(new), 3))

    def test_the_fast_table_on_the_wire(self):
        dev = test_reliability.FlakyDevice()
        table = lighting.color_table({1: RED})
        test_reliability.wired(dev).key_colors(table, 2, fast=True)
        self.assertEqual([p[:2] for p in dev.sent[:2]], [b"\x04\x18", b"\x04\x23"])
        self.assertEqual((dev.sent[1][8], b"".join(dev.sent[2:11])), (9, table))
        self.assertEqual([p[:2].hex() for p in dev.sent[11:15]], ["0402", "04f0", "0418", "0413"])
        self.assertEqual(dev.sent[15][:16], lighting.pattern(2).payload())

    def test_a_brush_stroke_is_not_animated(self):
        self.do("look", "sunset")
        look = {**looks.BUILTIN["sunset"][1], "keys": {"w": "#FFFFFF"}}
        self.assertEqual(self.do("look", json.dumps(look)), ["table", "custom"])

    def test_no_start_from_colours_that_were_not_shown(self):
        self.do("set-rainbow", "on")
        self.assertNotIn("frame", self.do("look", "sunset"))


class Together(OnKeys):
    def test_a_look_chosen_while_waiting_is_the_one_shown(self):
        def opener(*_):
            controller.choose_look("ocean")
            return self.kb
        with mock.patch("theme.controller.open_keyboard", side_effect=opener):
            self.run_main("look", "sunset")
        self.assertShown("ocean")

    def test_a_brightness_does_not_undo_what_an_apply_saved_meanwhile(self):
        self.do("look", "sunset")
        self.apply("set-brightness", "2", error=Busy("busy"))
        state = cfg.load_state()
        self.assertEqual((state["brightness"], len(state["keys"])), (2, 480))

    def test_every_change_touches_the_file_the_widgets_watch(self):
        self.do("look", "sunset")
        for argv in (["set-transition", "fade"], ["save-look", "A"], ["rename-look", "a", "B"],
                     ["delete-look", "a"], ["set-speed", "2"]):
            before = cfg.STATE_FILE.stat().st_ino
            self.assertEqual(self.run_main(*argv)[0], 0)
            self.assertNotEqual(cfg.STATE_FILE.stat().st_ino, before, argv)

    def test_verify_checks_every_key(self):
        self.do("look", "sunset", )
        self.assertEqual(self.apply("apply", "--verify", kb=self.kb)[0], 0)
        self.assertIn("verified=True", self.log())
        with mock.patch.object(self.kb, "read_table", return_value=[(s, 1, 2, 3) for s in KEY_SLOTS]):
            self.assertEqual(self.apply("apply", "--verify", kb=self.kb)[0], 1)


if __name__ == "__main__":
    unittest.main()
