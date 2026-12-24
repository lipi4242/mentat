"""A gazdának szóló üzenetek: mind mondja, mi a baj és mi a lépés, és egyikben sincs belső szakszó."""
import inspect
import re
import unittest

from fleet import uzenet

GIVEN = {"a": "zeno", "n": 3, "mb": 1900, "limit": 1500, "hours": 7, "minutes": 30, "home": "egy", "here": "ketto",
         "host": "egy", "days": 2, "tag": "v1.2.3", "waiting": ["anna", "bela"],
         "names": ["anna", "bela"], "files": [".claude/settings.json"]}
JARGON = re.compile(r"\b(postcheck|poller|pid|RC|409|unit|reconcile|restart|registry|checkout|box|tick\w*|karantén\w*|uniton|None)\b")


class Texts(unittest.TestCase):
    def all(self):
        for name, f in inspect.getmembers(uzenet, inspect.isfunction):
            yield name, f(**{p: GIVEN[p] for p in inspect.signature(f).parameters})

    def test_problem_first_then_one_sentence_to_type(self):
        for name, text in self.all():
            with self.subTest(name):
                self.assertLess(len(text), 420)
                self.assertRegex(text, "^(🔴|⚠️|📦|✅) ")
                self.assertEqual(name != "current", "rd be egy munkamenetednek" in text)
                outside = re.sub("„.*?”", "", text)  # az idézett mondat a munkamenetnek szól
                self.assertIsNone(JARGON.search(outside), outside)
                self.assertNotIn("fleet ", outside)

    def test_behind_names_who_is_left(self):
        self.assertIn("--only anna --only bela", uzenet.behind("egy", 1, "v1.2.3", ["anna", "bela"]))
        self.assertNotIn("None", uzenet.behind("egy", 1, None, []))


if __name__ == "__main__":
    unittest.main()
