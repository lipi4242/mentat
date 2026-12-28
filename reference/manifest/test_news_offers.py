"""After an upgrade: what is new since the USER's version, and which optional parts to offer.

Compatible with pytest and direct execution (stdlib unittest).
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import pathlib
import re
import tempfile
import unittest
from unittest import mock

import mentat_caps_index as idx
import mentat_caps_probe as probe
import mentat_news as news
import mentat_offers as offers

HERE = pathlib.Path(__file__).resolve().parent
REL = HERE.parent.parent


class Case(unittest.TestCase):
    def setUp(self):
        self.root, self.home = (pathlib.Path(tempfile.mkdtemp()) for _ in range(2))
        patch = mock.patch.object(pathlib.Path, "home", lambda: self.home)
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, base, rel, text="x"):
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_text(text, encoding="utf-8")

    def offered(self, programs=(), **kw):
        out = offers.lines(self.root, "en", which=lambda n: n in programs or None, **{"windows": False, **kw})
        return [tuple(line.split()[:2]) for line in out]


class News(Case):
    def rows(self, since, to="0.9.0"):
        entries = idx.catalog()
        return news.news(news.log(), since, to, {e["id"]: e for e in entries}, probe.Prober(self.root, entries))

    def test_only_what_is_newer_than_the_old_version_and_the_newest_first(self):
        seen = [v for v, _, _ in self.rows("0.8.1")]
        self.assertEqual(list(dict.fromkeys(seen)), ["0.9.0", "0.8.3", "0.8.2"])
        self.assertEqual(self.rows("0.9.0"), [])

    def test_a_brain_without_a_version_gets_everything(self):
        whole = sum(len(r["changes"]) for r in news.log() if news.key(r["version"]) <= (0, 9, 0))
        for since in ("pre-0.5", "?"):
            self.assertEqual(len(self.rows(since)), whole)

    def test_a_part_that_is_not_on_is_not_told_as_if_it_were(self):
        where = lambda: {c["id"]: g for _, c, g in self.rows("0.8.3")}  # noqa: E731
        self.assertEqual(where()["home"], "off")
        self.put(self.home, ".config/systemd/user/mentat-home.service")
        self.assertEqual(where()["home"], "user")

    def test_the_list_fetched_after_the_upgrade_is_the_one_read(self):
        self.put(self.root, ".mentat/bin/capability-log.json", '{"releases": ["old"]}')
        self.put(self.root, ".mentat/state/capability-log.json", '{"releases": ["new"]}')
        with mock.patch.object(news, "HERE", self.root / ".mentat" / "bin"):
            self.assertEqual(news.log(), ["new"])

    def test_a_list_from_an_earlier_upgrade_is_refused(self):
        with mock.patch.object(news, "log", lambda: [{"version": "0.0.1", "changes": []}]):
            with self.assertRaisesRegex(SystemExit, "older than"):
                news.main(["--from", "0.0.1", "--repo", str(self.root)])

    def test_the_guard_helps_behind_the_scenes(self):
        self.put(self.root, ".mentat/bin/bekotes/szerep_guard.py")
        self.assertIn(("fewer-stalls", "agent"), [(c["id"], g) for _, c, g in self.rows("0.8.3")])

    def test_summaries_for_the_newest_release_only_unless_full(self):
        rows = self.rows("0.8.2")
        old = next(c for v, c, _ in rows if v == "0.8.3")["summary"]["hu"]
        self.assertNotIn(old, news.render(rows, "0.8.2", "0.9.0", "hu", False))
        self.assertIn(old, news.render(rows, "0.8.2", "0.9.0", "hu", True))


class Offers(Case):
    def test_home_is_offered_first_and_a_no_is_kept(self):
        self.assertEqual(self.offered()[0], ("OFFER", "home"))
        self.assertEqual(offers.main(["--no", "home,admin", "--repo", str(self.root)]), 0)
        self.assertFalse({("OFFER", "home"), ("OFFER", "admin")} & set(self.offered()))

    def test_only_what_has_something_to_do_here(self):
        self.assertNotIn(("OFFER", "guard.harness"), self.offered(["claude"]))
        self.assertNotIn(("OFFER", "board"), self.offered(["claude"]))
        got = self.offered(["claude", "pi"])
        self.assertIn(("OFFER", "guard.harness"), got)
        self.assertIn(("OFFER", "board"), got)

    def test_the_gates_are_not_offered_on_windows(self):  # they start with /bin/sh: every call would be blocked
        got = self.offered(["claude", "pi", "opencode"], windows=True)
        self.assertNotIn(("OFFER", "guard.harness"), got)
        self.assertIn(("OFFER", "board"), got)

    def test_what_is_on_is_refreshed_not_offered(self):
        self.put(self.home, "Library/LaunchAgents/mentat.mentat-home.plist")
        self.put(self.root, "AGENTS.md", "<!-- mentat:managed:start shared-board -->\n")
        got = self.offered(["claude", "codex"])
        self.assertIn(("ON", "home"), got)
        self.assertIn(("ON", "board"), got)
        self.assertNotIn(("OFFER", "home"), got)

    def test_the_schedule_needs_an_engine_and_not_windows(self):
        self.assertNotIn(("OFFER", "engine.schedule"), self.offered())
        self.put(self.root, "mentat.json", json.dumps({"components": {"engine": {"path": "anytime_engine"}}}))
        self.put(self.root, "anytime_engine/tick.py")
        self.assertIn(("OFFER", "engine.schedule"), self.offered())
        self.assertNotIn(("OFFER", "engine.schedule"), self.offered(windows=True))

    def test_day_one_and_a_server(self):
        self.assertEqual(self.offered(["claude", "pi"], first=True), [("OFFER", "home"), ("OFFER", "guard.harness")])
        self.put(self.root, ".mentat/local.json", json.dumps({"fleet": {"agent_id": "a"}}))
        self.assertEqual(self.offered(["claude", "pi"])[0][0], "NONE")


class Guide(unittest.TestCase):
    def test_the_guide_covers_every_part_and_the_pages_lead_to_it(self):
        for sfx in ("", ".hu"):
            text = (REL / "reference" / ("optional-parts%s.md" % sfx)).read_text(encoding="utf-8")
            for part in offers.PARTS:
                self.assertIn("`%s`" % part, text, sfx)
            for page in ("UPGRADE", "UPGRADE-ALL", "reference/initialization"):
                self.assertRegex((REL / (page + sfx + ".md")).read_text(encoding="utf-8"),
                                 r"/v\d+\.\d+\.\d+/reference/optional-parts%s\.md" % re.escape(sfx), page)


if __name__ == "__main__":
    unittest.main()
