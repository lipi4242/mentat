// Runs the plugin's own PreToolUse gates (hooks/hooks.json) for a harness that is not Claude Code.
// No rule lives here: which gate runs on which tool, its time limit and what its failure means are
// read from hooks.json, and the decision and its reason come from the gate.
//
//   verdict(translate, root) -> null (go ahead) | reason (block)
//   refreshIdentity(root)    -> the identity gate's session-start step (its local cache)
//
// `translate` returns the call in Claude Code's terms: [{tool_name, tool_input, cwd}], [] = nothing
// to check. Whatever goes wrong here blocks the call; nothing here ever asks.
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const PLUGIN = join(dirname(fileURLToPath(import.meta.url)), "..");
const failed = (what) => `Mentat gate could not run (${what}), so this call is blocked. Tell the user.`;

function gatesFor(tool) {
  const { hooks } = JSON.parse(readFileSync(join(PLUGIN, "hooks", "hooks.json"), "utf8"));
  const on = (m) => m === undefined || m === "" || m === "*" || new RegExp(`^(?:${m})$`).test(tool);
  return hooks.PreToolUse.filter((e) => on(e.matcher)).flatMap((e) => e.hooks);
}

// `--instance plugin` lets the identity gate step aside for a user-level gate in Claude Code's
// settings. That one does not run in this harness, so here the plugin's instance has to decide.
const command = (hook) => hook.command.replace(/\s--instance\s+plugin\b/, "");

function run(cmd, input, root, seconds) {
  return new Promise((done) => {
    // CLAUDE_PROJECT_DIR: this session's project (an inherited value may name another one).
    // MENTAT_ID_KAPU=deny: the gate's own switch for "nobody can answer a question here".
    // MENTAT_HARNESS: the gate also guards the settings that load it here (vedett_ut.py).
    const env = { ...process.env, CLAUDE_PLUGIN_ROOT: PLUGIN, CLAUDE_PROJECT_DIR: root, MENTAT_ID_KAPU: "deny", MENTAT_HARNESS: "1" };
    const child = spawn("/bin/sh", ["-c", cmd], { cwd: root, env, detached: true, stdio: ["pipe", "pipe", "ignore"] });
    const out = [];
    const timer = setTimeout(() => {
      try { process.kill(-child.pid, "SIGKILL"); } catch { /* already gone */ }
      done({ error: `no answer in ${seconds} s` });
    }, seconds * 1000);
    const end = (r) => { clearTimeout(timer); done(r); };
    child.on("error", (e) => end({ error: e.code || "start" }));
    child.on("close", (code) => end(code === 0 ? { out: Buffer.concat(out).toString("utf8").trim() } : { error: `exit ${code}` }));
    child.stdout.on("data", (d) => out.push(d));
    child.stdin.on("error", () => { /* the gate exited early: its exit code decides */ });
    child.stdin.end(JSON.stringify(input));
  });
}

async function ask(hook, call, root) {
  const r = await run(command(hook), { hook_event_name: "PreToolUse", ...call }, root, hook.timeout ?? 10);
  if (r.error) return hook.onFailure === "block" ? failed(r.error) : null;
  if (!r.out) return null;
  const said = JSON.parse(r.out).hookSpecificOutput ?? {};
  if (said.permissionDecision === undefined || said.permissionDecision === "allow") return null;
  return said.permissionDecisionReason || failed(`decision "${said.permissionDecision}" without a reason`);
}

export async function verdict(translate, root) {
  try {
    const calls = await translate();
    const asked = calls.flatMap((call) => {
      const gates = gatesFor(call.tool_name);
      if (!gates.length) throw new Error("no gate configured");
      return gates.map((g) => ask(g, call, root));
    });
    return (await Promise.all(asked)).find(Boolean) ?? null;
  } catch (e) {
    return failed(e?.message || String(e));
  }
}

export async function refreshIdentity(root) {
  const gate = '"${CLAUDE_PLUGIN_ROOT}/hooks/identitas/kapu.py"';
  await run(`python3 -I ${gate} --session-start`, { cwd: root }, root, 15).catch(() => {}); // no cache: the gate reads live
}

/** A path the way both harnesses read it: `file://` URLs and `~` are expanded, the rest is relative to cwd. */
export function place(path, cwd) {
  let p = String(path);
  if (p.startsWith("file://")) p = fileURLToPath(p);
  if (p === "~" || p.startsWith("~/")) p = join(homedir(), p.slice(1));
  return resolve(cwd, p);
}
