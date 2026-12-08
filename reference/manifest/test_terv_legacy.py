"""Plans from before 0.8 (Hungarian status values) keep working, and nothing writes the old values again.

Class of error: renaming an enum strands every plan already in a database or a repo — the page
shows an unknown status, the review never reaches may-close, and a sync writes the stale value
back. The tools read nincs/kesz/elkeszult/folyamatban as none/defined/done/doing (the page does
the same: test_terv.Template), and every write after a read is English.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import unittest

import mentat_terv_io as tio
from mentat_terv_schema import problems
from test_terv import plan
from test_terv_io import Base, dump


class Legacy(Base):
    def test_pre_08_hungarian_statuses_are_read_as_english_and_written_as_english(self):
        old = plan()
        old["acs"]["a1"]["status"], old["acs"]["a1-1"]["status"], old["acs"]["a2"]["status"] = "kesz", "nincs", "elkeszult"
        old["steps"]["s1"]["status"] = "folyamatban"
        dump(old, self.tmp / "db")
        got = tio.from_dir(self.tmp / "db", url="https://claude.ai/artifact/abc")
        want = plan()
        want["steps"]["s1"]["status"] = "doing"
        self.assertEqual(got, want)  # the database read
        self.assertEqual(problems(got), [])
        self.tmp.joinpath("old.json").write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(tio.load(self.tmp / "old.json"), want)  # a plan.json from before 0.8
        sent = {w["data"].get("status") for b in tio.batch(got) for w in b if w["op"] == "set"}
        self.assertFalse(sent & {"nincs", "kesz", "elkeszult", "folyamatban"})
        self.assertEqual(tio.review(got)["undefined_acs"], ["a1-1"])


if __name__ == "__main__":
    unittest.main()
