"""The panel's drawing of the keys (ui/Keys.js) against the library's layout."""
import json
import unittest
from pathlib import Path

from aula_f75.layout import GROUPS, KEYS, KEY_SLOTS, POS, RECTS

KEYS_JS = Path(__file__).resolve().parent.parent / "ui/Keys.js"


class KeysJs(unittest.TestCase):
    def test_same_keys_places_and_groups_in_slot_order(self):
        lines = [l.strip().rstrip(",") for l in KEYS_JS.read_text().splitlines()
                 if l.startswith('  {"name"')]
        drawn = [json.loads(l) for l in lines]
        self.assertEqual([k["slot"] for k in drawn], KEY_SLOTS)
        for k in drawn:
            slot = k["slot"]
            self.assertEqual(KEYS[k["name"]][0], slot)
            self.assertEqual((k["x"], k["y"], k["w"], k["h"]), RECTS[slot], k["name"])
            self.assertEqual((k["row"], k["col"]), POS[slot], k["name"])
            self.assertIn(k["name"], GROUPS[k["group"]])

    def test_every_key_is_in_one_group(self):
        self.assertEqual(sorted(k for names in GROUPS.values() for k in names), sorted(KEYS))


if __name__ == "__main__":
    unittest.main()
