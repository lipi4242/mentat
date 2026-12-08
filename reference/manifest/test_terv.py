"""The plan (terv) schema: a valid plan passes, every broken rule is named, links are https only.

Class of error: a plan page that renders a javascript: link, a step pointing at a deleted AC,
or an AC tree with a cycle (the page's numbering would loop) must be caught before it is
written to the artifact's database or committed as plan.json.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import copy
import json
import pathlib
import re
import unittest

from mentat_terv_io import review
from mentat_terv_schema import AC_STATUS, LEGACY, STEP_STATUS, https_or_none, problems

HERE = pathlib.Path(__file__).resolve().parent


def plan():
    return {
        "format": "mentat-terv/1", "url": "https://claude.ai/artifact/abc",
        "meta": {"title": "Új számlázó", "kind": "focus", "started": "2026-12-05", "lang": "hu",
                 "summary": "rövid", "source": "kérés", "workplace": "repó",
                 "path": [{"title": "Gyökér", "url": None}, {"title": "Szülő", "url": "https://claude.ai/artifact/p"}]},
        "acs": {"a1": {"parent": None, "order": 1, "text": "Fő", "status": "defined"},
                "a1-1": {"parent": "a1", "order": 1, "text": "Al", "status": "none"},
                "a2": {"parent": None, "order": 2, "text": "Másik", "status": "done"}},
        "phases": {"p1": {"order": 1, "title": "Első"}},
        "steps": {"s1": {"phase": "p1", "order": 1, "text": "Lépés", "status": "todo", "acs": ["a1-1"], "child": None},
                  "s2": {"phase": "p1", "order": 2.5, "text": "Al-tervvel", "status": "done", "acs": [],
                         "child": {"title": "Al-terv", "url": "https://claude.ai/artifact/c"}}},
        "log": {"d1": {"at": "2026-12-05", "text": "Döntés"}},
    }


def broken(change):
    p = copy.deepcopy(plan())
    change(p)
    return problems(p)


class Schema(unittest.TestCase):
    def test_valid_plan_has_no_problem(self):
        self.assertEqual(problems(plan()), [])

    def test_minimal_plan_is_valid(self):
        p = {"format": "mentat-terv/1", "meta": {"title": "T", "kind": "delegate", "started": "2026-12-05"}}
        self.assertEqual(problems(p), [])

    def test_each_broken_rule_is_named(self):
        cases = [
            (lambda p: p.update(format="x"), "format"),
            (lambda p: p["meta"].update(title=" "), "meta.title"),
            (lambda p: p["meta"].update(kind="sprint"), "meta.kind"),
            (lambda p: p["meta"].update(started="tegnap"), "meta.started"),
            (lambda p: p["meta"].update(lang="de"), "meta.lang"),
            (lambda p: p["acs"]["a1-1"].update(parent="zz"), "parent 'zz' does not exist"),
            (lambda p: p["acs"]["a1"].update(status="kész"), "acs/a1: status"),
            (lambda p: p["acs"]["a1"].update(order="1"), "acs/a1: order"),
            (lambda p: p["steps"]["s1"].update(phase="p9"), "phase 'p9'"),
            (lambda p: p["steps"]["s1"].update(status="kesz"), "steps/s1: status"),
            (lambda p: p["acs"]["a2"].update(status="elkeszult"), "acs/a2: status"),  # only normalize() accepts the old values,
            (lambda p: p["steps"]["s1"].update(acs=["a9"]), "AC 'a9' does not exist"),
            (lambda p: p["steps"]["s1"].update(acs="a1"), "acs must be a list"),
            (lambda p: p["steps"]["s2"]["child"].update(title=""), "child[0]: title missing"),
            (lambda p: p["acs"].update({"a/b": {"parent": None, "order": 3, "text": "", "status": "none"}}), "not a valid document id"),
            (lambda p: p["log"]["d1"].pop("text"), "log/d1"),
            (lambda p: p.update(steps=[]), "steps: an object"),
        ]
        for change, needle in cases:
            with self.subTest(needle=needle):
                got = broken(change)
                self.assertTrue(any(needle in g for g in got), got)

    def test_cycle_in_the_ac_tree(self):
        def cyc(p):
            p["acs"]["a1"]["parent"] = "a1-1"
        self.assertTrue(any("cycle" in g for g in broken(cyc)))

    def test_self_parent_is_a_cycle(self):
        self.assertTrue(any("cycle" in g for g in broken(lambda p: p["acs"]["a2"].update(parent="a2"))))

    def test_links_are_https_only(self):
        for bad in ("http://x.hu", "javascript:alert(1)", "data:text/html,x", "https://", "https:// x.hu", "ftp://x", 7):
            with self.subTest(url=bad):
                self.assertFalse(https_or_none(bad))
                self.assertTrue(any("not https" in g for g in broken(lambda p: p["meta"]["path"][1].update(url=bad))))
                self.assertTrue(any("not https" in g for g in broken(lambda p: p["steps"]["s2"]["child"].update(url=bad))))
                self.assertTrue(any("url is not https" in g for g in broken(lambda p: p.update(url=bad))))
        self.assertTrue(https_or_none(None))
        self.assertTrue(https_or_none("https://claude.ai/artifact/x?y=1"))


class Review(unittest.TestCase):
    """The review may start only when every step is done; the plan closes only with every AC done."""

    def test_states(self):
        p = plan()
        self.assertEqual(review(p)["state"], "in-progress")
        self.assertEqual(review(p)["open_steps"], ["s1"])
        p["steps"]["s1"]["status"] = "done"
        self.assertEqual(review(p)["state"], "may-start")  # every step done, ACs still open
        self.assertEqual(review(p)["undefined_acs"], ["a1-1"])
        for a in p["acs"].values():
            a["status"] = "done"
        self.assertEqual(review(p)["state"], "may-close")
        p["steps"]["s2"]["status"] = "doing"  # a reopened step closes nothing
        self.assertEqual(review(p)["state"], "in-progress")
        p["steps"] = {}
        self.assertEqual(review(p)["state"], "no-steps")


class Template(unittest.TestCase):
    """The page and the schema must not drift: same statuses, same collections, no data inside."""

    page = (HERE / "terv.html").read_text(encoding="utf-8")

    def test_statuses_and_collections_match_the_schema(self):
        self.assertIn('const AC_ST=["%s"]' % '","'.join(AC_STATUS), self.page)
        self.assertIn('STEP_ST=["%s"]' % '","'.join(STEP_STATUS), self.page)
        self.assertIn('db.doc("meta/plan")', self.page)
        self.assertIn('["acs","phases","steps","log"]', self.page)

    def test_both_languages_have_every_key(self):
        langs = json.loads(self.page.split("const L=", 1)[1].split("};\n", 1)[0] + "}")
        self.assertEqual(sorted(langs), ["en", "hu"])
        self.assertEqual(set(langs["hu"]), set(langs["en"]))
        for lang in ("hu", "en"):
            self.assertEqual(sorted(langs[lang]["ac"]), sorted(AC_STATUS))
            self.assertEqual(sorted(langs[lang]["step"]), sorted(STEP_STATUS))
        used = set(re.findall(r"T\(\)\.(\w+)", self.page)) | set(re.findall(r'data-t="(\w+)"', self.page))
        self.assertLessEqual(used, set(langs["hu"]))  # no key the page asks for is missing
        self.assertGreater(len(used), 50)

    def test_page_reads_the_same_legacy_values_as_the_tools(self):
        got = re.search(r"const LEGACY=(\{.*?\}\});", self.page).group(1)
        self.assertEqual(json.loads(re.sub(r"(\w+):", r'"\1":', got)), LEGACY)
        self.assertIn("norm(c,{id:d.id,...d.data()})", self.page)  # applied to every snapshot

    def test_no_data_and_no_foreign_script(self):
        self.assertNotIn("<script src", self.page)
        links = set(re.findall(r'https://(?!fonts\.)[^\s"\'<)]+', self.page))
        self.assertLessEqual(links, {"https://claude.ai/…", "https://."})  # placeholders and a message only
        self.assertIn("<title>Terv</title>", self.page)


if __name__ == "__main__":
    unittest.main()
