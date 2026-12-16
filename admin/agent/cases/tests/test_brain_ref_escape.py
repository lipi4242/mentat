"""A brain_ref comes from the server: a ref that leaves the repo is never read
(the server's own context is used) and never copied into new files."""
import unittest

try:
    import pytest  # noqa: F401
except ImportError:  # pragma: no cover
    pytest = None

from _fixture import GAZ_ID
from test_admin import AdminRepo

CANARY = "CANARY-SECRET-0451"


class TestBrainRefEscape(AdminRepo):
    def setUp(self):
        super().setUp()
        self.seed()
        self.canary = self.root.parent / ("canary-%s.md" % self.root.name)
        self.canary.write_text("---\ntype: case\n---\n\n" + CANARY + "\n")
        self.addCleanup(self.canary.unlink)
        self.store.cases[GAZ_ID]["context"] = "server context"

    def refs(self):
        link = self.root / "agy" / "cases" / "link.md"
        link.symlink_to(self.canary)
        return {"parent": "../" + self.canary.name, "deep": "agy/../../" + self.canary.name,
                "absolute": str(self.canary), "symlink": "agy/cases/link.md"}

    def test_get_returns_the_server_context_not_the_file(self):
        for name, ref in self.refs().items():
            self.store.cases[GAZ_ID]["brain_ref"] = ref
            out = self.cli("--json", "show", GAZ_ID).stdout
            self.assertNotIn(CANARY, out, name)
            self.assertIn("server context", out, name)

    def test_migrate_to_markdown_does_not_copy_the_file(self):
        (self.root / "agy" / "cases" / "gazszamla.md").unlink()   # no local file: the context must come from get()
        for ref in self.refs().values():
            self.store.cases[GAZ_ID]["brain_ref"] = ref
            self.cli("migrate", "--to", "markdown", ok=False)
            files = [f for f in self.root.rglob("*.md") if not f.is_symlink() and not f.samefile(self.canary)]
            self.assertEqual([f.name for f in files if CANARY in f.read_text()], [], ref)
            for f in files:   # the next ref must regenerate the case file
                if "case_id: " + GAZ_ID in f.read_text():
                    f.unlink()

    def test_hidden_and_non_note_refs_are_never_read(self):
        env = self.root / ".env"   # the repo's own .env also holds the token
        env.write_text(env.read_text() + "# " + CANARY + "\n")
        (self.root / ".secrets").mkdir()
        (self.root / ".secrets" / "x.md").write_text(CANARY + "\n")
        (self.root / "agy" / "cases" / "notes.md").symlink_to(self.root / ".env")
        for ref in (".env", ".secrets/x.md", "agy/cases/notes.md"):
            self.store.cases[GAZ_ID]["brain_ref"] = ref
            out = self.cli("--json", "show", GAZ_ID).stdout
            self.assertNotIn(CANARY, out, ref)
            self.assertIn("server context", out, ref)

    def test_sync_reports_an_escaping_ref_as_missing_without_reading_it(self):
        self.store.cases[GAZ_ID]["brain_ref"] = "../" + self.canary.name
        p = self.cli("sync", ok=False)
        self.assertIn("brain file missing", p.stdout)
