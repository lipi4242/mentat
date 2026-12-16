"""A shipped skill's own files travel with it: every file a skill names that lives in its folder
(e.g. backlog's `verbs.<lang>.md`, `ac-form.<lang>.md`) is in the install's curl step, and the
installer puts it beside .claude/skills/<name>/SKILL.md, where the skill text says it is.

Measured: the backlog skill pointed at ac-form and the verb reference, but only SKILL.<lang>.md was
downloaded, so a fresh agent was told to read a file it did not have."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
RELEASE = HERE.parent.parent
sys.path.insert(0, str(HERE))
import mentat_skills  # noqa: E402
import mentat_verify  # noqa: E402

DOCS = (("initialization.md", "en"), ("initialization.hu.md", "hu"))
NAMED = re.compile(r"`([\w.-]+\.md)`")


def shipped(listing, lang):
    return sorted(d.split("/")[1] for d in listing if re.fullmatch(r"skills/[\w-]+/SKILL\.%s\.md" % lang, d))


def siblings(name, lang):
    """The files of skills/<name>/ that its SKILL.<lang>.md names, followed through those files too."""
    folder, seen, todo = RELEASE / "skills" / name, set(), ["SKILL.%s.md" % lang]
    while todo:
        for ref in NAMED.findall((folder / todo.pop()).read_text(encoding="utf-8")):
            if ref not in seen and not ref.startswith("SKILL.") and (folder / ref).is_file():
                seen.add(ref)
                todo.append(ref)
    return sorted(seen)


class SkillSiblings(unittest.TestCase):
    def test_the_backlog_skill_names_its_siblings(self):
        for lang in ("en", "hu"):  # the general checks below are only as good as this finding them
            self.assertEqual(siblings("backlog", lang), ["ac-form.%s.md" % lang, "verbs.%s.md" % lang])

    def test_every_named_sibling_is_downloaded(self):
        for doc, lang in DOCS:
            got = dict(mentat_verify.listing((RELEASE / "reference" / doc).read_text(encoding="utf-8")))
            for name in shipped(got, lang):
                for f in siblings(name, lang):
                    key = "skills/%s/%s" % (name, f)
                    self.assertEqual(got.get(key), key, (doc, key))

    def test_the_installer_puts_them_beside_the_skill(self):
        for doc, lang in DOCS:
            root = pathlib.Path(tempfile.mkdtemp())
            bin_dir = root / ".mentat" / "bin"  # exactly what the curl step downloads, nothing more
            for dest, path in mentat_verify.listing((RELEASE / "reference" / doc).read_text(encoding="utf-8")):
                if dest.startswith("skills/"):
                    (bin_dir / dest).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(RELEASE / path, bin_dir / dest)
            mentat_skills.install(root, lang, src=bin_dir / "skills")
            for name in mentat_skills.SKILLS:
                for f in siblings(name, lang):
                    got = root / ".claude" / "skills" / name / f
                    self.assertTrue(got.is_file(), (lang, str(got)))
                    self.assertEqual(got.read_bytes(), (RELEASE / "skills" / name / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
