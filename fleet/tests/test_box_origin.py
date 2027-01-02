"""`fleet box-upgrade`: a kiadás aláírt eredetét a váltás előtt nézi meg, és idegen commitra nem vált."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fleet import box_origin  # noqa: E402
from fleet.box_ctx import Ctx, StepFailed  # noqa: E402
from fleet.box_upgrade import run  # noqa: E402
from box_fixture import Box  # noqa: E402

SHA = "3d13585d69aca21734dd016e53973ffa5a1bc025"


def gh(calls, bad=()):
    """Hamis futtató: a `bad`-ben álló rész-parancsra (pl. "auth status") hibát ad."""
    def go(cmd, _timeout=0):
        line = " ".join(cmd)
        calls.append(line)
        return subprocess.CompletedProcess(cmd, int(any(b in line for b in bad)), "", "expected SourceRepositoryDigest")
    return go


class Check(unittest.TestCase):
    def check(self, bad=(), **kw):
        self.calls, self.out = [], []
        go = gh(self.calls, bad)
        ctx = Ctx(home=Path("/nincs"), tag="v1.2.3", run=go, run_t=go, say=self.out.append, **kw)
        return box_origin.check(ctx, SHA)

    def test_the_signature_is_asked_for_this_very_commit_tag_and_workflow(self):
        self.assertIn("eredete igazolt", self.check())
        asked = next(c for c in self.calls if "attestation verify" in c)
        for part in (f"--source-digest {SHA}", "--source-ref refs/tags/v1.2.3", "-R lipi4242/mentat",  # bump:keep
                     "--signer-workflow lipi4242/mentat/.github/workflows/release.yml"):
            self.assertIn(part, asked)
        tmp = asked.split("attestation verify ")[1].split("/mentat-v1.2.3.tar.gz")[0]
        self.assertFalse(Path(tmp).exists(), "nem marad utána mappa")

    def test_a_wrong_or_missing_signature_stops(self):
        for bad in ("attestation verify", "release download"):
            with self.assertRaises(StepFailed) as e:
                self.check(bad=(bad,))
            self.assertIn("nem váltok rá", str(e.exception))

    def test_what_cannot_be_checked_is_said_and_goes_on(self):
        for bad, why in (("gh --version", "nincs telepítve"), ("auth status", "nincs belépve")):
            self.assertIn(why, self.check(bad=(bad,)))
            self.assertIn("nem ellenőriztem", self.out[0])
        self.assertIn("--repo-url", self.check(url="https://github.com/masik/mentat"))
        self.assertIn("--repo-url", self.check(url="https://github.com/masik/lipi4242-mentat"))
        self.assertFalse([c for c in self.calls if "attestation" in c])


class InTheUpgrade(unittest.TestCase):
    def test_a_foreign_commit_changes_nothing_on_the_box(self):
        for layout in ("symlink", "legacy"):
            b = Box()
            self.addCleanup(b.cleanup)
            b.symlink_at("v1") if layout == "symlink" else b.legacy()
            b.unit_as("a", "v1"); b.unit_as("b", "v1")
            ctx = b.ctx()
            ctx.run_t = gh([], bad=("attestation verify",))
            with mock.patch.object(box_origin, "why_not", return_value=None):
                r = run(ctx)
            self.assertNotEqual(r["result"], "ok", layout)
            self.assertFalse([c for c in b.calls() if "stop fleet-reconcile" in c or " install " in c], layout)
            if layout == "symlink":
                self.assertEqual(b.head(), b.sha["v1"])
            else:
                self.assertTrue((b.home / "fleet-leader/.git").is_dir())
                self.assertFalse((b.home / "src/mentat").exists())

    def upgraded(self, why):
        b = Box()
        self.addCleanup(b.cleanup)
        b.symlink_at("v1"); b.unit_as("a", "v1"); b.unit_as("b", "v1")
        ctx = b.ctx()
        said, ctx.say = [], lambda s: said.append(s)
        with mock.patch.object(box_origin, "why_not", return_value=why), \
                mock.patch.object(box_origin, "_verify"):
            self.assertEqual(run(ctx)["result"], "ok")
        log = (b.home / ".config/fleet/upgrades.log").read_text().splitlines()[-1]
        return said[-1], json.loads(log), (ctx.receipt_dir / "plan.txt").read_text()

    def test_a_skipped_check_is_in_the_plan_the_summary_and_the_receipt(self):
        summary, rec, plan = self.upgraded("a `gh` nincs belépve")
        self.assertIn("ELLENŐRIZETLEN", summary.splitlines()[0])
        self.assertIn("nincs belépve", summary)
        self.assertEqual(rec["origin"], "skipped: a `gh` nincs belépve")
        self.assertIn("nem tudom majd ellenőrizni", plan)
        summary, rec, plan = self.upgraded(None)
        self.assertNotIn("ELLENŐRIZETLEN", summary)
        self.assertEqual(rec["origin"], "verified")
        self.assertIn("aláírt eredetének", plan)


if __name__ == "__main__":
    unittest.main()
