// lib/events-view.mjs — az esemenynaplo (events-*.jsonl) szurt nezete (12-17).
//   node delivery.mjs --events [--chat <id>] [--since <ISO-ido>] [--day YYYY-MM-DD] [--json]
// Miert: egy kiado agens a 👍-t (emberi jovahagyast) az esemenynaplobol igazolja, de a nyers
// naplo a teljes uzenetszoveget tartalmazza, ezert a titok-kapu nem engedi olvasni. Ez a nezet
// CSAK azonositokat ad: update_id, fajta, chat, message_id, felado id + keresztnev, reakcio-emoji,
// reply_to, idopont. Uzenetszoveg, media, gomb-adat, token SOHA nem kerul ki: a sor mezorol mezore
// epul fel, nem a nyers objektum szurese.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const iso = (s) => (Number.isSafeInteger(s) && Math.abs(s) < 1e11 ? new Date(s * 1000).toISOString() : null);
// Minden kiirt mezo vagy szam, vagy rogzitett szo, vagy emoji: a naplo barmely szoveges mezoje
// (egy hamisitott sor update_id-je is) csak ugy jut ki, ha annak latszik (Codex-review 12-17).
const id = (v) => (Number.isSafeInteger(v) ? String(v) : typeof v === "string" && /^-?\d{1,20}$/.test(v) ? v : null);
// A nev is felhasznaloi szoveg: csak a user keresztneve, rovid, vezerlo- es formazo jelek nelkul.
const name = (v) => (typeof v === "string" ? v.replace(/[\p{C}`]/gu, "").slice(0, 40) : null);
const EMOJI = /^\p{Extended_Pictographic}[\p{Emoji}\p{Emoji_Modifier}\u200d\ufe0f]*$/u;
const emojis = (list) => (Array.isArray(list) ? list : [])
  .map((x) => (x?.type === "emoji" && typeof x.emoji === "string" && x.emoji.length <= 8 && EMOJI.test(x.emoji)
    ? x.emoji : "(egyeb)"));
const KINDS = { message: "message", edited_message: "edited", channel_post: "post", edited_channel_post: "post" };
const OTHER = { callback_query: "callback", message_reaction_count: "reaction_count", my_chat_member: "member",
  chat_member: "member", poll: "poll", poll_answer: "poll_answer" };

export function viewOf(upd) {
  const out = { update_id: id(upd?.update_id) };
  const r = upd?.message_reaction;
  if (r) {
    return { ...out, kind: "reaction", chat_id: id(r.chat?.id), message_id: id(r.message_id),
      from_id: id(r.user?.id ?? r.actor_chat?.id), from_name: name(r.user?.first_name),
      reaction: emojis(r.new_reaction), old_reaction: emojis(r.old_reaction), reply_to: null, date: iso(r.date) };
  }
  const k = Object.keys(KINDS).find((x) => upd?.[x]);
  if (k) {
    const m = upd[k];
    return { ...out, kind: KINDS[k], chat_id: id(m.chat?.id), message_id: id(m.message_id),
      from_id: id(m.from?.id ?? m.sender_chat?.id), from_name: name(m.from?.first_name),
      reaction: [], old_reaction: [], reply_to: id(m.reply_to_message?.message_id), date: iso(m.date) };
  }
  const other = Object.keys(upd || {}).find((x) => OTHER[x]);
  return { ...out, kind: OTHER[other] || "other", chat_id: null, message_id: null, from_id: null, from_name: null,
    reaction: [], old_reaction: [], reply_to: null, date: null };
}

// A napok fajljai a `since` napjatol (vagy csak a `day`), sorrendben; a csonka sor kimarad.
export function readEvents(dir, { day, since, chat } = {}) {
  const from = since ? new Date(since).toISOString().slice(0, 10) : day;
  let names = [];
  try {
    names = readdirSync(dir).filter((f) => /^events-\d{4}-\d{2}-\d{2}\.jsonl$/.test(f)).sort();
  } catch {
    return [];
  }
  const sinceMs = since ? Date.parse(since) : null;
  const out = [];
  for (const f of names.filter((n) => (since ? n.slice(7, 17) >= from : n.slice(7, 17) === from))) {
    for (const line of readFileSync(join(dir, f), "utf8").split("\n")) {
      if (!line.trim()) continue;
      let v;
      try { v = viewOf(JSON.parse(line)); } catch { continue; }
      if (chat && v.chat_id !== String(chat)) continue;
      if (sinceMs !== null && !(v.date && Date.parse(v.date) >= sinceMs)) continue;
      out.push(v);
    }
  }
  return out;
}

export function line(v) {
  const who = v.from_id ? `${v.from_id}${v.from_name ? ` (${v.from_name})` : ""}` : "-";
  const re = v.reaction.length ? ` reakcio=${v.reaction.join("")}` : "";
  return `${v.date ?? "-"} update=${v.update_id ?? "-"} ${v.kind} chat=${v.chat_id ?? "-"} msg=${v.message_id ?? "-"}`
    + ` from=${who}${re}${v.reply_to ? ` reply_to=${v.reply_to}` : ""}`;
}
