// lib/dialog-wire.mjs — engedelykero ablak: kerdes gombokkal, es a tulajdonos dontese Telegramrol.
//
//   watch.check()  a pending-retry ritmusaban: ha ugyanaz az ablak (ujjlenyomat) graceMs ota all, EGY kerdes
//                  megy ki; idokorlatos ablaknal azonnal (a Claude Code ket perc utan maga elutasitja).
//                  reAlertMs utan egy emlekezteto. Ha az ablak eltunt, a kerdes „lezarult”-ra valtozik.
//   A dontes harom uton johet: gomb, /igen | /nem [kod], vagy a kerdesre VALASZKENT irt igen/nem.
//                  Kulonallo „igen” nem szamit: az egy korabbi kerdesre is szolhat.
//   Csak az answerIds kuldojetol, es csak ha MOST is a megkerdezett ablak all: ekkor az opcio SZAMA megy ki,
//   Enter NELKUL (F-17). Minden mas esetben semmi nem megy a pane-be. Magatol a hid SOHA nem dont.
import { spawnSync } from "node:child_process";
import { capturePane } from "./pane-guard.mjs";
import { readDialog } from "./pane-dialog.mjs";
import { pendingCall } from "./pending-call.mjs";
import { readSessionId } from "./transcript.mjs";
import { buildTextLine } from "./lines.mjs";
import { createSay } from "./say.mjs";
import * as msg from "./messages.mjs";

const SETTLE_MS = 1500, REPRESS_MS = 60_000;
const STOPPED = /Interrupted · What should Claude do instead\?/; // a „No” utan a fo beszelgetes itt all meg
const REPLY = { igen: /^(?:igen|ok[eé]?|oké|mehet|engedem|persze)[.!]?$/i, nem: /^(?:nem|ne|most ne)[.!]?$/i };
const code = (d) => d.fingerprint.slice(0, 6);
const pick = (d, answer) => d.options.find((o) => (answer === "igen" ? /^Yes$/ : /^No\b/).test(o.label));

export function dialogCommand(text) {
  const m = String(text ?? "").trim().match(/^\/(igen|nem)(?:@\w+)?(?:\s+([0-9a-f]{6,12}))?$/i);
  return m ? { answer: m[1].toLowerCase(), code: (m[2] || "").toLowerCase() } : null;
}

