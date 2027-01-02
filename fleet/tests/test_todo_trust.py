"""A todo bizalmi lista a boxon: `~/.config/todo/trusted` (handle=p_a,p_b soronként), amit a
`mentat-todo` ANYTIME_TODO_TRUSTED-ként ad át a CLI-nek, és a `fleet todo-trust` állít be (dry-run,
nyugta, visszaállítás) és ellenőriz (egy idegen létrehozó próba-tétele az untrusted vödörbe kerül).

Előtte: a box-ágenseknek nincs mentat.json-juk (vagy nincs benne todo_trusted), így a lista sehol
nem élt, és bárki tétele elvégzendőként jutott el az ágenshez."""
from __future__ import annotations
import _hermetic  # noqa: F401
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import pytest  # noqa: F401

BIN = Path(__file__).resolve().parents[1] / "bin" / "mentat-todo"


def _entry(name, status="active", workdir="/nonexistent"):
    return {"agent": name, "status": status, "workdir": workdir, "host": "box1"}


class Wrapper(unittest.TestCase):
    """A valódi wrapper; a python3 helyén egy csonk, ami kiírja, milyen listát kapott a CLI."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="fleet-trust-"))
        self.cfg = self.t / "todo"
        self.cfg.mkdir()
        (self.cfg / "env").write_text("TODO_API=http://127.0.0.1:9/api/todo/v1\n")
        (self.cfg / "handles").write_text("minta-agent=minta\n")
        (self.cfg / "minta.token").write_text("x\n")
        fake = self.t / "bin"
        fake.mkdir()
        (fake / "python3").write_text('#!/bin/sh\nprintf "%s" "${ANYTIME_TODO_TRUSTED-<unset>}"\n')
        (fake / "python3").chmod(0o755)
        self.path = f"{fake}:{os.environ['PATH']}"

    def tearDown(self):
        shutil.rmtree(self.t)

    def seen(self, **env):
        e = {"PATH": self.path, "HOME": str(self.t), "XDG_CONFIG_HOME": str(self.t), "FLEET_AGENT": "minta-agent"}
        e.update(env)
        return subprocess.run(["sh", str(BIN), "list"], capture_output=True, text=True, env=e, cwd=self.t).stdout

    def test_the_box_list_reaches_the_cli(self):
        (self.cfg / "trusted").write_text("# komment\nmas=p_x\nminta=minta,p_owner,p_pm\n")
        self.assertEqual(self.seen(), "minta,p_owner,p_pm")

    def test_no_line_means_no_list(self):
        (self.cfg / "trusted").write_text("mas=p_x\n")
        self.assertEqual(self.seen(), "<unset>")

    def test_an_explicit_environment_wins(self):
        (self.cfg / "trusted").write_text("minta=minta,p_owner\n")
        self.assertEqual(self.seen(ANYTIME_TODO_TRUSTED="p_only"), "p_only")


class Tool(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="fleet-trust-home-"))
        cfg = self.home / ".config" / "todo"
        cfg.mkdir(parents=True)
        (cfg / "handles").write_text("paul-cfo=paul\n")
        for h in ("paul", "solo"):
            (cfg / f"{h}.token").write_text("x\n")
        self.cfg = cfg
        self.agents = [_entry("paul-cfo"), _entry("solo"), _entry("old", status="dormant")]

    def tearDown(self):
        shutil.rmtree(self.home)

    def check(self):
        from fleet import todo_trust
        return {r["agent"]: r for r in todo_trust.check(self.agents, home=self.home)}

    def test_check_finds_missing_lists_and_the_probe_is_not_screened(self):
        r = self.check()
        self.assertEqual(set(r), {"paul-cfo", "solo"})                 # az alvó ágens kimarad
        self.assertEqual(r["paul-cfo"]["handle"], "paul")
        self.assertEqual(r["paul-cfo"]["status"], "missing")
        self.assertEqual(r["paul-cfo"]["probe"], "not-screened")       # mérve: az idegen tétele átjutna

    def test_set_is_a_dry_run_by_default(self):
        from fleet import todo_trust
        out = todo_trust.set_list("paul", ["p_krisz", "p_thufir"], home=self.home, apply=False)
        self.assertFalse((self.cfg / "trusted").exists())
        self.assertEqual(out["after"], "paul,p_krisz,p_thufir")
        self.assertIsNone(out["before"])

    def test_apply_writes_backs_up_measures_and_leaves_a_receipt(self):
        from fleet import todo_trust
        (self.cfg / "trusted").write_text("solo=solo,p_krisz\n")
        out = todo_trust.set_list("paul", ["p_krisz", "p_thufir"], home=self.home, apply=True)
        self.assertEqual((self.cfg / "trusted").read_text(), "solo=solo,p_krisz\npaul=paul,p_krisz,p_thufir\n")
        self.assertEqual(Path(out["backup"]).read_text(), "solo=solo,p_krisz\n")
        self.assertIn(out["backup"], out["rollback"])
        receipt = json.loads(Path(out["receipt"]).read_text())
        self.assertEqual(receipt["after"], "paul,p_krisz,p_thufir")
        self.assertEqual(receipt["probe"], "screened")                 # mérve: az idegen tétele untrusted
        r = self.check()
        self.assertEqual((r["paul-cfo"]["status"], r["paul-cfo"]["probe"]), ("ok", "screened"))
        self.assertEqual((r["solo"]["status"], r["solo"]["probe"]), ("ok", "screened"))

    def test_self_only_list_is_flagged(self):
        (self.cfg / "trusted").write_text("solo=solo\n")
        self.assertEqual(self.check()["solo"]["status"], "self-only")

    def test_bad_principal_is_refused(self):
        from fleet import todo_trust
        with self.assertRaises(ValueError):
            todo_trust.set_list("paul", ["p_krisz,p_x"], home=self.home, apply=True)
        with self.assertRaises(ValueError):
            todo_trust.set_list("paul", ["x y"], home=self.home, apply=True)


class Cli(unittest.TestCase):
    def test_set_without_apply_is_a_dry_run_through_the_real_cli(self):
        home = Path(tempfile.mkdtemp(prefix="fleet-trust-cli-"))
        try:
            env = {**os.environ, "HOME": str(home), "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
            r = subprocess.run([sys.executable, "-m", "fleet.cli", "todo-trust", "set", "paul", "--trust", "p_krisz"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("DRY RUN", r.stdout)
            self.assertFalse((home / ".config" / "todo" / "trusted").exists())
        finally:
            shutil.rmtree(home)


class DoctorSaysAnOpenList(unittest.TestCase):
    """A lista nélküli todo-bekötés eddig néma volt: bárki tétele elvégzendőnek számított."""

    def test_only_a_wired_agent_without_a_list_is_warned(self):
        from fleet import todo_trust
        home = Path(tempfile.mkdtemp(prefix="fleet-trust-"))
        self.addCleanup(shutil.rmtree, home)
        cfg, wd = home / ".config" / "todo", home / "minta-agent"
        cfg.mkdir(parents=True), wd.mkdir()
        e = _entry("minta-agent", workdir="%h/minta-agent")
        with unittest.mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(home / ".config")}):
            said = lambda: todo_trust.warnings_for(e, home)  # noqa: E731
            self.assertEqual(said(), [])                      # nincs todo
            (cfg / "handles").write_text("minta-agent=minta\n")
            (cfg / "minta.token").write_text("x\n")
            self.assertIn("fleet todo-trust set minta", said()[0])
            (wd / "mentat.json").write_text(json.dumps({"components": {"engine": {"todo_trusted": ["p_owner"]}}}))
            self.assertEqual(said(), [])                      # a repó mondja meg
            (wd / "mentat.json").unlink()
            (cfg / "trusted").write_text("minta=minta,p_owner\n")
            self.assertEqual(said(), [])                      # a szerver listája mondja meg

if __name__ == "__main__":
    unittest.main()
