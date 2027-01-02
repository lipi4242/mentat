// lib/event-log.mjs — mi kerul az esemeny-naploba, es ki olvashatja a konyvtarat.
// A tartos iras maga a lib/inbox.mjs appendEvent-je (dob, ha nem sikerult).
import { chmodSync, mkdirSync } from "node:fs";
import { appendEvent } from "./inbox.mjs";
import { createKnown } from "./origin.mjs";

// Uzeneteket tarol: amit a hid ir (naplo, sor, media), azt csak a tulajdonosa olvassa. A regi,
// lazabb konyvtarat is szukiti.
export function openInbox(dir) {
  process.umask(0o077);
  mkdirSync(dir, { recursive: true, mode: 0o700 });
  try { chmodSync(dir, 0o700); } catch { /* jogok nelkuli fajlrendszer */ }
}

// Ismeretlen kuldo: a botnak barki irhat, ezert tole se szoveg, se nev nem kerul lemezre, es naponta
// legfeljebb `max` sor.
export function createEventLog({ inboxDir, healthFile, allowDecision, groupId, max = 1000 }) {
  const known = createKnown({ allowDecision, groupId });
  let day = "", strangers = 0;
  return function record(upd) {
    if (known(upd)) return appendEvent(inboxDir, healthFile, upd);
    const today = new Date().toISOString().slice(0, 10);
    if (today !== day) { day = today; strangers = 0; }
    if (++strangers > max) return;
    const m = upd?.message || upd?.edited_message || upd?.message_reaction || upd?.callback_query || {};
    const num = (v) => (Number.isSafeInteger(v) ? v : null);
    appendEvent(inboxDir, healthFile, { update_id: num(upd?.update_id), not_allowed: true,
      chat_id: num(m.chat?.id ?? m.message?.chat?.id), from_id: num((m.from || m.user)?.id), date: num(m.date) });
  };
}
