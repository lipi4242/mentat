"""A közös adatmodell: mi fut, hol, min; és hogy a hiányzó adat nem látszik ismertnek."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest import mock

import fleet
from fleet import home_model as hm, home_packages, home_work
from fleet.home_store import Store

NOW, START = 1798020000.0, "Wed Dec 23 08:00:00 2026"
ITEM = "01M6SRX7X0WNZ62FDDRFZPYAS0"


def item(key="BOLT-1", stage="taken", **more):
    return {"id": more.pop("id", ITEM), "key": key, "title": "Honlap", "stage": stage, "priority": 2, "position": "m", "due_date": None, "project_id": "p",
            "owner_id": "p_anna", "dev_id": None, "updated_at": "2026-12-23T09:00:00.000Z", "description": "", "more": {"checks": [], "links": []}, **more}


class Common(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.alive = Path(tmp.name).resolve(), {}
        self.boxes = types.SimpleNamespace(cfg={"tasks": {"box": "a@egy", "agent": "anna"}}, boxes={}, items=None)
        self.boxes.view = lambda: self.boxes
        self.where = lambda cwd: {"root": cwd, "name": Path(cwd).name, "slug": "ceg/" + Path(cwd).name, "brain": False, "git": True}
        self.model = self.make()

    def make(self, now=NOW):
        box = types.SimpleNamespace(repo=lambda cwd: self.where(cwd), machine=lambda: {"host": "gep"})
        return hm.Model(self.home, lambda: self.alive, lambda: now, lambda: "", self.boxes, box=box)

    def session(self, pid, cwd="bolt", status="busy", at=NOW - 60, **more):
        d = self.home / ".claude/sessions"
        d.mkdir(parents=True, exist_ok=True)
        (d / ("%d.json" % pid)).write_text(json.dumps({"pid": pid, "sessionId": "s%d" % pid, "cwd": str(self.home / cwd), "procStart": START, "status": status,
                                                       "statusUpdatedAt": at * 1000, "name": "Munka", "nameSource": "user", **more}))
        self.alive[pid] = START

    def server(self, silent=False, sessions=(), **roster):
        rows = [{"agent": n, "status": "active", "rc_name": n, "model": "opus", "here": True, "process": "up", "telegram_bot": "@anna_bot", **r} for n, r in roster.items()]
        self.boxes.boxes["a@egy"] = {"at": NOW, "silent": silent, "data": {"machine": {"host": "egy"}, "roster": rows, "people": {"anna": {"id": "p_anna", "avatar": None}},
                                     "sessions": [{"called": c, "status": "idle", "since": (NOW - 600) * 1000, "title": "Napi kör", "model": "claude-opus-5-6",
                                                   "repo": {"name": c, "slug": "ceg/" + c, "brain": True, "git": True}} for c in sessions]}}

    def items(self, *rows):
        self.boxes.items = {"at": NOW, "silent": False, "data": {"projects": {"p": "Bolt"}, "times": [], "done": [item("BOLT-0", "done", done_at="2026-12-22T09:00:00Z")], "items": list(rows)}}

    def agents(self, v=None):
        return {a["id"]: a for a in (v or self.model.view())["agents"]}


class Agents(Common):
    def test_always_on(self):
        self.server(sessions=["anna"], anna={}, bela={"process": "down"}, cili={"here": False, "process": None}, dani={"status": "dormant", "process": "down"}, emil={})
        self.boxes.cfg |= {"manager": "anna", "people": {"anna": {"name": "Anna", "role": "vezető"}}}
        v = self.model.view()
        a = self.agents(v)
        self.assertEqual({"anna": "idle", "bela": "down", "cili": "unknown", "dani": "off", "emil": "unknown"}, {k: x["state"] for k, x in a.items()})
        self.assertEqual(("Anna", "vezető", True, "a@egy", "ceg/anna", "anthropic", NOW - 600), tuple(a["anna"][k] for k in ("name", "role", "manager", "machine", "repo", "provider", "seen")))
        self.assertEqual("agent", v["repos"][0]["kind"])
        self.assertEqual("anna_bot", a["anna"]["telegram"])
        self.assertIsNone(hm.bot("x/../y"))
        self.assertEqual((True, False), (a["dani"]["old"], a["bela"]["old"]))

    def test_silent_server_is_not_shown_as_running(self):
        self.server(silent=True, sessions=["anna"], anna={})
        v = self.model.view()
        self.assertEqual("unknown", self.agents(v)["anna"]["state"])
        self.assertEqual("silent", v["machines"][1]["state"])

    def test_closed_session_stays_a_day_then_goes(self):
        self.session(1)
        self.model.view()
        self.alive.clear()
        self.alive[99] = START
        later = self.make(NOW + 3600)
        self.assertEqual(("off", False), tuple(self.agents(later.view())["s1"][k] for k in ("state", "old")))
        self.assertEqual({}, self.agents(self.make(NOW + 25 * 3600).view()))

    def test_finished_one_off_call_leaves_no_ghost(self):
        self.session(1, name=None)
        self.assertEqual({"s1"}, set(self.agents()))
        self.alive.clear()
        self.alive[99] = START
        self.assertEqual({}, self.agents(self.make(NOW + 60).view()))

    def test_one_bad_record_does_not_hide_the_rest(self):
        self.session(1)
        self.session(2, status=["x"], at=float("inf"), name="Kiadás \ud83d")
        self.server(sessions=["anna"], anna={}, bela={"rc_name": 5})
        self.boxes.boxes["a@egy"]["data"]["sessions"][0].update(since="tegnap", title=7)
        self.boxes.boxes["a@egy"]["data"]["roster"] += [5, {"agent": "x'; touch /tmp/x; '"}]
        v = self.model.view()
        a = self.agents(v)
        self.assertEqual({"s1", "s2", "anna", "bela"}, set(a))
        self.assertEqual(("unknown", None, None, None), (a["s2"]["state"], a["s2"]["since"], a["anna"]["since"], a["anna"]["doing"]))
        self.assertEqual([], [p.name for p in (self.home / ".local/state/mentat").glob(".home-*")])
        json.dumps(v, ensure_ascii=False, allow_nan=False).encode(errors="replace")

    def test_unknown_is_not_zero(self):
        self.server()
        self.boxes.boxes["a@egy"]["data"]["roster"] = None
        self.assertEqual([True, False], [m["listed"] for m in self.model.view()["machines"]])
        self.items()
        self.assertEqual(0, self.model.view()["tasks"]["started"])
        self.boxes.items["at"] = NOW - 7200
        self.assertIsNone(self.model.view()["tasks"])

    def test_a_program_we_cannot_see_is_unknown_not_off(self):
        self.model.store.data["seen"] = {"c1": {"at": NOW - 60, "agent": hm.agent("c1", "local", None, hm.LOCAL, "codex", "ceg/bolt", doing="Terv")}}
        self.session(1)
        self.assertEqual("off", self.agents()["c1"]["state"])
        self.model.opened = lambda: None
        v = self.model.view()
        self.assertEqual("unknown", self.agents(v)["c1"]["state"])
        self.assertIn("ceg/bolt", [r["id"] for r in v["repos"]])

    def test_a_failed_repo_answer_is_asked_again(self):
        good, now = self.where, [NOW]
        self.model.now = lambda: now[0]
        self.where = lambda cwd: {**good(cwd), "slug": None, "git": False}
        self.session(1)
        self.assertEqual("helyi:bolt", self.agents()["s1"]["repo"])
        self.where = good
        now[0] += 61
        self.assertEqual("ceg/bolt", self.agents()["s1"]["repo"])

    def test_long_idle_is_old_but_waiting_for_you_is_not(self):
        self.session(1, status="idle", at=NOW - 90000)
        self.session(2, status="waiting", at=NOW - 90000)
        self.assertEqual({"s1": True, "s2": False}, {k: a["old"] for k, a in self.agents().items()})

    def test_nothing_private_leaves(self):
        self.session(1, waitingFor="titok", messagingSocketPath="/tmp/titok.sock")
        (self.home / ".claude/sessions/1-key.json").write_text('{"peerToken": "titok"}')
        out = json.dumps(self.model.view())
        self.assertNotIn("titok", out)
        self.assertNotIn(str(self.home), out)

    def test_unreadable_process_list_is_said(self):
        self.assertFalse(self.model.view()["readable"])


class Work(Common):
    def test_declared_item_ties_the_session_and_the_lead(self):
        self.session(7)
        with mock.patch.object(home_work, "processes", lambda: self.alive), mock.patch.object(home_work, "repo", lambda cwd: {"slug": "ceg/masik"}):
            self.assertEqual(0, home_work.main(["on", "BOLT-1", "--lead"], self.home, 7))
        self.items(item(stage="draft"), item("BOLT-2", "draft", id="x"))
        v = self.model.view()
        self.assertEqual([("BOLT-1", "s7", ["s7"], "ceg/masik")], [(p["key"], p["lead"], p["agents"], p["repo"]) for p in v["packages"]])
        self.assertEqual(ITEM, self.agents(v)["s7"]["package"])
        self.alive[7] = "Wed Dec 23 09:00:00 2026"  # új folyamat a régi számon: a jelzés nem az övé
        self.assertEqual({}, home_work.declared(self.home, self.alive))

    def test_finished_work_has_its_agents(self):
        self.server(sessions=["anna"], anna={})
        self.items()
        self.assertEqual([("BOLT-0", ["anna"])], [(d["key"], d["agents"]) for d in self.model.view()["done"]])

    def test_owner_process(self):
        table = "1 0 /sbin/launchd\n50 1 /opt/bin/claude\n60 50 /bin/zsh\n70 60 python3\n"
        self.assertEqual((50, None), (home_work.owner(70, table), home_work.owner(1, table)))

    def test_acceptance_is_the_leads_word(self):
        checks = [{"id": str(n), "text": "x", "ok": ok, "verdict": v, "note": None} for n, (ok, v) in enumerate([(1, "met"), (None, "met"), (0, "met"), (None, None)])]
        self.items(item(more={"checks": checks, "links": ["https://github.com/ceg/bolt/pull/3", "javascript:alert(1)"]}), item("BOLT-2", id="b", more=None))
        one, two = self.model.view()["packages"]
        self.assertEqual(["accepted", "review", "rejected", "open"], [c["state"] for c in one["checks"]])
        self.assertEqual(("ceg/bolt", ["https://github.com/ceg/bolt/pull/3"]), (one["repo"], one["links"]))
        self.assertIsNone(two["checks"])  # nem ismert, nem nulla

    def board(self, status):
        root = self.home / "bolt/.git/mentat-pair-v1"
        root.mkdir(parents=True)
        db = sqlite3.connect(root / "local.sqlite3")
        db.execute("CREATE TABLE peer(grp TEXT)")
        db.execute("INSERT INTO peer VALUES('uj-honlap')")
        db.commit()
        db.close()
        pair = types.SimpleNamespace(status=status)
        proc = types.SimpleNamespace(table=lambda: 1, recorded=lambda db, sid: {"pid": 1} if sid == "x" else None, alive=lambda rows, p: True)
        for name, fake in (("pair", pair), ("pair_process", proc)):
            for patch in (mock.patch.dict(sys.modules, {"fleet." + name: fake}), mock.patch.object(fleet, name, fake, create=True)):
                patch.start()
                self.addCleanup(patch.stop)

    def test_shared_board_joins_the_sessions(self):
        at = "2026-12-23T09:19:00Z"
        self.session(1)
        self.board(lambda db, group, now: {"collaboration_id": group, "work": [
            {"id": "w1", "title": "Fejléc", "status": "accepted", "owner": "x"}, {"id": "w2", "title": "Lábléc", "status": "review", "owner": "y"}], "sessions": [
            {"id": "x", "harness": "claude-code", "state": "working", "seen_at": at}, {"id": "y", "harness": "codex", "state": "stale", "seen_at": at}]})
        v = self.model.view()
        p, = v["packages"]
        self.assertEqual(("uj-honlap", "ceg/bolt", ["s1", "tabla:y"]), (p["title"], p["repo"], p["agents"]))
        self.assertEqual([("accepted", "s1"), ("review", "tabla:y")], [(c["state"], c["agent"]) for c in p["checks"]])
        self.assertEqual(("codex", "unknown"), tuple(self.agents(v)["tabla:y"][k] for k in ("harness", "state")))

    def test_unreadable_board_is_counted(self):
        self.session(1)
        self.board(lambda *a: 1 / 0)
        self.assertEqual(1, self.model.view()["unreadable_boards"])


class Ranking(Common):
    def test_one_order_for_every_filter(self):
        rows = [item("BOLT-%d" % n, "draft", id=i, position=i) for n, i in enumerate("abcd")]
        self.items(*rows)
        s = Store(self.home / "h.json")
        s.move("d", "b", None, rows)
        s.move("a", None, "c", rows)
        self.assertEqual("dbca", "".join(i["id"] for i in Store(self.home / "h.json").rank(rows)))
        self.assertEqual(["d", "b", "c", "a"], [i["id"] for i in home_packages.backlog(self.boxes, s)["items"]])
        for bad in (("x", "a"), ("a", "x"), ("a", "a")):
            self.assertRaises(KeyError, s.move, bad[0], bad[1], None, rows)
        # új tétel a sor végére kerül, a lezárt nem hagy lyukat
        self.assertEqual("dcae", "".join(i["id"] for i in s.rank([r for r in rows if r["id"] != "b"] + [item("BOLT-9", "draft", id="e", position="a")])))

    def test_broken_file_is_never_overwritten(self):
        p = self.home / "h.json"
        p.write_text("{félbe")
        rows = [item(id="a"), item(id="b")]
        self.assertRaises(OSError, Store(p).move, "a", None, "b", rows)
        self.assertEqual("{félbe", p.read_text())

    def test_state_of_the_list(self):
        s = Store(self.home / "h.json")
        self.assertEqual("loading", home_packages.backlog(self.boxes, s)["state"])
        self.boxes.cfg = {}
        self.assertEqual("off", home_packages.backlog(self.boxes, s)["state"])
        self.boxes.cfg, self.boxes.items = {"tasks": 1}, {"at": None, "data": None, "silent": True}
        self.assertEqual("silent", home_packages.backlog(self.boxes, s)["state"])


if __name__ == "__main__":
    unittest.main()
