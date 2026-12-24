// Two real programs, Pi and OpenCode, on one shared board: join, refused double claim, commit, review,
// verdict, handover, take, old owner refused. Empty HOMEs, throwaway repo, stand-in model: no account, no cost.
// node pair-real.mjs [dry|gates]   dry: the board commands only; gates: with the installed Mentat gates
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { model } from "./model.mjs";
const R = resolve(dirname(fileURLToPath(import.meta.url)), "../../../..");
const PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin";
const root = realpathSync(mkdtempSync(join(tmpdir(), "mentat-ket-"))), repo = join(root, "repo"), st = join(root, "st");
mkdirSync(st); mkdirSync(repo);
const sh = (c, cwd = repo) => { const r = spawnSync("bash", ["-c", c], { cwd, encoding: "utf8", env: { HOME: root, PATH } }); if (r.status) throw Error(c + r.stderr); return r.stdout.trim(); };
sh(`git init -q -b main; git config user.name x; git config user.email x@example.org; mkdir -p src; echo 1 > src/a.txt; git add .; git commit -qm one; git clone -q --bare . ${root}/tavoli.git; git remote add origin ${root}/tavoli.git; git push -q origin main 2>&1; git worktree add -q ${root}/pi-fa -b pi-ag; git worktree add -q ${root}/oc-fa -b oc-ag`);
writeFileSync(join(root, "k.sh"), `S=${st}
P() { PYTHONPATH=${R}/fleet/src python3 -B -c "import sys; from fleet.pair_cli import main; sys.exit(main())" --group WORK "$@"; }
J() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(eval(sys.argv[1]))' "$1"; }
W() { for i in $(seq 60); do [ -s "$S/$1" ] && return; [ -e "$S/FAIL" ] && break; sleep .3; done; echo "never came: $1"; exit 1; }
D() { echo ok > "$S/$1"; }
`);
const c = (body) => `. ${root}/k.sh; set -eo pipefail; trap '[ $? = 0 ] || touch $S/FAIL' EXIT; ${body}`;
const steps = {
  pi: [
    c(`P join pi-agent pi | tee $S/pi.json; J 'd["session"]' < $S/pi.json > $S/pi`),
    c(`W oc; ME=$(cat $S/pi); P --me $ME claim k1 T-1 main implement src --title Trial > $S/claim.json; cat $S/claim.json; D claimed`),
    c(`ME=$(cat $S/pi); echo 2 > src/a.txt; G=$(J 'd["generation"]' < $S/claim.json); C=$(J 'd["checkpoint"]' < $S/claim.json); P --me $ME check k2 T-1 main $G $C; git commit -qam two; git push -q origin pi-ag 2>&1; git rev-parse HEAD > $S/sha; P --me $ME checkpoint k3 T-1 main $G $C $(cat $S/sha) "done, test: cat src/a.txt"  | tee $S/cp.json`),
    c(`ME=$(cat $S/pi); P --me $ME review $(cat $S/oc) T-1 k4 "cat src/a.txt; no risk" $(cat $S/sha) | tee $S/rev.json; D asked`),
    c(`W verdict; ME=$(cat $S/pi); P --me $ME inbox | tee $S/pi-inbox.json; P --me $ME status`),
    c(`ME=$(cat $S/pi); G=$(J 'd["generation"]' < $S/claim.json); C=$(J 'd["checkpoint"]' < $S/cp.json); P --me $ME handover k5 T-1 main $G $C $(cat $S/oc) | tee $S/ho.json; D handed; W taken; P --me $ME status | tee $S/end.json; P --me $ME check k9 T-1 main $G $C && echo "BAD: the old owner can still write" || echo "old owner refused, right"; D over`),
  ],
  opencode: [
    c(`P join oc-agent opencode | tee $S/oc.json; J 'd["session"]' < $S/oc.json > $S/oc`),
    c(`W claimed; ME=$(cat $S/oc); P --me $ME claim q1 T-1 main implement src --title Other && echo "BAD: claimed twice" || echo "refused, right"`),
    c(`W asked; ME=$(cat $S/oc); P --me $ME inbox | tee $S/oc-inbox.json; SEQ=$(J '[m for m in (d if isinstance(d,list) else d.get("messages") or d.get("inbox"))][-1]["seq"]' < $S/oc-inbox.json); git clone -q ${root}/tavoli.git $S/tiszta; git -C $S/tiszta checkout -q $(cat $S/sha); cat $S/tiszta/src/a.txt; P --me $ME verdict $SEQ $(cat $S/sha) accepted; D verdict`),
    c(`W handed; ME=$(cat $S/oc); P --me $ME recover T-1 | tee $S/rec.json; G=$(J 'd["generation"]' < $S/ho.json); C=$(J 'd["checkpoint"]' < $S/ho.json); P --me $ME take q5 T-1 main $G $C | tee $S/take.json; D taken`),
    c(`W over; ME=$(cat $S/oc); git reset -q --hard $(cat $S/sha); echo 3 > src/a.txt; G=$(J 'd["generation"]' < $S/take.json); C=$(J 'd["checkpoint"]' < $S/take.json); P --me $ME check q6 T-1 main $G $C; git commit -qam three; git push -q origin oc-ag 2>&1; P --me $ME checkpoint q7 T-1 main $G $C $(git rev-parse HEAD) "continued"; P --me $ME status`),
  ],
};
const H = {
  pi: { tool: "bash", dir: "pi-fa", argv: ["pi", "-p", "--provider", "fake", "--model", "m", "go"], setup(h, url) {
    mkdirSync(join(h, ".pi/agent"), { recursive: true });
    writeFileSync(join(h, ".pi/agent/models.json"), JSON.stringify({ providers: { fake: { baseUrl: url, api: "openai-completions", apiKey: "x", models: [{ id: "m" }] } } })); } },
  opencode: { tool: "shell", dir: "oc-fa", argv: ["opencode", "run", "--standalone", "--auto", "--model", "fake/m", "go"], setup(h, url) {
    mkdirSync(join(h, ".config/opencode"), { recursive: true });
    writeFileSync(join(h, ".config/opencode/opencode.json"), JSON.stringify({ provider: { fake: { npm: "@ai-sdk/openai-compatible", options: { baseURL: url, apiKey: "x" }, models: { m: { name: "m" } } } } })); } },
};
async function dry(name) {
  let out = "";
  for (const [i, body] of steps[name].entries()) {
    const ch = spawn("bash", ["-c", body], { cwd: join(root, H[name].dir), env: { HOME: root, PATH } }); let o = "";
    ch.stdout.on("data", (d) => { o += d; }); ch.stderr.on("data", (d) => { o += d; }); const code = await new Promise((ok) => ch.on("close", ok));
    out += `-- ${name} ${i + 1} (${code})\n${o.slice(-900)}\n`; if (code) break;
  }
  return out;
}
async function run(name) {
  if (process.argv[2] === "dry") return dry(name);
  const h = H[name], home = join(root, "h-" + name), fake = await model(steps[name].map((command) => ({ tool: h.tool, args: { command } })));
  h.setup(home, fake.url);
  if (process.argv[2] === "gates") { const r = spawnSync("python3", ["-B", "-m", "fleet.harness_install", name], { env: { HOME: home, PATH, PYTHONPATH: R + "/fleet/src" }, encoding: "utf8" }); if (r.status) throw Error(r.stderr); }
  const child = spawn("env", ["-i", `HOME=${home}`, `TMPDIR=${root}`, `PATH=${PATH}`, ...h.argv], { cwd: join(root, h.dir), stdio: ["ignore", "ignore", "pipe"] });
  let err = ""; child.stderr.on("data", (d) => { err += d; });
  const t = setTimeout(() => child.kill("SIGTERM"), 55_000), code = await new Promise((ok) => child.on("close", ok)); clearTimeout(t); fake.close();
  const out = (fake.seen.at(-1) ?? []).filter((m) => m.role === "tool").map((m) => typeof m.content === "string" ? m.content : m.content.map((x) => x.text).join(""));
  return `\n##### ${name} exit ${code}\n` + out.map((o, i) => `-- ${i + 1}\n${o.slice(0, 6000)}`).join("\n") + (code ? err.slice(-600) : "");
}
const [pi, oc] = await Promise.all(Object.keys(H).map(run)), db = (q) => sh(`sqlite3 .git/mentat-pair-v1/local.sqlite3 "${q}"`);
const names = db("select json_extract(response,'$.process.name') from result where key='session:process' order by 1");
const wrong = Object.entries({
  "every step ran": !existsSync(join(st, "FAIL")) && [pi, oc].every((o) => !o.includes("never came:")),
  "each session is known by its own program": process.argv[2] === "dry" || names === "opencode\npi",
  "a taken task cannot be claimed again": oc.includes("refused, right"),
  "the review reached the author": /"kind": "verdict".*"body": "accepted"/.test(pi),
  "the old owner is locked out": pi.includes("old owner refused, right"),
  "the work went on in the other program": oc.includes('"note": "continued"'),
}).filter(([what, ok]) => (console.log(ok ? "ok " : "BAD", what), !ok));
if (wrong.length) console.log(pi, oc);
rmSync(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
console.log(wrong.length ? `RED: ${wrong.length} wrong` : "GREEN");
process.exit(wrong.length ? 1 : 0);
