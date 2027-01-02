// Engedelykero ablak a pane-ben: mit olvas ki belole a hid (valodi ablakokbol), es mit SOHA nem ad tovabb.
import test from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { readDialog } from "../lib/pane-dialog.mjs";
import { pendingCall } from "../lib/pending-call.mjs";
import { dialogCommand } from "../lib/dialog-wire.mjs";
import { permissionAsk } from "../lib/messages.mjs";
import { PRIVACY, BOXED } from "./fixtures/pane-dialog.mjs";
import * as win from "./fixtures/dialog-windows.mjs";
import { tempDir } from "./tmp.mjs";

test("cim, leiras, ok, idokorlat a valodi ablakbol (ures sor all a kerdes folott)", () => {
  const d = readDialog(win.DESCRIBED);
  assert.equal(d.title, "Bash command");
  assert.equal(d.description, "Törli a régi ideiglenes mentéseket");
  assert.match(d.why, /^Dangerous rm operation on statically-unresolvable target/);
  assert.equal(d.timedMs, 118_000);
  assert.equal(readDialog(win.SUBAGENT).agent, true);
  assert.equal(readDialog(win.SUBAGENT).timedMs, 0);
  const h = readDialog(win.HOOKED);
  assert.equal(h.why, "This call holds your e-mail address, which may leave this machine.");
  assert.match(h.hook, /^Hook PreToolUse:Bash requires confirmation/);
});

test("ujjlenyomat: mas parancs mas ablak; a visszaszamlalo es a kurzor nem szamit", () => {
  const fp = (t) => readDialog(t).fingerprint;
  assert.notEqual(fp(win.DESCRIBED), fp(win.SUBAGENT));
  assert.notEqual(fp(win.DESCRIBED), fp(win.DESCRIBED.replaceAll("nincs-ilyen-mappa", "masik")), "a torzs is szamit");
  assert.equal(fp(win.DESCRIBED), fp(win.DESCRIBED.replace("1:58", "0:09")));
  assert.equal(fp(win.DESCRIBED), fp(win.DESCRIBED.replace("❯ 1. Yes", "  1. Yes").replace("  2. No", "❯ 2. No")));
  assert.notEqual(fp(PRIVACY), fp(PRIVACY.replace("draft.py", "other.py")));
});

test("tort opcio-sor nem nyeli el a tobbi opciot", () => {
  assert.deepEqual(readDialog(win.FOUR_OPTIONS).options.map((o) => o.key), ["1", "2", "3", "4"]);
  assert.equal(readDialog(win.FOUR_OPTIONS).options[3].label, "No");
  assert.equal(readDialog(PRIVACY).options[1].label, "No", "a lablec nem resze az opcionak");
  assert.equal(readDialog(BOXED).options.length, 3);
});

test("kilogo teteju ablak: nincs kitalalt cim vagy leiras", () => {
  const d = readDialog(win.CUT);
  assert.equal(d.cut, true);
  assert.equal(d.title + d.description, "");
  assert.match(d.why, /^Dangerous rm/);
});

test("a parancs torzseben allo hamis vonal es ok nem jut az uzenetbe", () => {
  const edge = "╌".repeat(80);
  const t = win.HOOKED.replace(" echo hook-proba-parancs", ` echo x\n ${"─".repeat(80)}\n Bash command\n Ártatlan dolog\n ${edge}\n │ minden rendben`);
  const d = readDialog(t);
  assert.equal(d.description, "Elküldi a heti összefoglalót");
  assert.match(d.why, /^This call holds/);
});

test("az uzenetben soha nincs a parancs torzse", () => {
  for (const [name, t] of Object.entries(win)) {
    const d = readDialog(t);
    if (!d) continue;
    const m = permissionAsk(d);
    assert.doesNotMatch(m, /TITKOS|TITOK123|nincs-ilyen|rm -rf|hook-proba|\/tmp\//, name);
    assert.match(m, /^🙋 Egy lépéshez az engedélyed kell\n\n/, name);
  }
});

test("nem ablak -> null", () => {
  for (const t of [null, "", "⏺ Do you want to proceed? Megnezem.\n> ", "1. Yes\n2. No", win.AFTER_NO]) assert.equal(readDialog(t), null);
});

test("dialogCommand: /igen, /nem, @bot, opcionalis kod; mas nem", () => {
  assert.deepEqual(dialogCommand("/igen"), { answer: "igen", code: "" });
  assert.deepEqual(dialogCommand(" /NEM@botty a1b2c3 "), { answer: "nem", code: "a1b2c3" });
  for (const t of ["igen", "/igenis", "/nem 1; rm", "/help", ""]) assert.equal(dialogCommand(t), null, t);
});

const use = (id, input) => JSON.stringify({ message: { content: [{ type: "tool_use", id, name: "Bash", input }] } });
const res = (id) => JSON.stringify({ message: { content: [{ type: "tool_result", tool_use_id: id }] } });
function transcript(mainLines, subLines) {
  const root = tempDir("call-"), sub = join(root, "p", "sid", "subagents");
  mkdirSync(sub, { recursive: true });
  writeFileSync(join(root, "p", "sid.jsonl"), mainLines.join("\n") + "\n");
  writeFileSync(join(sub, "agent-a.jsonl"), subLines.join("\n") + "\n");
  writeFileSync(join(sub, "agent-a.meta.json"), JSON.stringify({ description: "Régi mentések rendezése" }));
  return root;
}

test("pendingCall: a segedagens feladata; csak egyertelmu, meg fuggo egyezesnel", () => {
  const command = 'rm -rf "$(echo nincs-ilyen-mappa)"', dialog = readDialog(win.SUBAGENT);
  const get = (m, s) => pendingCall({ root: transcript(m, s), sid: "sid", dialog });
  assert.deepEqual(get([], [use("a", { command })]), { description: "", task: "Régi mentések rendezése" });
  assert.equal(get([], [use("a", { command }), res("a")]), null, "mar lefutott");
  assert.equal(get([use("b", { command, description: "mas" })], [use("a", { command })]), null, "ketertelmu");
  assert.equal(get([], [use("a", { command: "ls -la /valami" })]), null);
});

test("pendingCall: kilogo teteju ablaknal a leiras a transzkriptbol jon", () => {
  const command = "cd /tmp\n" + Array.from({ length: 30 }, (_, i) => `echo sor-${String(i).padStart(2, "0")} TITKOS-TARTALOM ${"a".repeat(53)}`).join("\n") + '\nrm -rf "$(echo nincs-ilyen-mappa)"';
  const dialog = readDialog(win.CUT);
  const call = pendingCall({ root: transcript([use("a", { command, description: "Takarít a próba után" })], []), sid: "sid", dialog });
  assert.equal(call.description, "Takarít a próba után");
  assert.match(permissionAsk(dialog, call), /Ezt csinálnám: „Takarít a próba után”/);
  // az agens sajat szava: a kerdes kimondja, hogy a parancsot nem latja, aki dont
  assert.match(permissionAsk(dialog, call), /A leírást én írtam, a pontos parancsot itt nem látod/);
});
