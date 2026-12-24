// mentat-dev #312: a Telegram a 4096 feletti bejövő üzenetet levágva adja a botnak,
// dőlt " [long message cut off]" jellel. A híd ezt jelzi a pane-ben, és azonnal
// visszaír a küldőnek, hol ért véget.
import test from "node:test";
import assert from "node:assert/strict";
import { createHandlers } from "../lib/handlers.mjs";
import { telegramCut, createCutNotice } from "../lib/tg-cut.mjs";

const MARK = " [long message cut off]";
const body = "a".repeat(4000) + " … a lista utolsó sora is";
const cutText = (body + MARK).slice(-4096);
const cutMsg = (o = {}) => ({ message_id: 2326, date: 1, chat: { id: 1, type: "private" },
  from: { id: 1, first_name: "K" }, text: cutText,
  entities: [{ type: "italic", offset: cutText.length - MARK.length, length: MARK.length }], ...o });

function harness() {
  const delivered = [], cuts = [];
  const h = createHandlers({ groupId: "-100", allowIds: ["1"], requireMention: false, maxFileBytes: 1e6,
    bot: () => ({ username: "b", id: 9 }), deliver: (l) => delivered.push(l), enqueueMedia: () => {},
    logInbound: () => {}, onCut: (c) => cuts.push(c) });
  return { h, delivered, cuts };
}

test("telegramCut: a dőlt jellel záruló szöveg levágott; a jel nélküli rész és a vége", () => {
  const c = telegramCut(cutMsg());
  assert.ok(c);
  assert.ok(!c.kept.includes("long message cut off"));
  assert.ok(c.tail.endsWith("a lista utolsó sora is"));
  assert.ok(c.tail.length <= 60);
});

test("telegramCut: entitás nélkül begépelt ugyanilyen szöveg NEM levágás", () => {
  assert.equal(telegramCut(cutMsg({ entities: [] })), null);
  assert.equal(telegramCut({ text: "rövid" }), null);
  assert.equal(telegramCut({ caption: "x" + MARK }), null);
});

test("levágott üzenet: a pane-sor jelzi, a jel nincs benne, és egyszer kérjük a folytatást", () => {
  const { h, delivered, cuts } = harness();
  h.handleMessage(cutMsg());
  assert.equal(delivered.length, 1);
  assert.match(delivered[0], /\| levágva\]/);
  assert.match(delivered[0], /LEVÁGVA: a Telegram/);
  assert.ok(!delivered[0].includes("long message cut off"));
  assert.deepEqual(cuts.map((c) => [c.chatId, c.messageId]), [["1", 2326]]);
});

test("szerkesztett levágott üzenet: jelzés a sorban, de nem kérünk újra folytatást", () => {
  const { h, delivered, cuts } = harness();
  h.handleMessage(cutMsg(), { edited: true });
  assert.match(delivered[0], /\| levágva/);
  assert.equal(cuts.length, 0);
});

test("normál üzenet: nincs jelzés, nincs válasz", () => {
  const { h, delivered, cuts } = harness();
  h.handleMessage(cutMsg({ text: "szia", entities: [] }));
  assert.ok(!delivered[0].includes("levágva"));
  assert.equal(cuts.length, 0);
});

test("createCutNotice: válasz a küldőnek reply-ként, a hiba nem dob", async () => {
  const calls = [], logs = [];
  createCutNotice({ tg: async (m, p) => { calls.push([m, p]); }, log: (l) => logs.push(l) })({ chatId: "1", messageId: 2326, tail: "utolsó sora is" });
  createCutNotice({ tg: async () => { throw new Error("hálózat"); }, log: (l) => logs.push(l) })({ chatId: "1", messageId: 5, tail: "x" });
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(calls[0][0], "sendMessage");
  assert.equal(calls[0][1].reply_to_message_id, 2326);
  assert.match(calls[0][1].text, /utolsó sora is/);
  assert.ok(logs.some((l) => l.includes("nem ment ki")));
});
