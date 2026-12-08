"""The plan's file mirror and rules: sub-plan chaining, the review rule, database <-> plan.json.

Class of error: a sub-plan that does not lead back to its parent; a review started with a step
open; an edit lost between page and repo; an unpinned write over the USER's page edit.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import mentat_terv_io as tio
from mentat_terv_md import render
from test_terv import plan

HERE = pathlib.Path(__file__).resolve().parent
CLI = HERE / "mentat_terv.py"


def dump(p, root):
    """What ArtifactData list/get with out_dir writes: <root>/<collection>/<doc_id>.json."""
    (root / "meta").mkdir(parents=True)
    (root / "meta" / "plan.json").write_text(json.dumps(p["meta"], ensure_ascii=False, indent=2), encoding="utf-8")
    for c in ("acs", "phases", "steps", "log"):
        (root / c).mkdir()
        for i, d in p[c].items():
            (root / c / ("%s.json" % i)).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="terv-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp)  # by its own name, never a glob


class Chaining(Base):
    def test_child_path_is_parent_path_plus_parent(self):
        got = tio.child_path(plan(), "https://claude.ai/artifact/abc")
        self.assertEqual(got, plan()["meta"]["path"] + [{"title": "Új számlázó", "url": "https://claude.ai/artifact/abc"}])

    def test_grandchild_leads_back_to_the_root(self):
        child = tio.empty("Al", "focus", "2026-12-06", path=tio.child_path(plan(), "https://claude.ai/artifact/abc"))
        grand = tio.child_path(child, "https://claude.ai/artifact/kid")
        self.assertEqual([p["title"] for p in grand], ["Gyökér", "Szülő", "Új számlázó", "Al"])

    def test_parent_link_must_be_https(self):
        for bad in (None, "", "http://claude.ai/x", "javascript:x"):
            with self.subTest(url=bad), self.assertRaises(ValueError):
                tio.child_path(plan(), bad)

    def test_cli_new_child_plan(self):
        parent = self.tmp / "parent.json"
        tio.save(plan(), parent)
        out = self.tmp / "agy" / "plans" / "al" / "plan.json"  # the first plan makes the folder
        r = subprocess.run([sys.executable, "-I", str(CLI), "new", "--title", "Al", "--started", "2026-12-06",
                            "--parent", str(parent), "--parent-url", "https://claude.ai/artifact/abc", "--out", str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(tio.load(out)["meta"]["path"][-1], {"title": "Új számlázó", "url": "https://claude.ai/artifact/abc"})


class Mirror(Base):
    def test_round_trip_database_to_file_and_back(self):
        dump(plan(), self.tmp / "db")
        got = tio.from_dir(self.tmp / "db", url="https://claude.ai/artifact/abc")
        self.assertEqual(got, plan())
        tio.save(got, self.tmp / "plan.json")
        self.assertEqual(tio.load(self.tmp / "plan.json"), plan())
        writes = [w for b in tio.batch(got) for w in b]
        rebuilt = {"format": got["format"], "url": got["url"], "acs": {}, "phases": {}, "steps": {}, "log": {}}
        for w in writes:
            if w["collection"] == "meta":
                rebuilt["meta"] = w["data"]
            else:
                rebuilt[w["collection"]][w["doc_id"]] = w["data"]
        self.assertEqual(rebuilt, plan())

    def test_missing_meta_is_an_error_not_an_empty_plan(self):
        with self.assertRaises(ValueError):
            tio.from_dir(self.tmp)

    def test_batch_against_base_sends_only_changes_and_pins_them(self):
        base, new = plan(), plan()
        new["steps"]["s1"]["status"] = "done"
        new["acs"]["a3"] = {"parent": None, "order": 3, "text": "Új", "status": "none"}
        del new["log"]["d1"]
        got = [w for b in tio.batch(new, base, {"steps/s1": 4, "log/d1": 2}) for w in b]
        self.assertEqual([(w["op"], w["collection"], w["doc_id"], w.get("if_version")) for w in got],
                         [("set", "acs", "a3", None), ("delete", "log", "d1", 2), ("set", "steps", "s1", 4)])

    def test_changed_document_without_version_is_refused(self):
        new = plan()
        new["meta"]["title"] = "Más"
        with self.assertRaises(ValueError):
            tio.batch(new, plan(), {})

    def test_batches_hold_at_most_50_writes(self):
        p = plan()
        p["acs"].update({"x%d" % i: {"parent": None, "order": i, "text": "", "status": "none"} for i in range(120)})
        self.assertEqual([len(b) for b in tio.batch(p)], [50, 50, 28])  # 128 documents

    def test_markdown_view(self):
        md = render(plan())
        for needle in ("# Új számlázó", "Gyökér › [Szülő](https://claude.ai/artifact/p) › **Új számlázó**",
                       "- 1 Fő — *definíció kész*", "  - 1.1 Al — *definíció nincs kész*",
                       "- 1.1 Lépés — *teendő* — AC 1.1", "↳ al-terv: [Al-terv](https://claude.ai/artifact/c)",
                       "nyitott lépések: 1", "- 2026-12-05 — Döntés"):
            self.assertIn(needle, md)
        en = plan()
        en["meta"]["lang"] = "en"
        self.assertIn("## Acceptance criteria", render(en))

    def test_cli_import_check_md(self):
        dump(plan(), self.tmp / "db")
        out, md = self.tmp / "plan.json", self.tmp / "plan.md"
        run = lambda *a: subprocess.run([sys.executable, "-I", str(CLI), *a], capture_output=True, text=True)  # noqa: E731
        r = run("import", str(self.tmp / "db"), "--url", "https://claude.ai/artifact/abc", "--out", str(out), "--md", str(md))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(run("check", str(out)).returncode, 0)
        self.assertEqual(run("review", str(out)).stdout.split("\n")[0], "in-progress")
        bad = plan()
        bad["steps"]["s1"]["acs"] = ["nope"]
        tio.save(bad, self.tmp / "bad.json")
        r = run("check", str(self.tmp / "bad.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("AC 'nope' does not exist", r.stderr)
        self.assertIn("mentat_terv batch", run("batch", str(out), "--against", str(self.tmp / "bad.json")).stderr)
        odd = plan()
        odd["meta"]["title"] = "A <b> & B"
        tio.save(odd, self.tmp / "odd.json")
        self.assertEqual(run("page", str(self.tmp / "odd.json"), "--out", str(self.tmp / "page.html")).returncode, 0)
        page = (self.tmp / "page.html").read_text(encoding="utf-8")
        self.assertIn("<title>A &lt;b&gt; &amp; B</title>", page)
        self.assertNotIn("<title>Terv</title>", page)


if __name__ == "__main__":
    unittest.main()
