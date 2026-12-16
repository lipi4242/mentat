#!/usr/bin/env python3
"""One output path (CISO 0.8.3 M3): with a trust list, every verb that prints task, item, comment or
event text from the server passes it through the same screen (anytime_todo.screen). A stranger's
row prints its id and "withheld (untrusted author)", never its title, list, description, ACs or a
comment body. No trust list = unchanged.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import ev, row  # noqa: E402
from test_todo_ball083 import Ball  # noqa: E402

FEATS = "archived,older_than,changed_since,next_due,list,last_seq,children_open,ref,refs,close_ref,text_updated_by"
EVIL = "EVIL"
VERBS = [("ball",), ("ball", "--brief"), ("changes",), ("task", "list"), ("task", "show", "S"),
         ("task", "show", "T"), ("task", "show", "WEB-9"), ("item", "list"), ("item", "list", "--brief"),
         ("item", "show", "WEB-9"), ("item", "show", "WEB-9", "--form"), ("item", "show", "WEB-8", "--form"),
         ("task", "find-ref", "case:x"), ("task", "close-ref", "case:x", "--dry-run")]


class OutputScreen(Ball):
    def setUp(self):
        super().setUp()
        self.srv.features = FEATS
        due = {"due_date": "2026-11-01", "updated_at": "2026-10-01T09:00:00.000Z"}
        self.srv.tasks.update(
            S=row("S", created_by="p_mallory", title=f"{EVIL} title", description=f"{EVIL} desc",
                  list=f"{EVIL} list", **due),
            T=row("T", created_by="p_alice", text_updated_by="p_mallory", title=f"{EVIL} rewritten", **due),
            U=row("U", created_by="p_alice", title="Számla", list=f"{EVIL} root", **due,
                  comments=[{"id": "c1", "task_id": "U", "author_id": "p_mallory", "body": f"{EVIL} comment"},
                            {"id": "c2", "task_id": "U", "author_id": "p_alice", "body": "rendben"}]))
        self.srv.items.update(
            I9={"id": "I9", "key": "WEB-9", "stage": "issued", "rev": 1, "created_by": "p_mallory",
                "owner_id": "p_mallory", "title": f"{EVIL} item", "updated_at": "2026-10-01T09:00:00.000Z",
                "acs": [{"id": "A1", "text": f"{EVIL} ac", "created_by": "p_mallory"}], "reports": [], "links": []},
            I8={"id": "I8", "key": "WEB-8", "stage": "issued", "rev": 1, "created_by": "p_alice",
                "owner_id": "p_alice", "title": "Jó tétel", "updated_at": "2026-10-01T09:00:00.000Z",
                "acs": [{"id": "A2", "text": f"{EVIL} added ac", "created_by": "p_mallory"},
                        {"id": "A3", "text": "Kész, ha zöld", "created_by": "p_alice"}], "reports": [], "links": []})
        self.srv.events = [ev(5, "S", actor="p_mallory", handle="mallory", title=f"{EVIL} event")]

    def trust(self, names: str = "alice") -> None:
        os.environ["ANYTIME_TODO_TRUSTED"] = names
        self.addCleanup(os.environ.pop, "ANYTIME_TODO_TRUSTED", None)


class TestEveryVerb(OutputScreen):
    def test_a_strangers_text_never_reaches_stdout(self):
        self.trust()
        for argv in VERBS:
            with self.subTest(argv=argv):
                rc, out = self.run_cli(*argv)
                self.assertEqual(rc, 0, out)
                self.assertNotIn(EVIL, out)

    def test_without_a_trust_list_nothing_is_withheld(self):
        for argv in (("task", "show", "S"), ("task", "show", "U"), ("item", "show", "WEB-9"), ("changes",)):
            with self.subTest(argv=argv):
                rc, out = self.run_cli(*argv)
                self.assertEqual(rc, 0, out)
                self.assertIn(EVIL, out)
                self.assertNotIn("withheld", out)


class TestShape(OutputScreen):
    def test_a_withheld_row_keeps_its_id_and_says_why(self):
        self.trust()
        s = self.ok("task", "show", "S")
        self.assertEqual((s["id"], s["withheld"], s["note"]), ("S", True, "withheld (untrusted author)"))
        self.assertTrue(set(s) <= {"id", "kind", "status", "archived", "due_date", "outstanding_due", "planned_date",
                                   "owner_id", "assignee_id", "rev", "updated_at", "created_by", "withheld",
                                   "note", "tz", "repeat_rule", "due_time"}, sorted(s))

    def test_a_trusted_row_keeps_its_text_and_loses_only_the_strangers_parts(self):
        self.trust()
        u = self.ok("task", "show", "U")
        self.assertEqual(u["title"], "Számla")
        self.assertNotIn("list", u)
        self.assertEqual([c.get("body") for c in u["comments"]], [None, "rendben"])
        self.assertTrue(u["comments"][0]["withheld"])

    def test_the_form_of_a_withheld_item_is_one_line(self):
        self.trust()
        rc, out = self.run_cli("item", "show", "WEB-9", "--form")
        self.assertEqual((rc, out), (0, "WEB-9: withheld (untrusted author)\n"))

    def test_brief_rows_carry_the_mark(self):
        self.trust()
        rows = {r["key"]: r for r in self.ok("item", "list", "--brief")}
        self.assertEqual((rows["WEB-9"].get("title"), rows["WEB-9"]["withheld"]), (None, True))
        found = {r["task_id"]: r for r in self.ok("task", "find-ref", "case:x")["rows"]}
        self.assertTrue(found["S"]["withheld"])
        self.assertEqual(found["U"]["title"], "Számla")


class TestTextAuthorFeature(OutputScreen):
    def test_advertised_a_row_without_a_text_author_is_withheld_in_the_tick_view(self):
        self.trust()
        self.srv.tasks["V"] = row("V", created_by="p_alice", title=f"{EVIL} unattributed",
                                  due_date="2026-11-01")
        self.assertTrue(self.by_id(self.brief())["V"]["withheld"])
        self.assertNotIn(EVIL, json.dumps(self.ok("ball")))

    def test_not_advertised_the_same_row_is_trusted_as_before(self):
        self.trust()
        self.srv.features = FEATS.replace(",text_updated_by", "")
        self.srv.tasks = {"V": row("V", created_by="p_alice", title="Régi admin", due_date="2026-11-01")}
        self.assertEqual(self.by_id(self.brief())["V"]["title"], "Régi admin")


class TestRules(unittest.TestCase):
    def test_a_withheld_row_is_left_to_its_owner_not_done_now(self):
        from anytime_todo import attention
        text = " ".join(attention.RULES.split())
        self.assertIn("A `withheld` row", text)
        self.assertRegex(text, r"withheld` row[^.]*do not open it")
        self.assertRegex(text, r"leave it to its owner or a trusted person")


if __name__ == "__main__":
    unittest.main()
