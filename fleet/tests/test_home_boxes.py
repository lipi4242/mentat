import json
from pathlib import Path
import tempfile
import threading
import unittest

from fleet import home_boxes as hb, home_codex as hc, home_live

NOW = 1798020000.0  # 2026-12-23T09:20:00Z


class BoxesView(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "home.json"
        self.asked, self.answers, self.clock = [], {}, [NOW]

    def ask(self, target, command, probe):
        self.asked.append((target, command, probe.__name__.split(".")[-1]))
        got = self.answers.get(target)
        if isinstance(got, Exception):
            raise got
        return got

    def boxes(self, cfg):
        self.path.write_text(json.dumps(cfg))
        b = hb.Boxes(self.path, self.ask, lambda: self.clock[0])
        b.refresh()
        return b

    def test_silent_box_keeps_its_last_answer_but_says_so(self):
        self.answers = {"a@egy": {"n": 1}, "b@ketto": RuntimeError("x")}
        b = self.boxes({"boxes": ["a@egy", "b@ketto"]})
        self.assertEqual({"at": NOW, "data": {"n": 1}, "silent": False}, b.boxes["a@egy"])
        self.assertEqual({"at": None, "data": None, "silent": True}, b.boxes["b@ketto"])
        self.answers, self.clock[0] = {}, NOW + 300
        b.refresh()
        self.assertEqual({"at": NOW, "data": {"n": 1}, "silent": True}, b.boxes["a@egy"])
        self.path.write_text('{"boxes": ["b@ketto"]}')
        b.refresh()
        self.assertEqual(["b@ketto"], list(b.boxes))

    def test_commands(self):
        b = self.boxes({"boxes": ["a@egy", {"ssh": "gazda@gep", "as": "csalad"}], "tasks": {"box": "a@egy", "agent": "zeno"}})
        self.assertEqual({("a@egy", "python3 -I -", "home_box"), ("gazda@gep", "sudo -n -u csalad -H python3 -I -", "home_box"),
                          ("a@egy", "python3 -I - zeno", "home_items")}, set(self.asked))
        self.asked.clear()
        self.assertIsNone(b.item("01M6SRX7X0; rm"))
        self.assertEqual([], self.asked)
        self.answers = {"a@egy": {"item": {"checks": []}}}
        self.assertEqual({"checks": []}, b.item("01M6SRX7X0"))

    def test_folders_of_a_server_do_not_reach_the_page(self):
        home = "/" + "home"
        for text, want in ((home + "/bela/src/adat/terv.md)", "…/terv.md)"), ("lásd: /Users/" + "bela/a.md és /root/b/c.md", "lásd: …/a.md és …/c.md"),
                           ("https://pelda.hu" + home + "/x/y", "https://pelda.hu" + home + "/x/y"), ("/api/home/x", "/api/home/x")):
            self.assertEqual({"t": want}, json.loads(hb.plain(json.dumps({"t": text}, ensure_ascii=False).encode())))

    def test_only_plain_targets_are_ever_called(self):
        for bad in ("-oProxyCommand=x@y", "a@-oX", "a@b; rm", "gep", 5, None, {"ssh": "a@b", "as": "x; rm"}, {"ssh": "a@b", "as": "-s"},
                    {"ssh": "a@b"}, {"ssh": "-oX", "as": "x"}, {"ssh": "a@b", "as": 5}):
            self.boxes({"boxes": [bad], "tasks": {"box": bad, "agent": "zeno"}})
        self.boxes({"tasks": {"box": "a@egy", "agent": "x; rm"}})
        self.assertEqual([], self.asked)

    def test_a_mistyped_row_is_counted_not_dropped_silently(self):
        for text, bad in (('{"boxes": ["a@b", {"ssh": "c@d", "as": "x"}]}', 0), ('{"boxes": ["a@b", "gep", {"ssh": "c@d"}, 5]}', 3), ("{félbe", 1)):
            self.path.write_text(text)
            b = hb.Boxes(self.path, lambda *a: None, lambda: NOW)
            b.refresh()
            self.assertEqual(bad, b.ignored, text)

    def test_twice_listed_server_and_bad_task_source_are_told(self):
        b = self.boxes({"boxes": [{"ssh": "a@b", "as": "egy"}, {"ssh": "a@b", "as": "ketto"}], "tasks": {"box": "gep", "agent": "zeno"}})
        self.assertEqual((2, True, [("a@b", "sudo -n -u egy -H python3 -I -", "home_box")]), (b.ignored, b.lost, self.asked))

    def test_damaged_answer_counts_as_no_answer(self):
        self.answers = {"a@egy": {"schema": 1, "sessions": 5}}
        self.assertTrue(self.boxes({"boxes": ["a@egy"]}).boxes["a@egy"]["silent"])

    def test_missing_or_broken_config_is_off(self):
        for text in (None, "{", "[]", '{"boxes": 5, "people": 3, "tasks": 1}'):
            if text is not None:
                self.path.write_text(text)
            b = hb.Boxes(self.path, lambda *a: self.fail("nincs mit kérdezni"), lambda: NOW)
            b.refresh()
            self.assertEqual(({}, None), (b.boxes, b.items))

    def test_view_never_waits_and_asks_once_per_period(self):
        runs, b = [], hb.Boxes(self.path, now=lambda: self.clock[0])
        b.refresh = lambda: runs.append(1)
        b.view()
        b.view()
        self.clock[0] += hb.EVERY
        b.view()
        for t in threading.enumerate():
            if t is not threading.current_thread() and t.daemon:
                t.join(2)
        self.assertEqual(2, len(runs))


class CodexSessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.dir = self.home / ".codex/sessions/2026/12/22"
        self.dir.mkdir(parents=True)

    def log(self, name, *events, origin="codex-tui"):
        rows = [{"type": "session_meta", "payload": {"id": name, "cwd": "/x/bolt", "originator": origin, "timestamp": "2026-12-22T10:00:00Z"}}]
        rows += [{"type": "event_msg", "timestamp": "2026-12-22T11:00:00Z", "payload": e} for e in events]
        p = self.dir / (name + ".jsonl")
        p.write_text("\n".join(map(json.dumps, rows)) + "\n")
        return "p1\nn%s\n" % p

    def state(self, *events, **kw):
        return [r[3] for r in hc.codex(self.home, self.log("s", *events, **kw))]

    def test_states(self):
        start, end = {"type": "task_started"}, {"type": "task_complete"}
        self.assertEqual(["working"], self.state(start))
        self.assertEqual(["idle"], self.state(start, end))
        self.assertEqual(["working"], self.state(start, end, start, {"type": "agent_message", "message": "task_complete"}))
        self.assertEqual(["stopped"], self.state(start, {**end, "error": {"message": "titok"}}))
        self.assertEqual(["unknown"], self.state())
        self.assertEqual([], self.state(start, origin="codex_exec"))

    def test_in_the_common_view(self):
        (self.home / ".codex/session_index.jsonl").write_text('{\n{"id": "s", "thread_name": "régi"}\n{"id": "s", "thread_name": "Számlák"}\n')
        listing = self.log("s", {"type": "task_started"}) + "n/nincs/sessions/x.jsonl\n"
        s, = home_live.local(self.home, lambda: {1: "x"}, lambda: listing)
        self.assertEqual(("codex", "Számlák", "working", 1), (s.harness, s.title, s.state, s.pid))


if __name__ == "__main__":
    unittest.main()
