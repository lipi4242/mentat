"""#315: a mentat.json-ban felvett szerep szerepfájl nélkül minden eszközt tiltott. A `roles`, a
`role-files` és a `mentat_upgrade apply` a hiányzó szerepfájlt a szállított sablonból hozza
létre, bekotes.json nélkül is; meglévő szerepfájlt soha nem ír felül."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import pathlib
import tempfile
import unittest

from test_roles import run
from test_upgrade import Base
import _upgrade_fixture as fx


def manifest(root):
    return json.loads((root / "mentat.json").read_text(encoding="utf-8"))


class RoleFiles(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        run(self.root, "init-brain", "--name", "Bob", "--language", "hu", "--brain-root", "agy",
            "--version", "0.2.0")
        self.szerepek = self.root / "agy" / "szerepek"

    def test_roles_writes_the_missing_role_files_without_bekotes_json(self):
        r = run(self.root, "roles", "--default", "kiado", "--install", "fejleszto")
        self.assertEqual(r.returncode, 0, r.stderr)
        for n in ("kiado", "fejleszto"):
            text = (self.szerepek / (n + ".md")).read_text(encoding="utf-8")
            self.assertNotIn("<BUSINESS>", text)
            self.assertNotIn("<FORRASOK>", text)
            self.assertIn("Bob", text, n)  # no bekotes.json: the agent's name
            self.assertIn("`szerep=%s` blokkjában" % n, text)
            self.assertIn(str(pathlib.Path("agy") / "szerepek" / (n + ".md")), r.stdout)
        onkep = (self.root / "agy" / "szerep-onkep.md").read_text(encoding="utf-8")
        self.assertIn("szerep=kiado", onkep)
        self.assertIn("szerep=fejleszto", onkep)

    def test_an_existing_role_file_is_never_overwritten(self):
        self.szerepek.mkdir(parents=True)
        (self.szerepek / "fejleszto.md").write_text("SAJAT\n", encoding="utf-8")
        self.assertEqual(run(self.root, "roles", "--default", "fejleszto").returncode, 0)
        self.assertEqual((self.szerepek / "fejleszto.md").read_text(encoding="utf-8"), "SAJAT\n")

    def test_the_business_name_comes_from_bekotes_json_when_there_is_one(self):
        biz = self.root / "agy" / "business" / "zoldag"
        biz.mkdir(parents=True)
        (biz / "bekotes.json").write_text(json.dumps({"name": "Zöldág Kertészet", "sources": [
            {"name": "zoldag-web", "kind": "repo", "path": "~/x"}]}), encoding="utf-8")
        self.assertEqual(run(self.root, "roles", "--default", "asszisztens").returncode, 0)
        text = (self.szerepek / "asszisztens.md").read_text(encoding="utf-8")
        self.assertIn("Zöldág Kertészet", text)
        self.assertNotIn("Bob", text)

    def test_role_files_repairs_the_installed_roles_and_is_idempotent(self):
        self.assertEqual(run(self.root, "roles", "--default", "asszisztens", "--install", "kiado").returncode, 0)
        (self.szerepek / "kiado.md").unlink()
        before = (self.szerepek / "asszisztens.md").read_bytes()
        r = run(self.root, "role-files")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.szerepek / "kiado.md").is_file())
        self.assertEqual((self.szerepek / "asszisztens.md").read_bytes(), before)
        again = run(self.root, "role-files")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("0", again.stdout)

    def test_role_files_fails_loudly_for_a_role_it_cannot_make(self):
        m = manifest(self.root)
        m["roles"] = {"default": "penzugy", "installed": ["penzugy"]}
        (self.root / "mentat.json").write_text(json.dumps(m), encoding="utf-8")
        r = run(self.root, "role-files")
        self.assertEqual(r.returncode, 1)
        self.assertIn("penzugy", r.stderr)


class UpgradeMakesRoleFiles(Base):
    """A brain with roles in mentat.json and no role files: apply writes and commits them."""

    def test_apply_creates_the_missing_role_files(self):
        fx.init(self.root, self.env)
        self.assertEqual(run(self.root, "init-brain", "--name", "Teszt", "--language", "hu",
                             "--brain-root", "agy", "--version", "0.5.1").returncode, 0)
        m = manifest(self.root)
        m["roles"] = {"default": "kiado", "installed": ["kiado", "fejleszto"]}
        (self.root / "mentat.json").write_text(json.dumps(m), encoding="utf-8")
        (self.root / "AGENTS.md").write_text("# Teszt\n", encoding="utf-8")
        fx.commit(self.root, "0.5.1 brain", self.env)
        self.assertEqual(self.up("plan").returncode, 0)
        r = self.up("apply", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n in ("kiado", "fejleszto"):
            self.assertTrue((self.root / "agy" / "szerepek" / (n + ".md")).is_file(), n)
        self.assertIn("role file", r.stdout)
        self.assertEqual(fx.git(self.root, "status", "--porcelain", env=self.env).stdout, "", "all committed")


if __name__ == "__main__":
    unittest.main()
