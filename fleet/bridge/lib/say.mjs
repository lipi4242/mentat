// lib/say.mjs — a hid sajat uzenetei: kuldes es ugyanannak az uzenetnek a kesobbi atirasa.
// Az elso sor felkover (entity, nem HTML: egy furcsa karakter sem tudja megakasztani a kuldest).
const boldHead = (text) => {
  const head = text.split("\n", 1)[0];
  return head.length < text.length ? { entities: [{ type: "bold", offset: 0, length: head.length }] } : {};
};

export function createSay({ tg, chatId, log = () => {} }) {
  const call = async (method, body) => {
    try {
      const r = await tg(method, body);
      if (r?.body?.ok) return r.body;
      log(`${method}: nem ment ki (${r?.body?.description ?? "ismeretlen válasz"})`);
    } catch (e) { log(`${method}: nem ment ki (${e.message})`); }
    return null;
  };
  return {
    // Az uzenet azonositoja, vagy null (nem ment ki).
    say: async (text, { buttons, replyTo, chat = chatId } = {}) => {
      const r = await call("sendMessage", { chat_id: chat, text, ...boldHead(text),
        ...(buttons ? { reply_markup: { inline_keyboard: [buttons] } } : {}),
        ...(replyTo ? { reply_to_message_id: replyTo, allow_sending_without_reply: true } : {}) });
      return r ? r.result?.message_id ?? 0 : null;
    },
    // Gombok nelkul irja at: a lezart kerdesre mar nem lehet nyomni.
    edit: (id, text, { chat = chatId } = {}) =>
      call("editMessageText", { chat_id: chat, message_id: id, text, ...boldHead(text) }),
    toast: (id, text) => call("answerCallbackQuery", { callback_query_id: id, text }),
  };
}
