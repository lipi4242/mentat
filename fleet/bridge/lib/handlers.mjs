// lib/handlers.mjs — egy Telegram-update feldolgozasa: kapu (allowlist,
// mention), kezbesites (szoveg/reakcio: deliver; media: tartos sor), majd a
// bejovo kezbesitesi sor (logInbound) — CSAK sikeres kezbesites/enqueue utan.
// Reply es reakcio eseten egy jelolt a webhook-celoknak (onApprovalCandidate);
// hogy melyik cel kapja, a lib/webhook-match.mjs donti el.
import { sanitize } from "./sanitize.mjs";
import { isMentioned } from "./gating.mjs";
import { pickMedia, attachmentKind } from "./media.mjs";
import { buildTextLine, buildReactionLine } from "./lines.mjs";
import { telegramCut } from "./tg-cut.mjs";
import { foreignOrigin } from "./origin.mjs";

function reactionEmojis(arr) {
  if (!Array.isArray(arr)) return [];
  return arr.map((r) => (r?.type === "emoji" ? r.emoji
    : r?.type === "custom_emoji" ? "[custom_emoji]"
      : r?.type === "paid" ? "⭐" : "[?]"));
}

// bot(): { username, id } — a getMe utan ismert, ezert fuggveny.
export function createHandlers({
  groupId, allowIds, requireMention, maxFileBytes, bot, guestGroups = new Map(),
  deliver, enqueueMedia, logInbound, log = () => {}, onApprovalCandidate = () => {}, onHelp = () => false, onCut = () => {},
}) {
  const allowedChats = new Set([String(groupId)]);
  const allowedUsers = new Set(allowIds.map(String));

  // FL-01: a KULDO mindig az allowlistrol kell legyen — csoportban is.
  // Regen a sajat csoport chat-id-je onmagaban eleg volt, igy barmely csoporttag
  // (akit a bot nem ismer) az agensen at shellt ert el. Most:
  //   - a sajat csoportbol: engedelyezett chat ES engedelyezett kuldo;
  //   - mashonnan csak DM (chat.type private ES chat.id == from.id) az allowlistrol —
  //     egy allowlistos user egy IDEGEN csoportban sem nyit kaput.
  // Bot-uzenet SOHA.
  function allowDecision({ chatId, fromId, isBot, chatType }) {
    if (isBot || fromId == null || fromId === "" || String(fromId) === "undefined") return false;
    const chat = String(chatId), from = String(fromId);
    const isGroup = chatType === "group" || chatType === "supergroup";
    if (!allowedUsers.has(from)) return isGuest({ chat, from, isGroup });
    return allowedChats.has(chat) || (isGroup && guestGroups.has(chat))
      || (chatType === "private" && chat === from);
  }
  // Vendeg (TELEGRAM_GUEST_GROUPS): csak a hozza rendelt CSOPORTBAN — a chat-tipus
  // is szamit, igy egy hamis/privat chat azonos id-vel sem nyit kaput.
  function isGuest({ chat, from, isGroup }) {
    return isGroup && chat !== from && (guestGroups.get(chat)?.has(from) ?? false);
  }
  const guestLabel = (who, chatId, fromId, chatType) =>
    !allowedUsers.has(String(fromId)) && isGuest({ chat: String(chatId), from: String(fromId),
      isGroup: chatType === "group" || chatType === "supergroup" }) ? `${who} (guest)` : who;
  // A jovahagyo webhook (3.1) jeloltje a sajat csoport NEM allowlistes tagja is
  // lehet: a jogosultsagot a szerver donti el (tg_from_id), es ez az ut a pane-t
  // NEM eri el. Csak a jelolt-kepzeshez — kezbesitesre SOHA.
  const ownGroupNonBot = ({ chatId, isBot }) => !isBot && allowedChats.has(String(chatId));

  const rawText = (msg) => {
    const kind = msg.text || msg.caption ? null : attachmentKind(msg);
    return msg.text ?? msg.caption ?? (kind
      ? `[${kind} csatolmány érkezett — ezt a híd nem tudja átadni, csak szöveget, képet és hangot]`
      : "[non-text message]");
  };
  const approvalBody = (msg, chatId, fromId, replyTo, raw = rawText(msg)) => ({
    event_id: `${chatId}:${msg.message_id}`, tg_from_id: fromId, tg_chat_id: chatId,
    tg_message_id: msg.message_id, tg_reply_to: replyTo, tg_date: msg.date, text: raw });
  const approvalCtx = (msg) => ({ kind: "message", replyToFromId: msg.reply_to_message?.from?.id, botId: bot().id,
    replyToText: msg.reply_to_message?.text ?? msg.reply_to_message?.caption ?? "" });

  function handleMessage(msg, { edited = false, updateId } = {}) {
    if (!msg) return;
    const chatId = String(msg.chat?.id);
    const fromId = String(msg.from?.id);
    const isBot = msg.from?.is_bot === true;
    const pane = allowDecision({ chatId, fromId: msg.from?.id, isBot, chatType: msg.chat?.type });
    if (!pane && !ownGroupNonBot({ chatId, isBot })) {
      if (!isBot) log(`drop: chat=${chatId} from=${fromId} (not allowed)`);
      return;
    }
    // Kozos csoportban csak @botnev-es uzenet vagy a bot uzenetere adott reply
    // jut be (BRIDGE_REQUIRE_MENTION=false: dedikalt csoport, minden bemegy).
    const isGroupChat = msg.chat?.type === "group" || msg.chat?.type === "supergroup";
    // Vendeg-csoport (TELEGRAM_GUEST_GROUPS) beszelgetos csoport: nincs mention-kapu,
    // minden uzenet bemegy, es az agens donti el, neki szol-e (mint egy dedikalt csoport).
    if (requireMention && isGroupChat && !guestGroups.has(chatId)) {
      const text = msg.text ?? msg.caption ?? "";
      const entities = msg.text != null ? msg.entities : msg.caption_entities;
      const mentioned = isMentioned(text, entities, bot().username);
      const replyToBot = msg.reply_to_message && String(msg.reply_to_message.from?.id) === String(bot().id);
      if (!mentioned && !replyToBot) return;
    }
    const replyTo = msg.reply_to_message?.message_id;
    if (!pane) {
      // Sajat csoport, nem allowlistes kuldo: legfeljebb webhook-jelolt, a pane-be,
      // a media-sorba es a bejovo naploba SEMMI.
      log(`drop: chat=${chatId} from=${fromId} (sender not on allowlist; pane closed)`);
      if (!edited && replyTo != null) {
        const k = onApprovalCandidate(approvalBody(msg, chatId, fromId, replyTo), approvalCtx(msg));
        if (typeof k === "function") k();
      }
      return;
    }
    const who = guestLabel(msg.from?.first_name || msg.from?.username || fromId, chatId, fromId, msg.chat?.type);
    // Szerkesztett uzenetnel a mediat NEM toltjuk le ujra — szovegkent megy at.
    const media = edited ? null : pickMedia(msg, maxFileBytes);
    if (media) {
      enqueueMedia({ msg, media, updateId }); // SZINKRON fajlba — az offset mar lephet
      // A naplosorba fajl-ut nem kerul, csak a teny es a felirat.
      logInbound({ chat_id: chatId, msg_id: msg.message_id, kind: "media", from: sanitize(who),
        from_id: fromId, reply_to: replyTo, text: `${msg.caption ? sanitize(msg.caption) : ""} [media]` });
      return;
    }
    const cut = telegramCut(msg), foreign = foreignOrigin(msg); // a Telegram 4096-nál levágta (lib/tg-cut.mjs)
    const raw = cut ? cut.kept : rawText(msg);
    const text = sanitize(raw);
    if (!text) return;
    const line = () => buildTextLine({ who, fromId, chatId, messageId: msg.message_id, replyTo, text: raw, edited, updateId, cut: !!cut, foreign });
    const cmd = !edited && !foreign && onHelp({ text, chatId, messageId: msg.message_id, fromId, who, replyTo, fallback: () => deliver(line()) });
    // /help, sugo (lib/help.mjs) vagy /igen /nem (lib/dialog-wire.mjs, kind "dialog"): a pane-be nem megy
    if (cmd) return logInbound({ chat_id: chatId, msg_id: msg.message_id, kind: typeof cmd === "string" ? cmd : "help", from: sanitize(who), from_id: fromId, reply_to: replyTo, text });
    // Jovahagyo webhook (3.1): minden nem szerkesztett reply, ami a kapun atjutott; a jogosultsagot a szerver donti el. A tartos sor-iras a deliver ELOTT, DOBHAT
    // (ekkor semmi nem injektalodott, az offset nem lep); a visszaadott fuggveny a kuldes — a deliver UTAN.
    let kick = null;
    if (!edited && replyTo != null) {
      kick = onApprovalCandidate(approvalBody(msg, chatId, fromId, replyTo, raw), approvalCtx(msg));
    }
    // A NYERS szoveg megy a sorepitonek: o vag 6000-nel, CSONKA-jellel.
    deliver(line());
    if (cut && !edited) onCut({ chatId, messageId: msg.message_id, tail: sanitize(cut.tail) });
    if (typeof kick === "function") kick();
    logInbound({ chat_id: chatId, msg_id: msg.message_id, kind: edited ? "edited" : "message",
      from: sanitize(who), from_id: fromId, reply_to: replyTo, text });
  }

  function handleReaction(mr) {
    if (!mr) return;
    const chatId = String(mr.chat?.id);
    const fromId = String(mr.user?.id ?? "");
    const isBot = mr.user?.is_bot === true;
    const pane = allowDecision({ chatId, fromId: mr.user?.id, isBot, chatType: mr.chat?.type });
    if (!pane && !ownGroupNonBot({ chatId, isBot })) return;
    const oldE = reactionEmojis(mr.old_reaction);
    const added = reactionEmojis(mr.new_reaction).filter((e) => !oldE.includes(e));
    if (!added.length) return;
    const who = guestLabel(mr.user?.first_name || mr.user?.username || fromId || "valaki", chatId, fromId, mr.chat?.type);
    // Reakcio-jelolt (a `reaction`-illesztesu celoknak): sajat message_id nincs,
    // a reagalt uzenet a horgony celja — tg_message_id = tg_reply_to. Mint a
    // reply-nal: a tartos iras a deliver ELOTT (dobhat), a kuldes UTANA.
    const kick = onApprovalCandidate({ event_id: `${chatId}:${mr.message_id}:r${fromId}:${mr.date}`,
      tg_from_id: fromId, tg_chat_id: chatId, tg_message_id: mr.message_id, tg_reply_to: mr.message_id,
      tg_date: mr.date, text: added.join(" ") }, { kind: "reaction" });
    if (!pane) { // sajat csoport, nem allowlistes reagalo: csak webhook-jelolt
      log(`drop: chat=${chatId} from=${fromId} reaction (sender not on allowlist; pane closed)`);
      if (typeof kick === "function") kick();
      return;
    }
    deliver(buildReactionLine({ who, fromId, chatId, messageId: mr.message_id, added }));
    if (typeof kick === "function") kick();
    logInbound({ chat_id: chatId, msg_id: null, target_msg_id: mr.message_id, kind: "reaction",
      from: sanitize(who), from_id: fromId, text: sanitize(added.join(" ")) });
  }

  return { allowDecision, handleMessage, handleReaction };
}
