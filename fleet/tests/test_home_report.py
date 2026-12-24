from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from fleet import harness_install as hi, home_live
from fleet.home_report import reported

START, BEGAN = "Tue Dec 22 10:45:48 2026", datetime(2026, 12, 22, 10, 45, 48, tzinfo=timezone.utc).timestamp()


class Reports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()

    def put(self, name="pi-7.json", **more):
        d = self.home / ".mentat/live"
        d.mkdir(parents=True, exist_ok=True)
        s = {"id": "s", "cwd": str(self.home / "bolt"), "title": "Számlák", "state": "working", "since": 5.5, "model": "openai/gpt-5"}
        (d / name).write_text(json.dumps({"schema": 1, "pid": 7, "started": BEGAN + 0.4, "sessions": [s], **more}))

    def test_joins_the_common_view(self):
        self.put()
        s, = home_live.local(self.home, lambda: {7: START}, lambda: "")
        self.assertEqual(("pi", "Számlák", "working", 7, "openai/gpt-5"), (s.harness, s.title, s.state, s.pid, s.model))

    def test_only_the_same_living_process_counts(self):
        self.put()
        self.assertEqual(1, len(reported(self.home, {7: START})))
        self.assertEqual([], reported(self.home, {}))
        self.assertEqual([], reported(self.home, {7: "Wed Dec 23 10:45:48 2026"}))

    def test_strange_files_are_skipped_or_unknown(self):
        self.put("pi-7.json", sessions=[{"id": "s", "cwd": "/x", "state": "uj"}])
        self.assertEqual(["unknown"], [r[4] for r in reported(self.home, {7: START})])
        for more in ({"schema": 2}, {"started": True}, {"sessions": 5}, {"sessions": [{"id": 5, "cwd": "/x"}]}, {"sessions": [None]}):
            self.put(**more)
            self.assertEqual([], reported(self.home, {7: START}))
        self.put("PI 7.json")
        (self.home / ".mentat/live/pi-7.json").write_text("{")
        self.assertEqual([], reported(self.home, {7: START}))


@unittest.skipUnless(shutil.which("node"), "node kell hozzá")
class Adapters(unittest.TestCase):
    """A két bővítmény a valódi Node-dal, a harness helyett rögzített eseményekkel."""

    def run_js(self, body):
        with tempfile.TemporaryDirectory() as home:
            js = "const load=n=>import(%s+n);const {readdirSync,readFileSync}=await import('node:fs');" % json.dumps((hi.SOURCE.as_uri() + "/"))
            js += "const live=process.env.HOME+'/.mentat/live/';const now=()=>readdirSync(live).filter(f=>f.endsWith('.json')).map(f=>JSON.parse(readFileSync(live+f)).sessions.map(s=>s.state+':'+s.title)).flat();"
            r = subprocess.run(["node", "--input-type=module", "-e", js + body], capture_output=True, text=True, timeout=30,
                               env={"HOME": home, "PATH": str(Path(shutil.which("node")).parent)})
        self.assertEqual("", r.stderr)
        return json.loads(r.stdout)

    def test_pi(self):
        out = self.run_js("""const h={};(await load('pi.js')).default({on:(e,f)=>{h[e]=f}});const out=[];
            const ctx={mode:'tui',cwd:'/x',sessionManager:{getSessionId:()=>'s',getSessionName:()=>'N'}};
            const go=async(e,v={},c=ctx)=>{await h[e](v,c);out.push(now()[0])};
            await go('session_start');await go('agent_start');await go('ui_prompt_start');await go('ui_prompt_end');
            await go('agent_end',{messages:[{role:'assistant',stopReason:'stop'}]});await go('agent_settled');
            await go('agent_start');await go('agent_end',{messages:[{role:'assistant',stopReason:'error'}]});await go('agent_settled');
            await go('agent_start',{}, {...ctx,mode:'print'});await h.session_shutdown();out.push(now().length);console.log(JSON.stringify(out))""")
        self.assertEqual(["idle", "working", "needs_you", "working", "working", "idle", "working", "working", "stopped", "stopped", 0],
                         [x.split(":")[0] if isinstance(x, str) else x for x in out])

    def test_pi_guard_follows_the_gate(self):
        out = self.run_js("""const h={},said=[],out=[];(await load('pi.js')).default({on:(e,f)=>{(h[e]??=[]).push(f)}});
            const ctx={mode:'tui',cwd:'/x',ui:{notify:(m,k)=>said.push(k)},sessionManager:{getSessionId:()=>'s'}},key=Symbol.for('mentat.gates');
            const go=async()=>{for(const f of h.session_start)await f({},ctx);out.push(JSON.parse(readFileSync(live+readdirSync(live)[0])).guard,said.length)};
            await go();globalThis[key]=true;await go();for(const f of h.session_shutdown)await f();await go();console.log(JSON.stringify(out))""")
        self.assertEqual([False, 1, True, 1, False, 2], out)

    def test_opencode_guard_is_true_only_when_active_everywhere(self):
        out = self.run_js("""const {guarded}=await load('opencode.js');const on={id:'mentat-gates',state:{status:'active'}},other={id:'x',state:{status:'active'}};
            const ctx=m=>({client:{plugin:{list:async({location:{directory:d}})=>{if(!m[d])throw 1;return {data:m[d]}}}}});const broken={state:{status:'failed'}};
            const all=[[{a:[other,on]},['a']],[{a:[other,broken]},['a']],[{a:[other]},['a']],[{a:[]},['a']],[{},['a']],[{},[]],[{a:[on],b:[other]},['a','b']],[{a:[on]},['a','b']]];
            const out=[];for(const [m,f] of all)out.push(await guarded(ctx(m),f));console.log(JSON.stringify(out))""")
        self.assertEqual([True, False, False, None, None, None, False, None], out)

    def test_opencode(self):
        out = self.run_js("""const {sessions}=await load('opencode.js');
            const ctx=(tabs,asks=[],route={type:'home'})=>({ui:{router:{current:()=>route},tabs:{enabled:()=>true,list:()=>tabs}},location:{directory:'/x'},
              data:{session:{get:()=>({title:'T',location:{directory:'/y'}}),status:()=>'running',permission:{list:()=>asks},form:{list:()=>undefined}}}});
            const old={sessionID:'regi',title:'R',busy:false,active:false};const t=x=>({sessionID:'s',title:'A',busy:false,active:true,...x});
            console.log(JSON.stringify([ctx([old,t({})]),ctx([t({busy:true})]),ctx([t({busy:true})],[1]),ctx([t({unread:'error'})]),ctx([]),ctx([],[],{type:'session',sessionID:'s'})]
              .map(c=>sessions(c).map(s=>s.state+':'+s.title+':'+s.cwd)[0]).concat(sessions(ctx([t({})]),new Set(['s']))[0].state)))""")
        self.assertEqual(["idle:A:/y", "working:A:/y", "needs_you:A:/y", "stopped:A:/y", "idle:null:/x", "working:T:/y", "stopped"], out)


if __name__ == "__main__":
    unittest.main()
