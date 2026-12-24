"""Prompt-drift zaj: a Claude Code szinkronizált skill-mappájának könyvelő-fájljai
(`skills/synced/<id>/.last-complete-round`, `manifest.json`) minden szinkronkörben
újraíródnak; 12-16 óta a mappa egésze kimarad (Anthropic-skillek). És ugyanarról a
csak-jelzés változásról — akárhány ágenst érint a közös fájl, akárhányszor
billeg — egy naplóbejegyzés lesz (Telegram nem), nem minden körben."""
from __future__ import annotations
import os
import sys
import unittest
from pathlib import Path

import pytest  # noqa: F401  (repo konvenció)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _drift_box import T0, Box  # noqa: E402

from unittest import mock  # noqa: E402

from fleet import prompt_files  # noqa: E402
from fleet.registry import normalize  # noqa: E402

SYNCED = "skills/synced/acct_org"


class TestSyncedBookkeeping(Box):
    def cfg(self) -> Path:
        return Path(os.environ["HOME"]) / ".claude"

    def put(self, rel: str, text: str, mtime: float | None = None) -> None:
        p = self.cfg() / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        if mtime is not None:
            os.utime(p, (mtime, mtime))

    def seed(self, mtime: float) -> None:
        self.put(f"{SYNCED}/pdf/SKILL.md", "# pdf skill\n", T0 - 1000)
        self.put(f"{SYNCED}/.last-complete-round", "round-1 cli.converted-skills\n", mtime)
        self.put(f"{SYNCED}/manifest.json", '{"lastUpdated": 1, "skills": []}', mtime)

    def test_bookkeeping_rewrite_is_not_drift(self):
        self.seed(T0 - 1000)
        self.round(T0)
        self.put(f"{SYNCED}/.last-complete-round", "round-2 cli.converted-skills\n")
        self.put(f"{SYNCED}/manifest.json", '{"lastUpdated": 2, "skills": []}')
        self.settle(T0 + 300)
        self.assertEqual(self.alerts, [])
        self.assertEqual(self.restarts(), [])
        self.assertIsNone(self.st().get("prompt_drift_since"))

    def test_plugin_update_trash_is_not_drift(self):
        """A plugin-frissítés a régi skill-példányt `skills/.trash/<id>/`-be teszi: nem prompt."""
        self.seed(T0 - 1000)
        self.round(T0)
        for i in range(3):
            self.put(f"skills/.trash/1797-x/{i}/SKILL.md", "# old copy\n")
        self.settle(T0 + 300)
        self.assertEqual(self.alerts, [])
        self.assertEqual(self.restarts(), [])
        self.assertIsNone(self.st().get("prompt_drift_since"))

    def test_a_visible_skill_change_still_drifts(self):
        self.assertFalse(prompt_files.ignored(Path("/h/.claude/skills/pdf/SKILL.md")))
        self.assertTrue(prompt_files.ignored(Path("/h/.claude/skills/.trash/1/pdf/SKILL.md")))
        self.assertFalse(prompt_files.ignored(Path("/h/.claude/rules/.x.md")))
        self.assertTrue(prompt_files.ignored(Path("/h/.claude/skills/synced/acct/pdf/SKILL.md")))

    def test_bookkeeping_newer_than_process_start_is_not_stale(self):
        self.seed(self.started + 100)          # a szinkron az indulás UTÁN írt
        self.settle(T0)
        self.assertEqual(self.alerts, [])
        self.assertIsNone(self.st().get("prompt_drift_since"))

    def test_baseline_from_older_version_with_bookkeeping_keys_is_not_drift(self):
        """A box frissítése után a futó ágensek alapvonala még tartalmazza a könyvelő-fájlokat
        (a régi kód vette fel); a hiányuk az új mérésben nem drift."""
        self.seed(T0 - 1000)
        with mock.patch.object(prompt_files, "ignored", lambda p: False):
            self.round(T0)
        self.assertTrue(any(k.endswith(".last-complete-round") for k in self.st()["prompt_baseline"]["hashes"]))
        self.put(f"{SYNCED}/.last-complete-round", "round-2 cli.converted-skills\n")
        self.settle(T0 + 300)
        self.assertEqual(self.alerts, [])
        self.assertIsNone(self.st().get("prompt_drift_since"))

    def test_synced_skill_content_change_is_not_watched(self):
        """12-16: a szinkronizált Anthropic-skill (új skill vagy új változat) nem a mi
        kiadásunk és nem teendő — a thufir boxon mind a 174 csak-jelzés ez volt."""
        self.seed(T0 - 1000)
        self.round(T0)
        self.put(f"{SYNCED}/pdf/SKILL.md", "# pdf skill, új változat\n")
        self.put(f"{SYNCED}/android-widget-builder/SKILL.md", "# új skill\n")
        self.settle(T0 + 300)
        self.assertEqual(self.restarts(), [])
        self.assertEqual(self.alerts, [])
        self.assertEqual(self.logged(), [])
        self.assertIsNone(self.st().get("prompt_drift_since"))

    def test_own_skill_change_still_drifts(self):
        self.seed(T0 - 1000)
        self.round(T0)
        self.put("skills/sajat/SKILL.md", "# saját skill\n")
        self.settle(T0 + 300)
        self.assert_logged_only("skills/sajat/SKILL.md")


class TestNoticeDedupe(Box):
    def test_shared_file_flapping_across_agents_alerts_once(self):
        """A box-eset: a közös fájl értéke billeg; az egyik ágens alapvonala épp
        egyezik vele (nála a drift eltűnik, majd új kezdettel visszajön). Régen ez
        minden billenésnél új kulcs és új Telegram-üzenet volt mind a négy ágensről."""
        cfg = Path(os.environ["HOME"]) / ".claude"
        cfg.mkdir()
        shared = cfg / "CLAUDE.md"
        shared.write_text("A\n"); os.utime(shared, (T0 - 1000, T0 - 1000))
        self.round(T0)                                   # probe-agent alapvonala: A
        shared.write_text("B\n"); os.utime(shared, (T0 - 1000, T0 - 1000))
        e2 = normalize({"agent": "probe-two", "workdir": str(self.wd), "host": "box"})
        self.agents.append(e2); self.gen["probe-two"] = 200
        t = T0 + 300
        for text in ["B\n", "C\n", "B\n", "C\n", "D\n", "B\n", "C\n"]:   # probe-two alapvonala: B
            shared.write_text(text); os.utime(shared, (T0 - 1000, T0 - 1000))
            self.round(t)
            t += 300
        self.assertEqual(self.restarts(), [])
        self.assertEqual(self.alerts, [])                 # 12-16: csak napló
        rows = self.logged()
        self.assertTrue(rows and all(r.split("\t")[0] == rows[0].split("\t")[0] for r in rows), rows)
        self.assertIn("probe-agent", rows[0])
        self.assertIn("csak-jelzes", rows[0])


if __name__ == "__main__":
    unittest.main()
