"""The Pi window continues by itself on mail: real Node, real board, a stand-in for Pi's own calls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from fleet import harness_install as hi, pair_protocol
from fleet.pair import connect, run

SRC = str(Path(pair_protocol.__file__).resolve().parents[1])
JS = """
process.title='pi';const {board,LIMIT}=await import(process.env.BOARD);const {execFileSync}=await import('node:child_process');
const cli=(...a)=>JSON.parse(execFileSync(process.env.PY,['-m','fleet.pair','--group','g',...a],{encoding:'utf8'}));
const said=[];let full=0,ring=()=>{};const b=board({wake:t=>{said.push(t);ring()},full:()=>{full++;ring()}});
const next=(ms=8000)=>new Promise(ok=>{const t=setTimeout(()=>ok(false),ms);ring=()=>{clearTimeout(t);ok(true)}});
const me=process.env.ME||cli('join','pi-ablak','pi').session,other=process.env.OTHER;const out={};
const write=k=>cli('--me',other,'ask',me,'T-1',k,'?');const cwd=process.cwd();
"""


@unittest.skipUnless(shutil.which("node") and os.name != "nt", "node and a process list needed")
class Wake(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "ő könyvtár"
        self.root.mkdir()
        subprocess.run(["git", "init", "-qb", "topic"], cwd=self.root, check=True)
        self.db = connect(self.root / ".git")
        self.addCleanup(self.db.close)
        self.other = run(self.db, "g", None, "join", "masik", "claude-code")["session"]

    def js(self, body, setup=True):
        if setup:
            (self.root / ".git/mentat-pair-v1/PROTOCOL.md").write_text(pair_protocol.text(), encoding="utf-8")
        r = subprocess.run(["node", "--input-type=module", "-e", JS + body + "b.stop();console.log(JSON.stringify(out))"],
                           cwd=self.root, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "PYTHONPATH": SRC, "PYTHONDONTWRITEBYTECODE": "1", "PY": sys.executable,
                                "BOARD": (hi.SOURCE / "board.js").as_uri(), "OTHER": self.other})
        self.assertEqual("", r.stderr)
        return json.loads(r.stdout)

    def test_mail_wakes_once_and_unanswered_mail_does_not_loop(self):
        out = self.js("""write('k1');let n=next();await b.idle(cwd);out.first=await n;out.text=said[0];
            n=next(1500);await b.idle(cwd);out.again=await n;
            write('k2');n=next();await b.idle(cwd);out.second=await n;out.total=said.length;""")
        self.assertEqual((True, False, True, 2), (out["first"], out["again"], out["second"], out["total"]))
        self.assertIn('"g"', out["text"])

    def test_a_working_window_is_left_alone(self):
        out = self.js("""write('k1');const n=next(1500);const i=b.idle(cwd);b.stop();await i;out.woke=await n;""")
        self.assertFalse(out["woke"])

    def test_after_a_stop_by_the_owner_old_mail_stays_quiet(self):
        out = self.js("""write('k1');let n=next(1500);await b.idle(cwd,true);out.old=await n;
            n=next(20000);write('k2');out.fresh=await n;""")
        self.assertEqual((False, True), (out["old"], out["fresh"]))

    def test_two_agents_cannot_keep_each_other_busy_forever(self):
        out = self.js("""for(let i=0;i<LIMIT+1;i++){write('k'+i);const n=next();await b.idle(cwd);await n}
            out.woken=said.length;out.full=full;b.human();write('z');const n=next();await b.idle(cwd);await n;out.after=said.length;out.limit=LIMIT;""")
        self.assertEqual((out["limit"], 1, out["limit"] + 1), (out["woken"], out["full"], out["after"]))

    def test_no_board_no_trace(self):
        out = self.js("""write('k1');const n=next(1000);await b.idle(cwd);out.woke=await n;""", setup=False)
        self.assertFalse(out["woke"])

    def test_only_the_sessions_of_this_window(self):
        out = self.js("""out.mine=cli('mine');out.me=me;""")
        self.assertEqual([{"group": "g", "session": out["me"], "newest": 0}], out["mine"])


if __name__ == "__main__":
    unittest.main()
