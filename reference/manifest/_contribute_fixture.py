"""A fake install for the contribute tests: an agent repo with the tools in .mentat/bin/ (as the
install puts them), a release.json naming one shipped tool, a vendored engine, a private brain, a
release tree to diff against, and a fake `gh` that logs every call and its JSON input. Nothing
reaches GitHub. Every secret-shaped fixture is built at run time."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = ["mentat_contribute.py", "mentat_contribute_gh.py", "mentat_contribute_post.py", "mentat_contribute_scope.py",
         "mentat_contribute_text.py", "mentat_contribute_base.py", "mentat_bugreport.py", "mentat_bugreport_draft.py", "mentat_bugreport_env.py",
         "mentat_bugreport_gh.py", "mentat_bugreport_redact.py", "mentat_bugreport_names.py", "mentat_secret_scan.py", "mentat_verify.py",
         "mentat_manifest.py", "mentat_rules.py", "mentat_roles.py"]
WIDGET = "def greet(name):\n    return 'hello ' + name\n\n\ndef farewell():\n    return 'bye'\n"
REDUCER = "def reduce(state):\n    return state\n"
MAIL = "anna.kovacs" + "@" + "corp-mail.hu"
HOME = "/Us" + "ers/annak/agent/.env"
GH_TOKEN = "gh" + "p_" + "aB3dE5gH7jK9" * 3
CURL = ('curl -o ".mentat/bin/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.0/reference/manifest/'
        '{mentat_widget.py}" -o .mentat/bin/release.json "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.0/release.json"\n')
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
payload = None
if "--input" in a:
    payload = json.load(open(a[a.index("--input") + 1]))
open(os.environ["FAKE_GH_LOG"], "a").write(json.dumps({"args": a, "input": payload, "host": os.environ.get("GH_HOST")}) + "\n")
if a[:2] == ["auth", "status"]:
    sys.exit(1 if os.environ.get("FAKE_GH_NOAUTH") else 0)
if a[:1] == ["issue"]:
    print("https://github.com/lipi4242/mentat/issues/99"); sys.exit(0)
p = a[3] if a[:3] == ["api", "--hostname", "github.com"] else ""
def out(o): print(json.dumps(o)); sys.exit(0)
if p == "user": out({"login": "octo", "id": 4242})
if p.endswith("/forks"): out({"full_name": "octo/mentat", "owner": {"login": os.environ.get("FAKE_FORK_OWNER", "octo")},
                               "source": {"full_name": "lipi4242/mentat"}})
if "/git/ref/tags/" in p: out({"object": {"type": "commit", "sha": "c0"}})
if p.endswith("/git/commits/c0"): out({"tree": {"sha": "t0"}})
if "/git/trees/t0" in p: out({"tree": [{"path": k, "mode": "100644", "type": "blob", "sha": v}
                                       for k, v in json.loads(os.environ["FAKE_BLOBS"]).items()]})
if p.endswith("/git/blobs"): out({"sha": "b1"})
if p.endswith("/git/trees"): out({"sha": "t1"})
if p.endswith("/git/commits"): out({"sha": "c1"})
if p.endswith("/git/refs"): out({"ref": "x"})
if p.endswith("/pulls"): out({"html_url": "https://github.com/lipi4242/mentat/pull/7"})
if p.endswith("/issues"): out({"html_url": "https://github.com/lipi4242/mentat/issues/99"})
sys.exit(2)
'''


def blob(text):
    data = text.encode()
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()  # git blob id


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Install:
    def __init__(self, on=True):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.repo, self.base, self.bin = self.tmp / "agent", self.tmp / "release", self.tmp / "agent/.mentat/bin"
        self.bin.mkdir(parents=True)
        for t in TOOLS:
            shutil.copy(HERE / t, self.bin / t)
        (self.bin / "release.json").write_text(json.dumps({"version": "0.5.1", "files": {"mentat_widget.py": sha(WIDGET)}}))
        (self.bin / "mentat_widget.py").write_text(WIDGET)
        (self.repo / "brain/people").mkdir(parents=True)
        (self.repo / "brain/people/kovacs-anna.md").write_text("Anna's phone and address\n")
        (self.repo / "notes.md").write_text("private notes\n")
        agent = {"name": "zeta-agent"}
        if on:
            agent["upstream_contributions"] = True
        (self.repo / "mentat.json").write_text(json.dumps({"schema": 1, "agent": agent}))
        (self.repo / "anytime_engine").mkdir()
        (self.repo / "anytime_engine/VERSION").write_text("version=0.5.1\nsha256=x\n")
        (self.repo / "anytime_engine/reducer.py").write_text(REDUCER)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        (self.base / "reference/manifest").mkdir(parents=True)
        (self.base / "reference/initialization.md").write_text(CURL)
        (self.base / "reference/manifest/mentat_widget.py").write_text(WIDGET)
        (self.base / "engine/src/anytime_engine").mkdir(parents=True)
        (self.base / "engine/src/anytime_engine/__init__.py").write_text('__version__ = "0.5.1"\n')
        (self.base / "engine/src/anytime_engine/reducer.py").write_text(REDUCER)
        (self.base / "release.json").write_text(json.dumps({"version": "0.5.1"}))
        gh_dir = self.tmp / "fakebin"
        gh_dir.mkdir()
        (gh_dir / "gh").write_text(FAKE_GH)
        (gh_dir / "gh").chmod(0o755)
        self.log = self.tmp / "gh.log"
        self.env = dict(os.environ, PATH="%s:%s" % (gh_dir, os.environ["PATH"]), HOME=str(self.tmp / "home"),
                        FAKE_GH_LOG=str(self.log), FAKE_BLOBS=json.dumps({
                            "reference/manifest/mentat_widget.py": blob(WIDGET),
                            "engine/src/anytime_engine/reducer.py": blob(REDUCER)}))
        for k in ("MENTAT_SRC", "CLAUDE_CODE_ENTRYPOINT", "CLAUDECODE"):
            self.env.pop(k, None)

    def fix(self, extra=""):
        (self.bin / "mentat_widget.py").write_text(WIDGET.replace("'hello ' + name", "'hello, ' + name" + extra))

    def run(self, *args, **env):
        return subprocess.run([sys.executable, "-I", str(self.bin / "mentat_contribute.py"), *args, "--repo", str(self.repo)],
                              capture_output=True, text=True, timeout=60, env=dict(self.env, **env))

    def draft(self, *extra, base=True, **env):
        args = ["draft", "--title", "widget greets without a comma", "--why", "greet() drops the comma.",
                "--tested", "ran the widget"] + (["--base", str(self.base)] if base else []) + list(extra)
        r = self.run(*args, **env)
        out = [l.split(" ", 1)[1] for l in r.stdout.splitlines() if l.startswith("DRAFT ")]
        return r, (pathlib.Path(out[0]) if out else None)

    def code(self, d):
        return json.loads((d / "draft.json").read_text())["digest"]

    def calls(self):
        return [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []

    def writes(self):
        return [c for c in self.calls() if c["input"] is not None]
