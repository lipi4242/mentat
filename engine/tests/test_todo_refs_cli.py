#!/usr/bin/env python3
"""Wave-B ref verbs on the client (design §3.3): `task ref`, `task new --ref`, `task find-ref`,
`task close-ref` (ONE server call, `has_due` stays open, `--dry-run` writes nothing) — all
gated on X-Todo-Features (`ref`, `close_ref`): an older Admin -> exit 3, nothing sent.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import FEATURES, Case083, Fake083, row  # noqa: E402
from _todo_fixture import BASE  # noqa: E402

CASE = "case:alice/42"


class FakeRefs(Fake083):
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        if "ref" not in q:
            return super().do_GET()
        if not self._auth():
            return
        kind, _, value = q["ref"].partition(":")
        hit = [t for t in self.server.tasks.values() if {"kind": kind, "value": value} in t.get("refs", [])]
        self._send(200, hit, {"X-Todo-Features": self.server.features})

    def do_POST(self):  # noqa: N802
        if not self._auth():
            return
        srv, body = self.server, self.body or {}
        path = urlparse(self.path).path[len(BASE):]
        srv.sent.append((self.command, path, copy.deepcopy(body)))
        if path == "/tasks":
            return self._send(201, {"id": "N1", "rev": 1, "deduplicated": True, **body})
        if path == "/tasks/close-ref":
            pages = getattr(srv, "close_pages", None)
            return self._send(200, (pages.pop(0) if len(pages) > 1 else pages[0]) if pages else srv.close_answer)
        t = srv.tasks[path.split("/")[2]]
        if body.get("expected_rev") != t["rev"]:
            return self._send(409, {"error": "stale rev"})
        t["rev"] += 1
        return self._send(200, t)


class Refs(Case083):
    handler = FakeRefs

    def setUp(self):
        super().setUp()
        self.srv.features = FEATURES + ",ref,refs,close_ref"
        ref = [{"kind": "case", "value": "alice/42"}]
        self.srv.tasks.update(A=row("A", refs=ref), R=row("R", refs=ref, repeat_rule="daily"),
                              D=row("D", refs=ref, due_date="2026-12-24"), X=row("X"))
        self.srv.close_answer = {"closed": ["A"], "skipped": [{"id": "R", "reason": "repeating"},
                                                              {"id": "D", "reason": "has_due"}]}

    def ok(self, *argv) -> dict:
        rc, out = self.cli(*argv)
        self.assertEqual(rc, 0, out)
        return json.loads(out)

    def posts(self) -> list:
        return [s for s in self.srv.sent if s[0] in ("POST", "PATCH")]


class TestFindAndClose(Refs):
    def test_find_ref_is_an_exact_lookup_with_a_todo_line_per_row(self):
        out = self.ok("task", "find-ref", CASE, "--json")
        self.assertIn("ref=case%3Aalice%2F42", self.gets("/tasks?ref")[0])
        self.assertIn("archived=0", self.gets("/tasks?ref")[0])
        self.assertEqual(sorted(r["todo"] for r in out["rows"]), ["todo:A", "todo:D", "todo:R"])

    def test_close_ref_is_one_call_and_a_deadline_stays_open(self):
        out = self.ok("task", "close-ref", CASE, "--note", "case closed", "--reason", "done", "--json")
        self.assertEqual(self.posts(), [("POST", "/tasks/close-ref",
                                         {"ref": CASE, "note": "case closed", "reason": "done"})])
        self.assertEqual(out["closed"], ["A"])
        self.assertEqual(out["still_open_deadline"], ["D"])
        self.assertIn({"id": "D", "reason": "has_due", "note": "still open: deadline"}, out["skipped"])

    def test_include_due_is_passed_on_deliberately(self):
        self.ok("task", "close-ref", CASE, "--include-due")
        self.assertIs(self.posts()[0][2]["include_due"], True)

    def test_dry_run_writes_nothing_and_shows_what_would_close(self):
        out = self.ok("task", "close-ref", CASE, "--dry-run")
        self.assertEqual(self.posts(), [])
        self.assertEqual([r["task_id"] for r in out["would_close"]], ["A"])
        self.assertEqual({s["id"]: s["reason"] for s in out["would_skip"]}, {"R": "repeating", "D": "has_due"})
        self.assertEqual([r["task_id"] for r in self.ok("task", "close-ref", CASE, "--dry-run",
                                                         "--include-due")["would_close"]], ["A", "D"])

    def test_close_ref_follows_the_servers_pages_and_sums_them(self):
        self.srv.close_pages = [
            {"closed": ["A"], "skipped": [{"id": "D", "reason": "has_due"}], "more": True, "remaining": 1, "next_after": "A"},
            {"closed": ["B"], "skipped": [{"id": "R", "reason": "repeating"}]}]
        out = self.ok("task", "close-ref", CASE, "--json")
        self.assertEqual([p[2].get("after") for p in self.posts()], [None, "A"])
        self.assertEqual(out["closed"], ["A", "B"])
        self.assertEqual(sorted(s["id"] for s in out["skipped"]), ["D", "R"])
        self.assertNotIn("incomplete", out)

    def test_an_older_server_without_more_is_one_call_as_before(self):
        self.srv.close_pages = [{"closed": ["A"], "skipped": []}]
        self.ok("task", "close-ref", CASE)
        self.assertEqual(len(self.posts()), 1)

    def test_a_server_that_never_stops_paging_is_cut_off_and_exits_3(self):
        self.srv.close_pages = [{"closed": ["A"], "skipped": [], "more": True, "remaining": 9, "next_after": "A%d" % i}
                                for i in range(150)]
        rc, out = self.cli("task", "close-ref", CASE, "--json")
        self.assertEqual(rc, 3, out)
        self.assertEqual(len(self.posts()), 100)
        body, _ = json.JSONDecoder().raw_decode(out[out.index("{"):])
        self.assertIs(body["incomplete"], True)

    def test_a_cursor_that_does_not_advance_stops_the_loop(self):
        self.srv.close_pages = [{"closed": ["A"], "skipped": [], "more": True, "remaining": 9, "next_after": "A"}]
        rc, out = self.cli("task", "close-ref", CASE, "--json")
        self.assertEqual(rc, 3, out)
        self.assertEqual(len(self.posts()), 2)

    def test_an_admin_without_close_ref_exits_3_and_sends_nothing(self):
        self.srv.features = FEATURES + ",ref,refs"
        rc, out = self.cli("task", "close-ref", CASE)
        self.assertEqual(rc, 3, out)
        self.assertIn("older than 0.8.3: close_ref missing", out)
        self.assertEqual(self.posts(), [])


class TestRefWrites(Refs):
    def test_ref_add_and_remove_in_one_call_with_the_rev(self):
        self.ok("task", "ref", "X", "--add", "pr:https://example.org/p/1", "--remove", CASE, "--json")
        self.assertEqual(self.posts(), [("POST", "/tasks/X/refs", {
            "add": [{"kind": "pr", "value": "https://example.org/p/1"}],
            "remove": [{"kind": "case", "value": "alice/42"}], "expected_rev": 1})])

    def test_a_bad_ref_is_a_usage_error(self):
        for bad in ("nokind", "ticket:1", "case:has space", "case:"):
            self.assertEqual(self.cli("task", "ref", "X", "--add", bad)[0], 2, bad)
        self.assertEqual(self.cli("task", "ref", "X")[0], 2)
        self.assertEqual(self.posts(), [])

    def test_new_with_a_source_ref_sends_refs(self):
        out = self.ok("task", "new", "--title", "Import: x", "--ref", "source:linear:ABC-1")
        self.assertEqual(self.posts()[0][2]["refs"], [{"kind": "source", "value": "linear:ABC-1"}])
        self.assertTrue(out["deduplicated"])

    def test_assignee_handle_is_resolved_and_an_unknown_one_lists_close_matches(self):
        self.ok("task", "new", "--title", "x", "--assignee", "alice")
        self.assertEqual(self.posts()[0][2]["assignee_id"], "P-ALICE")
        rc, out = self.cli("task", "new", "--title", "y", "--assignee", "alcie")
        self.assertEqual((rc, "did you mean: alice" in out), (2, True), out)

    def test_refs_on_an_old_admin_exit_3(self):
        self.old_server()
        self.assertEqual(self.cli("task", "ref", "X", "--add", CASE)[0], 3)
        self.assertEqual(self.cli("task", "find-ref", CASE)[0], 3)
        self.assertEqual(self.cli("task", "new", "--title", "t", "--ref", CASE)[0], 3)
        self.assertEqual(self.posts(), [])


if __name__ == "__main__":
    unittest.main()
