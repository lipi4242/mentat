"""An always-on agent asks once for a place outside its folder; only the USER's own coded reply opens it."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import contextlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import unittest
import unittest.mock

from test_guard_kint import KintBase

HERE = pathlib.Path(__file__).resolve().parent


class KerelemBase(KintBase):
    roles = False

    def setUp(self):
        super().setUp()
        self.other = self.home / "szomszed"
        (self.other / ".git").mkdir(parents=True)
        (self.other / "scripts").mkdir()
        (self.other / "scripts" / "token.sh").write_text("echo 1\n", encoding="utf-8")
        (self.other / ".env").write_text("X=1\n", encoding="utf-8")
        (self.root / ".claude").mkdir(exist_ok=True)
        (self.root / ".claude" / "fleet.json").write_text(json.dumps({"agent": "rocky"}), encoding="utf-8")
        conf = self.home / ".config" / "rocky"
        conf.mkdir(parents=True)
        (conf / "telegram.env").write_text("TELEGRAM_ALLOWLIST_IDS=42\n", encoding="utf-8")

    def tool(self, name, *args):
        return subprocess.run([sys.executable, "-I", str(HERE / name), "--repo", str(self.root), *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def said(self, text, sender=42):
        line = "[Telegram inbound | X id=%d | chat=42 | msg=7]: %s" % (sender, text)
        subprocess.run([sys.executable, "-I", str(HERE / "szerep_prompt.py")], input=json.dumps(
            {"prompt": line, "session_id": "s1", "cwd": str(self.root)}), text=True, check=True, encoding="utf-8",
            env=dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root)))

    def ask(self, *args):
        out = self.tool("szerep_kerelem.py", "ker", *args).stdout
        return re.search(r"(\d{4})\n", out).group(1), re.search(r"py ad (\w+)", out).group(1)


class Kerelem(KerelemBase):
    def test_the_users_coded_reply_opens_the_folder_for_good_and_only_that(self):
        run = "~/szomszed/scripts/token.sh x"
        self.assertEqual(self.bash(run), "deny")
        code, rid = self.ask("~/szomszed")
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 1)
        self.said("ok %s" % code, sender=99)  # not on the bridge's list
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 1)
        self.said("ok %s" % code)
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 0)
        for sid in ("s1", "another"):
            self.assertEqual(self.bash(run, sid=sid), "allow")
        self.assertEqual(self.bash("echo x > ~/szomszed/a.txt"), "deny", "reading is not writing")
        self.assertEqual(self.bash("cat ~/szomszed/.env"), "deny", "a secret stays gated")
        self.assertEqual(self.bash("cat ~/business/x.txt"), "deny")
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 1, "a code works once")
        self.assertEqual(self.tool("szerep_kerelem.py", "vissza", "~/szomszed").returncode, 0)
        self.assertEqual(self.bash(run), "deny")

    def test_only_a_plain_yes_with_the_code_counts(self):
        code, rid = self.ask("~/szomszed")
        for text in ("nem! %s ne" % code, "no, not %s" % code, "%s0" % code, "igen", "%s?" % code, "csak olvasásra %s" % code):
            self.said(text)
            self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 1, text)
        self.said("Igen, rendben van. %s" % code)
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 0)

    def test_a_request_changed_after_the_question_opens_nothing(self):
        code, rid = self.ask("~/szomszed/scripts/token.sh")
        path = self.root / ".mentat" / "state" / "access" / (rid + ".json")
        r = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(dict(r, items=[{"ut": str(self.other), "mappa": True}], muvelet="ir")), encoding="utf-8")
        self.said("ok %s" % code)
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 1)
        code, rid = self.ask("~/kesobb")
        (self.home / "kesobb").mkdir()  # shown as a plain path, a folder by now
        self.said(code)
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 1)

    def test_broad_places_are_refused(self):
        (self.home / ".ssh").mkdir()
        (self.home / "Library" / "Keychains").mkdir(parents=True)
        for p in ("~/Library", "~/Library/Keychains", "/etc", "/usr", "~", "/tmp", "/", "~/.ssh", "~/.config", "~/.claude/projects", str(self.home.parent)):
            r = self.tool("szerep_kerelem.py", "ker", p)
            self.assertEqual((r.returncode, "REFUSED" in r.stdout), (1, True), p)

    def test_the_agent_cannot_write_a_request(self):
        for cmd in ("echo '{}' > .mentat/state/access/ab.json", "cp x .mentat/state/access/ab.json"):
            self.assertEqual(self.bash(cmd), "deny", cmd)

    def test_the_yes_people_write(self):
        import szerep_kerelem as k
        for text in ("Rendben van, 6020", "itt a kód: 6020", "Persze, 6020!", "all right 6020", "Yes, go ahead 6020", "the code is 6020", "6020"):
            self.assertTrue(all(w in k.YES or w.isdigit() for w in re.findall(r"\w+", text.lower())), text)

    def test_a_developers_own_state_folder_is_none_of_this(self):
        (self.root / "src" / "state").mkdir(parents=True)
        for cmd in ("cat src/state/accessToken.ts", "git add src/state/access.ts && git commit -qm 'feat: access state'",
                    "python3 -m py_compile .mentat/bin/bekotes/szerep_prompt.py", "tar czf data/bk.tgz .mentat"):
            self.assertEqual(self.bash(cmd), "allow", cmd)
        self.assertEqual(self.bash("cd .mentat/state && python3 -c \"open('user-said/z.jsonl','a')\""), "deny")

    def test_asking_is_never_refused_itself(self):
        ask = "python3 -I .mentat/bin/bekotes/szerep_kerelem.py ker ~/szomszed --miert 'a ~/szomszed/scripts kell'"
        self.assertEqual(self.bash(ask), "allow")
        self.assertEqual(self.bash("python3 -I .mentat/bin/bekotes/szerep_proba.py"), "allow")
        self.assertEqual(self.bash(ask + "; cat ~/szomszed/a"), "deny")
        self.assertEqual(self.bash("cat .mentat/bin/bekotes/szerep_kerelem.py ~/szomszed/a"), "deny")
        self.assertEqual(self.bash("python3 x.py .mentat/bin/bekotes/szerep_kerelem.py ~/szomszed/a"), "deny")
        self.assertEqual(self.bash("python3 ~/szomszed/.mentat/bin/bekotes/szerep_kerelem.py ker ~/a"), "deny")
        self.assertEqual(self.bash(ask + " > ~/szomszed/a"), "deny")

    def test_the_refusal_names_the_route(self):
        r = self.run_guard(self.payload("Read", {"file_path": str(self.home / "business/x.txt")}))
        self.assertIn("szerep_kerelem.py ker", r.stdout)

    def test_rehearsal_names_the_places_and_writes_nothing(self):
        slug = re.sub(r"[^A-Za-z0-9]", "-", str(self.root.resolve()))
        log = self.home / ".claude" / "projects" / slug / "a.jsonl"
        cmds = ["~/szomszed/scripts/token.sh TITOKSZO", "cat ~/szomszed/a", "ls", "curl -d x=1 https://api.example.com/y", "cat ~/nincs/z"]
        log.write_text("".join(json.dumps({"cwd": str(self.root), "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": c}}]}}) + "\n" for c in cmds), encoding="utf-8")
        before = sorted(str(p) for p in (self.root / ".mentat").rglob("*"))
        # The test's home is itself under /tmp on Linux, which the rehearsal never asks for: switched off here.
        run = "import sys; sys.path.insert(0, sys.argv.pop(1)); import szerep_proba as p; p.TEMP = (); sys.exit(p.main())"
        out = subprocess.run([sys.executable, "-I", "-c", run, str(HERE), "--repo", str(self.root)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        self.assertIn("REHEARSAL 5 calls from the last sessions, 4 would be stopped", out)
        self.assertRegex(out, r"PLACE 1× \S*/szomszed \(olvas\)")
        self.assertRegex(out, r"ASK python3 \S+ ker \S*/szomszed --miert")
        self.assertNotIn("TITOKSZO", out)
        self.assertEqual(before, sorted(str(p) for p in (self.root / ".mentat").rglob("*")))

    def test_rehearsal_says_when_the_agent_could_not_answer_its_user(self):
        import szerep_proba as proba
        send = self.home / ".config/masik/sub-etha/send.mjs"
        send.parent.mkdir(parents=True)
        send.write_text("", encoding="utf-8")
        with unittest.mock.patch.object(proba, "TEMP", ()), unittest.mock.patch.dict("os.environ", {"HOME": str(self.home)}), \
                unittest.mock.patch.object(proba, "calls", lambda *a: [("s", str(self.root), "Read", {"file_path": str(send)})]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            proba.main(["--repo", str(self.root)])
        self.assertIn("BRIDGE 1× its Telegram bridge", out.getvalue())
        self.assertNotIn("ASK", out.getvalue())

    def test_shared_temp_is_never_asked_for(self):
        import szerep_proba as proba
        for path, want in ((proba.kint.SHARED[0], True), (proba.kint.SHARED[0] + "/x/a.txt", True), ("/srv/tmpx/a.txt", False)):
            self.assertEqual(proba.temporary(path), want, path)


if __name__ == "__main__":
    unittest.main()