export function createDialogs(CFG, { spawn = spawnSync, alert, log = () => {}, tg, deliver = () => {},
  now = Date.now, wait = (ms) => new Promise((r) => setTimeout(r, ms)), graceMs = 60_000 }) {
  const { say, edit, toast } = createSay({ tg, chatId: CFG.groupId, log });
  const owners = new Set((CFG.dialogAnswerIds || []).map(String));
  const read = () => readDialog(capturePane(CFG.session, spawn));
  let st = null; // {d, call, since, askedAt, reminded, answeredAt, ids}

  const buttons = (d) => ["igen", "nem"].filter((a) => pick(d, a))
    .map((a) => ({ text: msg.BUTTON[a], callback_data: `dlg:${d.fingerprint}:${a}` }));
  async function send(cur, text, opts) {
    const id = await say(text, { buttons: buttons(cur.d), ...opts });
    if (id) cur.ids.push(id);
    else await alert(msg.permissionPlain(text)); // gombok nelkul is eljusson
    if (cur.closed) close(cur, cur.closed); // kozben dolt el
  }
  function close(cur, state) {
    cur.closed = state;
    const [first, ...rest] = cur.ids.splice(0);
    if (first) edit(first, msg.permissionOutcome(state, cur.d, cur.call));
    for (const id of rest) edit(id, msg.permissionOutcome(state, cur.d, cur.call));
  }

  function check() {
    const d = read();
    if (st && st.d.fingerprint !== d?.fingerprint) {
      log(`engedélykérő ablak eltűnt (ablak ${code(st.d)})`);
      if (!st.closed && st.askedAt) close(st, "gone");
      st = null;
    }
    if (!d) return;
    if (!st) {
      const call = pendingCall({ root: CFG.transcriptRoot, sid: readSessionId(CFG.sessionIdFile || ""), dialog: d });
      st = { d, call, since: now(), askedAt: 0, reminded: false, answeredAt: 0, ids: [] };
    }
    if (st.answeredAt && now() - st.answeredAt < REPRESS_MS) return;
    if (!st.askedAt && (d.timedMs || now() - st.since >= graceMs)) {
      st.askedAt = now();
      log(`engedélykérő ablak riasztás: ablak ${code(d)} ok=${d.source || "-"}`);
      send(st, msg.permissionAsk(d, st.call)).catch((e) => log("engedélykérés hiba:", e.message));
    } else if (st.askedAt && !st.reminded && now() - st.askedAt >= CFG.dialogReAlertMs) {
      st.reminded = true;
      send(st, msg.permissionReminder(), { replyTo: st.ids[0] }).catch((e) => log("emlékeztető hiba:", e.message));
    }
  }

  // {ok, text}: a billentyu kiment ES az ablak tenyleg eltunt; kulonben a baratsagos indok.
  async function decide({ answer, want, who, fromId, chatId, messageId }) {
    const no = (why) => { log(`dialog-válasz elutasítva: from=${fromId} ${answer}: ${why}`); return { ok: false, text: msg.permissionRefusal[why] }; };
    if (!owners.has(String(fromId))) return no("owner");
    const d = read();
    if (!d) return no("gone");
    if (!want) return no("early");
    if (!d.fingerprint.startsWith(want)) return no("other");
    const o = pick(d, answer);
    if (!o) return no("option");
    const cur = st?.d.fingerprint === d.fingerprint ? st : { d, call: null, ids: [] };
    // Dupla nyomas: a masodik szam mar a KOVETKEZO ablakba vagy a promptba menne.
    if (cur.answeredAt && now() - cur.answeredAt < REPRESS_MS) return no("gone");
    cur.answeredAt = now();
    const r = spawn("tmux", ["send-keys", "-t", CFG.session, "-l", "--", o.key], { encoding: "utf8" });
    if (!r || r.status !== 0) { cur.answeredAt = 0; return no("failed"); }
    log(`dialog-válasz: from=${fromId} ablak=${code(d)} billentyű=${o.key} (${o.label}) ok=${d.source || "-"}`);
    await wait(SETTLE_MS);
    if (read()?.fingerprint === d.fingerprint) { cur.answeredAt = 0; return no("failed"); }
    close(cur, answer);
    if (answer === "nem" && STOPPED.test((capturePane(CFG.session, spawn) || "").split("\n").filter((l) => l.trim()).slice(-8).join("\n"))) {
      deliver(buildTextLine({ who, fromId, chatId, messageId, text: msg.declinedLine }));
    }
    return { ok: true, text: msg.permissionOutcome(answer, d, cur.call).split("\n", 1)[0] };
  }

  // Szoveges ut (handlers.mjs onHelp): "dialog", ha a mienk; kulonben false.
  function answer({ text, chatId, messageId, fromId, who = String(fromId), replyTo }) {
    const reply = replyTo != null && st?.ids.includes(replyTo)
      ? Object.keys(REPLY).find((a) => REPLY[a].test(String(text).trim())) : null;
    const cmd = dialogCommand(text) || (reply ? { answer: reply, code: "" } : null);
    if (!cmd) return false;
    const want = cmd.code || (st?.askedAt ? st.d.fingerprint : "");
    decide({ answer: cmd.answer, want, who, fromId, chatId, messageId })
      .then((r) => say(r.text, { chat: chatId, replyTo: messageId }))
      .catch((e) => log("dialog-válasz hiba:", e.message));
    return "dialog";
  }
  // Gomb. Mas callback_data nem a mienk.
  async function press(q) {
    const m = /^dlg:([0-9a-f]{12}):(igen|nem)$/.exec(q?.data || "");
    const chatId = String(q?.message?.chat?.id);
    if (!m || chatId !== String(CFG.groupId)) return;
    const r = await decide({ answer: m[2], want: m[1], fromId: q.from?.id, chatId, messageId: q.message.message_id,
      who: q.from?.first_name || String(q.from?.id) });
    await toast(q.id, r.text);
    // Ujrainditas utan a regi uzenetrol nem tudunk: a gomb viszont elhozza az azonositojat.
    if (!r.ok && r.text === msg.permissionRefusal.gone && !st) await edit(q.message.message_id, r.text);
  }
  return { check, answer, press: (q) => press(q).catch((e) => log("gomb hiba:", e.message)),
    asked: () => (st?.askedAt ? st.d.fingerprint : null) };
}
