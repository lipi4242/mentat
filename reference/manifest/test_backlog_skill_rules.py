"""The `backlog` skill (0.8.3) in both languages: the MUST rules near the top, the tick routine
(changes → ball --brief → work → ack, then `--mark todo_labda`), every attention reason, the
exit codes, and the verb reference beside it. Each file stays under 150 lines.

Measured: agents kept commitments in markdown, left finished work open, and stayed silent on
comments addressed to them; the attention reasons and the new verbs had no skill text."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import pathlib
import re
import unittest

SKILL = pathlib.Path(__file__).resolve().parent.parent.parent / "skills" / "backlog"
MUST = {"en": "## MUST — always, without being asked", "hu": "## KÖTELEZŐ — mindig, kérés nélkül"}
REASONS = ("changed", "issued", "review", "woke", "overdue", "stale", "container_done",
           "stale_draft", "review_due", "bulk", "withheld")
IN_SKILL = ("todo ball --brief", "todo changes --ack", "todo ack --batch", "todo task close",
            "todo task snooze", "python3 -m anytime_engine.tick --mark todo_labda", "`3`")
IN_VERBS = ("task close REF --reason", "--evidence kind:value", "task snooze REF --until",
            "ack --batch", "task ref REF --add", "task find-ref", "task close-ref", "--include-due",
            "--dry-run", "item receipt", '"already": true', "`0`", "`1`", "`2`", "`3`")


def text(name: str) -> str:
    return (SKILL / name).read_text(encoding="utf-8")


class BacklogSkill(unittest.TestCase):
    def test_must_section_comes_before_the_first_step(self):
        for lang, head in MUST.items():
            t = text("SKILL.%s.md" % lang)
            self.assertTrue(head in t, lang)
            self.assertLess(t.index(head), t.index("## " + ("Step 0" if lang == "en" else "0. lépés")), lang)
            self.assertEqual(len(re.findall(r"^[1-4]\. \*\*", t[t.index(head):].split("\n## ")[0], re.M)), 4, lang)

    def test_the_tick_routine_and_every_reason(self):
        for lang in MUST:
            t = text("SKILL.%s.md" % lang)
            for phrase in IN_SKILL + tuple("`%s`" % r for r in REASONS):
                self.assertTrue(phrase in t, (lang, phrase))
            self.assertIn("verbs.%s.md" % lang, t, lang)

    def test_the_verb_reference(self):
        for lang in MUST:
            t = text("verbs.%s.md" % lang)
            for phrase in IN_VERBS:
                self.assertTrue(phrase in t, (lang, phrase))

    def test_both_languages_stay_in_step_and_short(self):
        for name in ("SKILL", "verbs"):
            en, hu = text("%s.en.md" % name), text("%s.hu.md" % name)
            self.assertEqual(en.count("\n## "), hu.count("\n## "), name)
            self.assertEqual(en.count("`todo "), hu.count("`todo "), name)
            for t in (en, hu):
                self.assertLess(len(t.splitlines()), 150, name)


if __name__ == "__main__":
    unittest.main()
