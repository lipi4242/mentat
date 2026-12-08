// Vendeg-csoport (TELEGRAM_GUEST_GROUPS): egy NEM allowlistes ember (pl. a
// tulajdonos partnere) EGY megnevezett csoportban beszelhet az agenssel, ahol a
// tulajdonos is benne van es latja — DM-ben es mas csoportban SOHA.
import test from "node:test";
import assert from "node:assert/strict";
import { createHandlers } from "../lib/handlers.mjs";
import { loadConfig, parseGuestGroups } from "../lib/config.mjs";

const GUEST_CHAT = "-777";
function harness({ requireMention = false } = {}) {
  const delivered = [], logged = [], media = [];
  const h = createHandlers({
    groupId: "-100", allowIds: ["1"], requireMention, maxFileBytes: 1e6,
    guestGroups: parseGuestGroups(`${GUEST_CHAT}:2`),
    bot: () => ({ username: "botty", id: 99 }),
    deliver: (l) => delivered.push(l), enqueueMedia: (m) => media.push(m),
    logInbound: (r) => logged.push(r),
  });
  return { h, delivered, logged, media };
}
const gmsg = (o = {}) => ({ message_id: 7, date: 1, chat: { id: -777, type: "group" },
  from: { id: 2, first_name: "Gail" }, text: "when do we leave?", ...o });

test("vendeg a sajat vendeg-csoportjaban -> bejut, (guest) jelolessel", () => {
  const { h, delivered, logged } = harness();
  h.handleMessage(gmsg());
  assert.equal(delivered.length, 1);
  assert.match(delivered[0], /Gail \(guest\) id=2 \| chat=-777/);
  assert.equal(logged[0].from, "Gail (guest)");
});

test("vendeg DM-ben -> 0 (privatban nem irhat az agensnek)", () => {
  const { h, delivered } = harness();
  h.handleMessage(gmsg({ chat: { id: 2, type: "private" } }));
  assert.equal(delivered.length, 0);
});

test("vendeg a sajat csoportban vagy egy idegen csoportban -> 0", () => {
  const { h, delivered } = harness();
  h.handleMessage(gmsg({ chat: { id: -100, type: "group" } }));
  h.handleMessage(gmsg({ chat: { id: -555, type: "supergroup" } }));
  assert.equal(delivered.length, 0);
});

test("a vendeg-csoport mas, nem felsorolt tagja -> 0", () => {
  const { h, delivered } = harness();
  h.handleMessage(gmsg({ from: { id: 3, first_name: "Idegen" } }));
  assert.equal(delivered.length, 0);
});

test("allowlistos user a vendeg-csoportban -> bejut, jeloles nelkul", () => {
  const { h, delivered } = harness();
  h.handleMessage(gmsg({ from: { id: 1, first_name: "K" } }));
  assert.equal(delivered.length, 1);
  assert.doesNotMatch(delivered[0], /\(guest\)/);
});

test("vendeg-csoport id-ju, de NEM csoport tipusu chat -> 0 (hamis chat-tipus nem nyit kaput)", () => {
  const { h, delivered } = harness();
  h.handleMessage(gmsg({ chat: { id: -777, type: "private" } }));
  h.handleMessage(gmsg({ chat: { id: -777, type: "channel" } }));
  assert.equal(delivered.length, 0);
});

test("vendeg reakcioja a vendeg-csoportban -> bejut; DM-ben -> 0", () => {
  const { h, delivered } = harness();
  const r = (chat) => ({ chat, user: { id: 2, first_name: "Gail" }, message_id: 5, date: 1,
    old_reaction: [], new_reaction: [{ type: "emoji", emoji: "👍" }] });
  h.handleReaction(r({ id: -777, type: "group" }));
  h.handleReaction(r({ id: 2, type: "private" }));
  assert.equal(delivered.length, 1);
});

test("vendeg-csoportban NINCS mention-kapu (requireMention mellett is); a sajat csoportban marad", () => {
  const { h, delivered } = harness({ requireMention: true });
  h.handleMessage(gmsg());                                        // vendeg, mention nelkul
  h.handleMessage(gmsg({ message_id: 8, from: { id: 1, first_name: "K" } })); // allowlistes, mention nelkul
  h.handleMessage(gmsg({ message_id: 9, from: { id: 1, first_name: "K" }, chat: { id: -100, type: "group" } }));
  assert.equal(delivered.length, 2);
});

test("bot nem lehet vendeg; kuldo nelkuli uzenet -> 0", () => {
  const { h, delivered } = harness();
  h.handleMessage(gmsg({ from: { id: 2, is_bot: true } }));
  h.handleMessage(gmsg({ from: undefined }));
  assert.equal(delivered.length, 0);
});

test("parseGuestGroups: tobb vendeg, ures -> ures; hibas bejegyzes -> dob", () => {
  const g = parseGuestGroups(" -777:2, -777:3 ,-888:4 ");
  assert.deepEqual([...g.get("-777")].sort(), ["2", "3"]);
  assert.deepEqual([...g.get("-888")], ["4"]);
  assert.equal(parseGuestGroups(undefined).size, 0);
  assert.equal(parseGuestGroups("").size, 0);
  for (const bad of ["-777", "777:2", "-777:", ":2", "-777:abc", "-7x7:2", "-777:2:3"]) {
    assert.throws(() => parseGuestGroups(bad), /TELEGRAM_GUEST_GROUPS/, bad);
  }
});

test("loadConfig: TELEGRAM_GUEST_GROUPS -> guestGroups; hibas ertek fatalis", () => {
  const base = { TELEGRAM_BOT_TOKEN: "t", TELEGRAM_GROUP_CHAT_ID: "-100", TELEGRAM_ALLOWLIST_IDS: "1",
    TMUX_SESSION: "s", BRIDGE_STATE_DIR: "/tmp/x" };
  assert.equal(loadConfig(base).guestGroups.size, 0);
  assert.deepEqual([...loadConfig({ ...base, TELEGRAM_GUEST_GROUPS: "-777:2" }).guestGroups.get("-777")], ["2"]);
  assert.throws(() => loadConfig({ ...base, TELEGRAM_GUEST_GROUPS: "2:2" }), /TELEGRAM_GUEST_GROUPS/);
});
