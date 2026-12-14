"""Almappás ágens a fő flotta-repóban (`fleet new-agent --in-repo`), valódi gittel, fixture-ön:
a sparse-checkout csak a gyökér-CLAUDE.md-t és a saját mappát hozza ki; a próbaágens postcheckje
zöld; a join almappát is elfogad; az ágensmappán belüli worktree lelet; a többi ágens nem változik."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fleet import audit, cli, fleet_root, in_repo  # noqa: E402
from fleet.fleet_map import Finding  # noqa: E402
from fleet.join import join  # noqa: E402

EX = Path(__file__).resolve().parents[1] / "examples" / "registry"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "init.defaultBranch=main",
       "-c", "protocol.file.allow=always"]


def git(*a, cwd):
    return subprocess.run([*GIT, *a], cwd=cwd, capture_output=True, text=True, check=True).stdout


def tree_sha(d: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(d.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(d)).encode() + p.read_bytes())
    return h.hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.reg = self.d / "reg"
        shutil.copytree(EX, self.reg)
        old = os.environ.get("FLEET_REGISTRY")
        os.environ["FLEET_REGISTRY"] = str(self.reg)
        self.addCleanup(lambda: os.environ.__setitem__("FLEET_REGISTRY", old) if old is not None
                        else os.environ.pop("FLEET_REGISTRY", None))
        self.fmap = json.loads((self.reg / "fleet-map.json").read_text())
        self.main = self.d / "flotta"
        for sub in ("alpha", "beta"):
            (self.main / sub).mkdir(parents=True)
            (self.main / sub / "AGENTS.md").write_text(f"# {sub}\n")
        (self.main / "CLAUDE.md").write_text(fleet_root.render(self.fmap))
        (self.main / "README.md").write_text("a fő repó\n")
        (self.main / ".claude" / "rules").mkdir(parents=True)
        (self.main / ".claude" / "rules" / "x.md").write_text("gyökér-szabály\n")
        git("init", "-q", cwd=self.main)
        git("add", "-A", cwd=self.main)
        git("commit", "-q", "-m", "init", cwd=self.main)


class SparseClone(Base):
    def test_only_the_root_file_and_the_own_folder(self):
        dest = self.d / "box" / "flotta"
        r = in_repo.sparse_clone(str(self.main), dest, "alpha")
        self.assertTrue(r["ok"], r)
        got = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if ".git" not in p.parts and p.is_file())
        self.assertEqual(got, ["CLAUDE.md", "alpha/AGENTS.md"])
        self.assertEqual((dest / "CLAUDE.md").read_text(), (self.main / "CLAUDE.md").read_text())

    def test_bad_subdir_is_refused_before_cloning(self):
        for bad in ("", "../x", "/abs", "a/../b", ".git"):
            r = in_repo.sparse_clone(str(self.main), self.d / "x", bad)
            self.assertFalse(r["ok"], bad)
        self.assertFalse((self.d / "x").exists())


class NewAgent(Base):
    def test_probe_agent_postcheck_green_and_others_untouched(self):
        before = {s: tree_sha(self.main / s) for s in ("alpha", "beta")}
        r = in_repo.new_agent(self.main, "proba")
        self.assertTrue(r["ok"], r)
        self.assertTrue(all(ok for _, ok, _ in r["postcheck"]), r["postcheck"])
        m = json.loads((self.main / "proba" / ".claude" / "fleet.json").read_text())
        self.assertEqual(m["agent"], "proba")
        self.assertTrue((self.main / "proba" / ".claude" / "rules" / "fleet.md").is_file())
        self.assertFalse((self.main / ".claude" / "fleet.json").exists(), "a gyökér nem lesz ágens")
        self.assertEqual(before, {s: tree_sha(self.main / s) for s in ("alpha", "beta")})

    def test_refusals_write_nothing(self):
        cases = [(self.main, "alpha", "már létezik"), (self.main, "Rossz Név", "ágensnév"),
                 (self.d / "nincs-git", "proba", "git repó")]
        (self.d / "nincs-git").mkdir()
        for main, name, why in cases:
            r = in_repo.new_agent(main, name)
            self.assertFalse(r["ok"], name)
            self.assertIn(why, r["error"])
        (self.main / "CLAUDE.md").write_text("kézi gyökérfájl\n")
        r = in_repo.new_agent(self.main, "proba")
        self.assertFalse(r["ok"])
        self.assertIn("fleet map render --root", r["error"])
        self.assertFalse((self.main / "proba").exists())

    def test_join_accepts_a_subfolder_of_a_git_repo(self):
        (self.main / "delta").mkdir()
        res = join(self.main / "delta", agent="delta")
        self.assertEqual(res["agent"], "delta")

    def test_cli(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli.main(["new-agent", "proba", "--in-repo", str(self.main)])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("postcheck", out.getvalue())
        with redirect_stdout(io.StringIO()) as o2:
            rc = cli.main(["new-agent", "proba2"])
        self.assertEqual(rc, 1)
        self.assertIn("new-agent", o2.getvalue())  # a skillre mutat, az alapút nem változik


class Worktrees(Base):
    def test_worktree_inside_an_agent_folder_is_a_finding(self):
        git("worktree", "add", "-q", "-b", "kint", str(self.d / "kint"), cwd=self.main)
        self.assertEqual(in_repo.worktrees_inside_agents(self.main), [])
        git("worktree", "add", "-q", "-b", "bent", str(self.main / "alpha" / "wt"), cwd=self.main)
        self.assertEqual(in_repo.worktrees_inside_agents(self.main), [(self.main / "alpha" / "wt").resolve()])
        units = audit.collect(self.fmap, json.loads((self.reg / "agents.json").read_text()), self.reg,
                              home=self.d, root=self.main)
        found, _, _ = audit.run(units, {})
        codes = [f.code for f, _ in found]
        self.assertIn("worktree-in-agent", codes)
        self.assertIsInstance(found[0][0], Finding)


if __name__ == "__main__":
    unittest.main()
