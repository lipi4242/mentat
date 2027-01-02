// lib/origin.mjs — kitől származik egy bejövő Telegram-üzenet szövege, és ismerjük-e a küldőt.
//
// Két külön kérdés: (1) a sor küldője írta-e a szöveget, vagy csak továbbította / egy bot tette bele;
// (2) olyan-e a frissítés feladója, akinek a tartalmát naplózni szabad (lib/inbox.mjs).

// "továbbított" | "boton át" | "" — a küldő SAJÁT korábbi üzenetének továbbítása nem idegen anyag.
export function foreignOrigin(msg) {
  const o = msg?.forward_origin;
  const own = (o?.type === "user" ? o.sender_user?.id : msg?.forward_from?.id);
  if (o || msg?.forward_from || msg?.forward_from_chat || msg?.forward_sender_name || msg?.forward_date) {
    return own != null && own === msg.from?.id ? "" : "továbbított";
  }
  return msg?.via_bot ? "boton át" : "";
}

// Az engedélyezett küldőké és a saját csoporté teljes egészében a naplóba kerül (visszajátszás,
// jóváhagyó webhook); minden más frissítésből csak azonosító marad.
export function createKnown({ allowDecision, groupId }) {
  return function known(upd) {
    const cb = upd?.callback_query;
    const m = upd?.message || upd?.edited_message || upd?.message_reaction || cb?.message;
    if (!m) return false;
    const from = cb ? cb.from : m.from || m.user;
    return String(m.chat?.id) === String(groupId)
      || allowDecision({ chatId: m.chat?.id, fromId: from?.id, isBot: from?.is_bot === true, chatType: m.chat?.type });
  };
}
