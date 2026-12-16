#!/usr/bin/env python3
"""0.8.3 `item list` (done/dropped hidden by default, `--brief`, `--pr`, `--older-than 30d`,
handles for --pm/--dev) and `item receipt` (idempotent per item and PR URL). Design §2.4, §2.8.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import Case083, Fake083  # noqa: E402
from _todo_fixture import BASE  # noqa: E402
from _work_fixture import item  # noqa: E402

NOW = datetime(2026, 11, 9, 9, 0, tzinfo=timezone.utc)
PR = "https://github.com/acme/web/pull/5"


class FakeItems(Fake083):
    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path != BASE + "/items" or "pr" not in q:
            return super().do_GET()
        if self._auth():
            self._send(200, [i for i in self.server.items.values()
                             if any(lk.get("url") == q["pr"] for lk in i["links"])])

    def do_POST(self):  # noqa: N802
        if not self._auth():
            return
        srv, body = self.server, self.body or {}
        parts = urlparse(self.path).path[len(BASE):].strip("/").split("/")
        srv.sent.append((self.command, "/" + "/".join(parts), copy.deepcopy(body)))
        it = next(i for i in srv.items.values() if i["id"] == parts[1])
        if body.get("expected_rev") != it["rev"]:
            return self._send(409, {"error": "stale rev", "current": copy.deepcopy(it)})
        it["rev"] += 1
        if parts[2] == "links":
            it["links"].append({"kind": body["kind"], "url": body["url"]})
        else:
            it["events"].append({"kind": "commented", "actor_id": "P-ROCKY", "diff_json": json.dumps(body)})
        return self._send(200, it)


def it(iid, key, stage, **kw):
    return {**item(iid, key, stage=stage), "owner_id": "P-ROCKY", "dev_id": "P-BOB", "events": [],
            "updated_at": "2026-10-01T09:00:00.000Z", **kw}


class Items(Case083):
    handler = FakeItems

    def setUp(self):
        super().setUp()
        self.srv.items.update(I1=it("I1", "WEB-1", "taken"), I2=it("I2", "WEB-2", "done"),
                              I3=it("I3", "WEB-3", "issued", issued_at="2026-11-01T09:00:00.000Z"))

    def ok(self, *argv):
        with mock.patch("anytime_engine.clock._utcnow", return_value=NOW):
            rc, out = self.cli(*argv)
        self.assertEqual(rc, 0, out)
        return json.loads(out)

    def items_q(self) -> dict:
        last = [p for p in self.gets("/items") if urlparse(p).path.endswith("/items")][-1]
        return {k: v[0] for k, v in parse_qs(urlparse(last).query).items()}


class TestList(Items):
    def test_default_hides_done_and_dropped_all_or_stage_restores(self):
        self.assertEqual([r["key"] for r in self.ok("item", "list")], ["WEB-1", "WEB-3"])
        self.assertEqual(self.items_q()["stage"], "draft,issued,taken,review,hold")
        self.assertEqual(len(self.ok("item", "list", "--all")), 3)
        self.assertNotIn("stage", self.items_q())
        self.assertEqual([r["key"] for r in self.ok("item", "list", "--stage", "done")], ["WEB-2"])

    def test_brief_rows_have_exactly_the_six_keys_with_handles_and_age(self):
        rows = self.ok("item", "list", "--brief", "--json")
        self.assertEqual(list(rows[0]), ["key", "stage", "age_days", "pm", "dev", "title"])
        got = {r["key"]: (r["age_days"], r["pm"], r["dev"]) for r in rows}
        self.assertEqual(got, {"WEB-1": (39, "rocky", "bob"), "WEB-3": (8, "rocky", "bob")})

    def test_older_than_accepts_30d_and_handles_are_resolved(self):
        self.ok("item", "list", "--older-than", "30d", "--pm", "P-ALICE", "--dev", "bob")
        q = self.items_q()
        self.assertEqual((q["older_than"], q["pm"], q["dev"]), ("30", "alice", "bob"))
        rc, out = self.cli("item", "list", "--dev", "bbo")
        self.assertEqual(rc, 2, out)
        self.assertIn("bob", out)

    def test_pr_filter_needs_a_083_admin(self):
        self.srv.items["I1"]["links"].append({"kind": "pr", "url": PR})
        self.assertEqual([r["key"] for r in self.ok("item", "list", "--pr", PR)], ["WEB-1"])
        self.old_server()
        self.mod("caps").forget()          # a new CLI process
        rc, out = self.cli("item", "list", "--pr", PR)
        self.assertEqual(rc, 3, out)
        self.assertIn("older than 0.8.3", out)


class TestReceipt(Items):
    def receipt(self):
        return self.ok("item", "receipt", "WEB-1", "--pr", PR, "--merged", "acme/web#5",
                       "--deployed", "ok", "--sha", "abc1234", "--json")

    def comments(self):
        return [e for e in self.srv.items["I1"]["events"] if e["kind"] == "commented"]

    def test_links_the_pr_once_and_writes_one_receipt_twice_run_is_a_noop(self):
        first = self.receipt()
        self.assertEqual((first["already"], first["linked"]), (False, True))
        body = json.loads(self.comments()[0]["diff_json"])["body"]
        self.assertTrue(body.startswith("[receipt] pr " + PR))
        for part in ("merged acme/web#5", "deployed ok", "sha=abc1234"):
            self.assertIn(part, body)
        second = self.receipt()
        self.assertIs(second["already"], True)
        self.assertEqual((len(self.comments()), len(self.srv.items["I1"]["links"])), (1, 1))
        self.assertEqual(self.srv.items["I1"]["stage"], "taken")

    def test_an_existing_link_is_not_added_again(self):
        self.srv.items["I1"]["links"].append({"kind": "pr", "url": PR, "removed_at": None})
        self.assertIs(self.receipt()["linked"], False)
        self.assertEqual([p for _, p, _ in self.srv.sent], ["/tasks/I1/comments"])

    def test_bad_sha_is_a_usage_error(self):
        rc, _ = self.cli("item", "receipt", "WEB-1", "--pr", PR, "--sha", "not-a-sha")
        self.assertEqual(rc, 2)
        self.assertEqual(self.srv.sent, [])


if __name__ == "__main__":
    unittest.main()
