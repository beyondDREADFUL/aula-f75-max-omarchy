"""Looks: the pure part (theme/looks.py) and the files they are kept in."""
import json
import random
import unittest
from unittest import mock

from aula_f75.layout import KEYS, KEY_SLOTS
from theme import config as cfg
from theme import controller, looks
from test_theme import CONFIG, Isolated, StateDir

ODD = [(0, 0, 0), (255, 255, 255), (128, 128, 128), (255, 0, 0), (0, 0, 255), (1, 0, 0)]
WASD = {"kind": "solid", "color": "#101010", "keys": {"w": "#FF0000", "esc": "accent"}}


class Pure(unittest.TestCase):
    def test_every_builtin_colours_every_key_on_odd_palettes(self):
        rng = random.Random(1)
        palettes = [(t, o) for t in ODD for o in ([], [t], ODD)]
        palettes += [(tuple(rng.randrange(256) for _ in range(3)),
                      [tuple(rng.randrange(256) for _ in range(3)) for _ in range(rng.randrange(6))])
                     for _ in range(30)]
        for target, others in palettes:
            roles = looks.roles(target, others)
            self.assertEqual(tuple(roles), looks.ROLES)
            for look_id, (_, look) in looks.BUILTIN.items():
                look = looks.clean(look)
                keys = looks.render(look, roles)
                self.assertEqual(sorted(keys), KEY_SLOTS)
                for rgb in [*keys.values(), looks.main_colour(look, roles)]:
                    self.assertTrue(len(rgb) == 3 and all(type(c) is int and 0 <= c <= 255
                                                          for c in rgb), (look_id, target, rgb))

    def test_a_change_runs_the_way_the_look_does(self):
        def order(look, *names):
            path = looks.sweep(looks.clean(looks.BUILTIN[look][1]))
            self.assertEqual((sorted(path), min(path.values())), (KEY_SLOTS, 0.0))
            self.assertLessEqual(max(path.values()), 1.0)
            starts = [path[KEYS[n][0]] for n in names]
            self.assertEqual(starts, sorted(starts), (look, names))
            self.assertLess(starts[0], starts[-1])
            return path
        sunset = order("sunset", "f6", "6", "t", "g", "b", "space")
        self.assertEqual(sunset[KEYS["esc"][0]], sunset[KEYS["f12"][0]])      # the whole row at once
        order("aurora", "tab", "q", "t", "p", "backslash", "pageup")
        order("ocean", "esc", "3", "g", "slash", "right")
        order("candy", "h", "g", "a", "tab", "esc")
        order("candy", "h", "k", "enter", "right")
        order("duo", "h", "a", "f6", "esc")                 # letters and numbers, then the rest
        order("arena", "h", "tab", "f12", "space", "esc", "w")
        for look in ("theme", "white"):
            self.assertEqual(set(looks.sweep(looks.BUILTIN[look][1]).values()), {0.0})

    def test_a_solid_theme_look_is_the_accent_itself(self):
        keys = looks.render(looks.DEFAULT, looks.roles((32, 169, 244), []))
        self.assertEqual(set(keys.values()), {(32, 169, 244)})

    def test_garbage_is_a_value_error(self):
        for bad in (None, 3, "solid", [], {}, {"kind": "x"}, {"kind": ["solid"]}, {"kind": "solid"},
                    {"kind": "solid", "color": []}, {"kind": "solid", "color": "red"},
                    {"kind": "zones"}, {"kind": "zones", "zones": {"wasd": "#FFFFFF"}},
                    {"kind": "gradient", "stops": ["#FFFFFF"]},
                    {"kind": "gradient", "stops": ["#FFFFFF"] * 6},
                    {"kind": "gradient", "stops": ["accent", "dim"], "direction": {}},
                    {"kind": "solid", "color": "dim", "keys": {"nokey": "#FFFFFF"}},
                    {"kind": "solid", "color": "dim", "keys": ["w"]},
                    {"kind": "solid", "color": "dim", "keys": {"w": None}}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                looks.clean(bad)

    def test_clean_is_stable_and_drops_extra_fields(self):
        look = looks.clean({**WASD, "color": "101010", "evil": 1})
        self.assertEqual(look, looks.clean(look))
        self.assertEqual(look["color"], "#101010")
        self.assertNotIn("evil", look)
        self.assertEqual(list(look["keys"]), ["esc", "w"])       # keyboard order
        self.assertTrue(looks.follows_theme(look))

    def test_a_dark_base_does_not_stand_for_the_look(self):
        roles = looks.roles((255, 0, 0), [])
        self.assertEqual(looks.main_colour(looks.clean(WASD), roles), (255, 0, 0))


class SavedLooks(Isolated):
    def saved(self):
        return json.loads(cfg.LOOKS_FILE.read_text())["looks"]

    def test_save_rename_delete(self):
        cfg.save_look(looks.clean(WASD))
        cfg.save_effect("breath", 1)
        self.assertEqual(self.run_main("save-look", "  Late   Night ")[1], "late-night\n")
        entry = self.saved()[0]
        self.assertEqual((entry["name"], entry["effect"], entry["speed"], entry["rainbow"]),
                         ("Late Night", "breath", 1, False))
        self.assertEqual(entry["look"], looks.clean(WASD))
        self.assertEqual(self.run_main("look")[1], "late-night\n")
        self.assertEqual(self.run_main("rename-look", "late-night", "Desk")[0], 0)
        self.assertIn("* late-night  Desk", self.run_main("looks")[1])
        self.assertEqual(self.run_main("delete-look", "late-night")[0], 0)
        self.assertEqual(self.saved(), [])
        self.assertEqual(self.look(), looks.clean(WASD))        # the keys keep it

    def test_ids_are_unique_slugs_and_never_reserved(self):
        for name, want in (("Theme", "theme-2"), ("Next", "next-2"), ("Æble på!", "ble-pa"),
                           ("夜", "look"), ("朝", "look-2"), ("⑴" * 40, None)):
            got = controller.save_look_as(name)
            if want:
                self.assertEqual(got, want)
        self.assertEqual(len({e["id"] for e in cfg.load_looks()}), 6)

    def test_the_same_name_replaces(self):
        controller.save_look_as("Desk")
        controller.choose_look("sunset")
        self.assertEqual(controller.save_look_as("desk"), "desk")
        self.assertEqual([e["look"]["kind"] for e in cfg.load_looks()], ["gradient"])

    def test_bad_names_and_ids(self):
        for name in ("", "  ", "x" * 41, "a\x07b", "\udcff", None, 3):
            with self.assertRaises(ValueError):
                controller.save_look_as(name)
        for change in (lambda: controller.delete_look("sunset"), lambda: controller.delete_look("x"),
                       lambda: controller.rename_look("theme", "x")):
            with self.assertRaises(ValueError):
                change()
        self.assertFalse(cfg.LOOKS_FILE.exists())

    def test_there_is_a_cap(self):
        for i in range(cfg.MAX_SAVED):
            controller.save_look_as(f"n{i}")
        with self.assertRaises(ValueError):
            controller.save_look_as("one more")
        self.assertEqual(len(cfg.load_looks()), cfg.MAX_SAVED)

    def test_corrupt_files_are_no_looks_and_are_kept(self):
        cfg.LOOKS_FILE.parent.mkdir()
        kept = []
        good = {"id": "ok", "name": "Ok", "look": WASD, "effect": [], "speed": True}
        for text in ("{", "[]", "[" * 100000, '{"looks": 3}', "\0", json.dumps({"looks": [
                good, good, 3, None, {**good, "id": "theme"}, {**good, "id": "../x"},
                {**good, "id": ["a"]}, {**good, "name": 3}, {**good, "look": {}}]})):
            cfg.LOOKS_FILE.write_text(text)
            entries = cfg.load_looks()
            self.assertIn([e["id"] for e in entries], ([], ["ok"]))
            controller.save_look_as("New")
            copies = list(cfg.LOOKS_FILE.parent.glob("looks.json.bad*"))
            self.assertIn(text, [copy.read_text() for copy in copies])
            kept.append(text)
            self.assertEqual(len(copies), len(kept))        # none is written over
            self.assertEqual(self.saved()[-1]["id"], "new")
        self.assertEqual((entries[0]["effect"], entries[0]["speed"]), ("static", 3))

    def test_a_full_disk_leaves_the_file(self):
        cfg.LOOKS_FILE.parent.mkdir()
        cfg.LOOKS_FILE.write_text(text := '{"looks": [3]}')
        with mock.patch("theme.config._write_json", side_effect=OSError("full")), \
                self.assertRaises(OSError):
            controller.save_look_as("New")
        self.assertEqual(cfg.LOOKS_FILE.read_text(), text)

    def test_a_symlinked_file_stays_one(self):
        real = self.state / "dotfiles.json"
        real.write_text('{"looks": []}')
        cfg.LOOKS_FILE.parent.mkdir()
        cfg.LOOKS_FILE.symlink_to(real)
        controller.save_look_as("New")
        self.assertTrue(cfg.LOOKS_FILE.is_symlink())
        self.assertIn("New", real.read_text())


class CurrentLook(StateDir):
    def test_corrupt_files_mean_the_theme(self):
        for text in ("", "{", "[]", "3", '{"look": {"kind": "solid"}}', "[" * 100000):
            cfg.LOOK_FILE.write_text(text)
            self.assertEqual(cfg.load_look(CONFIG), (looks.DEFAULT, "theme"))
        cfg.PIN_FILE.write_text('{"color": "nope"}')
        self.assertEqual(cfg.load_look(CONFIG), (looks.DEFAULT, "theme"))

    def test_a_pin_is_a_look_and_moves_on_the_first_write(self):
        cfg.PIN_FILE.write_text('{"color": "#304860", "exact": true}')
        self.assertEqual(cfg.load_look(CONFIG)[0]["color"], "#304860")
        cfg.PIN_FILE.write_text('{"color": "#304860", "exact": false}')
        look = cfg.load_look(CONFIG)[0]
        self.assertNotEqual(look["color"], "#304860")            # through vivid(), as before
        self.assertTrue(cfg.PIN_FILE.exists())
        cfg.save_look(look)
        self.assertFalse(cfg.PIN_FILE.exists())
        self.assertEqual(cfg.load_look(CONFIG)[0], look)

    def test_corrupt_motion(self):
        for text in ('{"effect": [], "speed": true, "transition": {}, "rainbow": 1}', "[]", "{"):
            cfg.EFFECT_FILE.write_text(text)
            self.assertEqual(cfg.effect_override(), {})

    def test_locks_nest_and_let_go(self):
        with cfg.locked(), cfg.locked():
            pass
        with cfg.locked():
            self.assertTrue(cfg._held)
        self.assertFalse(cfg._held)


if __name__ == "__main__":
    unittest.main()
