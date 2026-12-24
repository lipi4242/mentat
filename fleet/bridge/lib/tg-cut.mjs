// lib/tg-cut.mjs — a Telegram által levágott bejövő üzenet felismerése és jelzése.
//
// A 4096 karakternél hosszabb üzenetet a Telegram szervere a botnak levágva adja
// át: a szöveg pontosan 4096 karakter, a végén dőlt " [long message cut off]"
// jellel (12-16, TG 2326; mentat-dev #312). A teljes szöveg a Bot API-ból nem
// érhető el: nincs getMessage, és a forwardMessage is a levágott szöveget adja
// (élőben mérve, 12-16). Ezért a híd két dolgot tesz:
//   1. a pane-sorban jelzi, hogy a vége hiányzik (az ágens ne a csonkán dolgozzon);
//   2. azonnal visszaír a küldőnek, hol ért véget, hogy a folytatást elküldhesse.
import { cutNotice } from "./messages.mjs";

const MARK = " [long message cut off]";
const TAIL = 60;

// Pure: levágott-e, és ha igen, a jel nélküli szöveg vége. A jelet egy dőlt
// entitás fedi le pontosan a szöveg végéig — a felhasználó által begépelt
// ugyanilyen szöveg (entitás nélkül) nem számít levágásnak.
export function telegramCut(msg) {
  const text = msg?.text;
  if (typeof text !== "string" || !text.endsWith(MARK)) return null;
  const start = text.length - MARK.length;
  const marked = (msg.entities || []).some((e) => e?.type === "italic"
    && e.offset <= start && e.offset + e.length === text.length);
  if (!marked) return null;
  const kept = text.slice(0, start);
  return { kept, tail: kept.slice(-TAIL).trimStart() };
}

// A küldőnek szóló azonnali válasz; sosem dob (a fő folyamot nem állíthatja meg).
export function createCutNotice({ tg, log = () => {} }) {
  return ({ chatId, messageId, tail }) => {
    log(`levágott bejövő üzenet: chat=${chatId} msg=${messageId} — folytatást kérek`);
    Promise.resolve()
      .then(() => tg("sendMessage", { chat_id: chatId, text: cutNotice(tail), reply_to_message_id: messageId }))
      .catch((e) => log(`levágás-jelzés nem ment ki: ${e?.message ?? e}`));
  };
}
