// Engedelykero ablak: a kerdes, a gombok, a dontes utja, es minden, amikor SEMMI nem mehet a pane-be.
import test from "node:test";
import assert from "node:assert/strict";
import { readDialog } from "../lib/pane-dialog.mjs";
import { PRIVACY, BOXED, setup } from "./fixtures/pane-dialog.mjs";
import * as win from "./fixtures/dialog-windows.mjs";

const fp = (t) => readDialog(t).fingerprint;
const key = (k) => [["send-keys", "-t", "s", "-l", "--", k]];

test("turelmi ido utan EGY kerdes ket gombbal, egy emlekezteto; magatol semmit nem nyom", async () => {
  const s = setup(win.SUBAGENT);
  await s.tick(0);
  assert.equal(s.t.sent.length, 0, "pillanatnyi ablakrol nem szol");
  await s.tick(60_000);
  const [q] = s.t.of("sendMessage");
  assert.deepEqual(q.reply_markup.inline_keyboard[0].map((b) => b.text), ["✅ Engedem", "✋ Most ne"]);
  assert.ok(q.reply_markup.inline_keyboard[0].every((b) => Buffer.byteLength(b.callback_data) <= 64));
  assert.deepEqual(q.entities, [{ type: "bold", offset: 0, length: q.text.split("\n")[0].length }]);
  await s.tick(600_000);
  assert.equal(s.t.of("sendMessage")[1].reply_to_message_id, 101);
  await s.tick(3_600_000);
  assert.equal(s.t.of("sendMessage").length, 2);
  assert.deepEqual(s.tmux.keys, []);
});

test("idokorlatos ablaknal azonnal kerdez, es kimondja a hataridot", async () => {
  const s = setup(win.DESCRIBED);
  await s.tick(0);
  assert.match(s.t.sent[0].text, /Két percen belül/);
});

test("Engedem: az 1-es megy ki Enter nelkul, a kerdes az eredmenyre valtozik, gomb nem marad", async () => {
  const s = setup(win.SUBAGENT);
  await s.tick(0); await s.tick(60_000);
  await s.press(`dlg:${fp(win.SUBAGENT)}:igen`);
  assert.deepEqual(s.tmux.keys, key("1"));
  const [e] = s.t.of("editMessageText");
  assert.equal(e.message_id, 101);
  assert.match(e.text, /^✅ Megvan az engedély/);
  assert.equal(e.reply_markup, undefined);
  assert.match(s.t.of("answerCallbackQuery")[0].text, /Megvan az engedély/);
  assert.ok(s.logs.some((l) => /from=42/.test(l) && /billentyű=1/.test(l)));
  await s.tick(1000);
  assert.equal(s.t.of("editMessageText").length, 1, "az eltunt ablak nem irja felul az eredmenyt");
});

test("Most ne: ha a fo beszelgetes megallt, az agens megtudja, hogy a tobbit folytassa", async () => {
  const s = setup(win.DESCRIBED, { after: win.AFTER_NO });
  await s.tick(0);
  await s.press(`dlg:${fp(win.DESCRIBED)}:nem`);
  assert.deepEqual(s.tmux.keys, key("2"));
  assert.equal(s.delivered.length, 1);
  assert.match(s.delivered[0], /^\[Telegram inbound \| K id=42 \| chat=-1 \| msg=101\]: Most ne\. .*folytasd/);
  const sub = setup(win.SUBAGENT);
  await sub.tick(0); await sub.tick(60_000);
  await sub.press(`dlg:${fp(win.SUBAGENT)}:nem`);
  assert.deepEqual(sub.delivered, [], "a segedagens magatol folytatja");
});

test("dupla nyomas: a masodik szam nem mehet ki (a kovetkezo ablakba menne)", async () => {
  const s = setup(win.SUBAGENT);
  await s.tick(0); await s.tick(60_000);
  const b = `dlg:${fp(win.SUBAGENT)}:igen`;
  await Promise.all([s.press(b), s.press(b)]);
  assert.equal(s.tmux.keys.length, 1);
});

test("beragadt ablak: nem allitja, hogy sikerult, es ujra lehet nyomni", async () => {
  const s = setup(win.SUBAGENT, { after: null });
  await s.tick(0); await s.tick(60_000);
  await s.press(`dlg:${fp(win.SUBAGENT)}:igen`);
  assert.equal(s.t.of("editMessageText").length, 0);
  assert.match(s.t.of("answerCallbackQuery")[0].text, /Nem ment át/);
  await s.press(`dlg:${fp(win.SUBAGENT)}:igen`);
  assert.equal(s.tmux.keys.length, 2);
});

test("semmi nem megy ki: idegen kuldo, idegen chat, mas ablak, eltunt ablak, nem a mi gombunk", async () => {
  const s = setup(win.SUBAGENT);
  await s.tick(0); await s.tick(60_000);
  const b = `dlg:${fp(win.SUBAGENT)}:igen`;
  await s.press(b, 99);
  await s.press(b, 42, -5);
  await s.press("mas:adat");
  await s.press(`dlg:${fp(win.HOOKED)}:igen`);
  s.tmux.state.pane = win.HOOKED;
  await s.press(b);
  s.tmux.state.pane = "kesz.\n> ";
  await s.press(b);
  assert.deepEqual(s.tmux.keys, []);
});

test("eltunt ablak: a kerdes lezarult, uj uzenet nelkul", async () => {
  const s = setup(win.SUBAGENT);
  await s.tick(0); await s.tick(60_000);
  s.tmux.state.pane = "kesz.\n> ";
  await s.tick(30_000);
  assert.match(s.t.of("editMessageText")[0].text, /lezárult/);
  assert.equal(s.t.of("sendMessage").length, 1);
});

test("szoveges ut: /igen, /nem, es a kerdesre valaszkent irt igen; kulonallo igen nem dont", async () => {
  const a = setup(PRIVACY);
  assert.equal(await a.answer({ text: "/igen" }), "dialog");
  assert.deepEqual(a.tmux.keys, [], "meg nem kerdezett");
  await a.tick(0); await a.tick(60_000);
  assert.equal(await a.answer({ text: "igen" }), false);
  assert.equal(await a.answer({ text: "igen", replyTo: 55 }), false);
  assert.equal(await a.answer({ text: "igen", replyTo: 101 + 1 }), "dialog", "a 101-es az elozo elutasitas valasza");
  assert.deepEqual(a.tmux.keys, key("1"));
  const b = setup(BOXED);
  await b.tick(0); await b.tick(60_000);
  await b.answer({ text: `/nem ${fp(BOXED).slice(0, 6)}` });
  assert.deepEqual(b.tmux.keys, key("3"));
});

test("ha a gombos uzenet nem megy ki, sima szovegkent megy, a parancsokkal", async () => {
  const s = setup(win.SUBAGENT, { fail: true });
  await s.tick(0); await s.tick(60_000);
  assert.match(s.alerts[0], /engedélyed kell[\s\S]*\/igen vagy \/nem/);
});
