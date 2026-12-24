// Az esemenynaplo szurt nezete (12-17): a 👍 igazolhato, uzenetszoveg es token nem jon ki.
import test from "node:test";
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { tempDir } from "./tmp.mjs";
import { main } from "../delivery.mjs";

const SECRET = "HAMIS-TITOK-123456789:ABCdefGHIjkl";
const T0 = Date.parse("2026-12-16T09:00:00Z") / 1000;
const msg = (u, m, text, extra = {}) => ({ update_id: u, message: { message_id: m, date: T0 + u, text,
  chat: { id: 42 }, from: { id: 7, first_name: "Teszt", username: "titkos_nev" }, ...extra } });
const reaction = (u, m, emoji, chat = 42) => ({ update_id: u, message_reaction: { chat: { id: chat }, message_id: m,
  user: { id: 7, first_name: "Teszt" }, date: T0 + u, old_reaction: [], new_reaction: [{ type: "emoji", emoji }] } });

function box() {
  const dir = tempDir("events-view-");
  const rows = [msg(1, 594, `itt a kulcs: ${SECRET}`), msg(2, 595, "valasz", { reply_to_message: { message_id: 594,
    text: SECRET } }), reaction(3, 594, "👍"), reaction(4, 9, "👍", 99), { update_id: 5, callback_query: { data: SECRET } }];
  writeFileSync(join(dir, "events-2026-12-16.jsonl"), rows.map((r) => JSON.stringify(r)).join("\n") + "\n{csonka\n");
  writeFileSync(join(dir, "events-2026-12-15.jsonl"), JSON.stringify(reaction(0, 1, "👎")) + "\n");
  return dir;
}

function run(argv, dir) {
  const out = [];
  const log = console.log, err = console.error;
  console.log = (s) => out.push(String(s));
  console.error = (s) => out.push(String(s));
  try {
    return { rc: main(argv, { BRIDGE_INBOX_DIR: dir }), out: out.join("\n") };
  } finally {
    console.log = log;
    console.error = err;
  }
}

test("--events --chat --since: a reakcio, a felado es a valasz-hivatkozas latszik", () => {
  const { rc, out } = run(["--events", "--chat", "42", "--since", "2026-12-16T09:00:00Z", "--json"], box());
  assert.equal(rc, 0);
  const rows = JSON.parse(out);
  const like = rows.find((r) => r.kind === "reaction");
  assert.deepEqual([like.message_id, like.from_id, like.reaction], ["594", "7", ["👍"]]);
  assert.equal(rows.find((r) => r.message_id === "595").reply_to, "594");
  assert.ok(rows.every((r) => r.chat_id === "42"));
});

test("soha nem ir ki uzenetszoveget, gomb-adatot vagy felhasznalonevet", () => {
  const dir = box();
  for (const argv of [["--events", "--day", "2026-12-16"], ["--events", "--day", "2026-12-16", "--json"],
    ["--events", "--since", "2026-12-01T00:00:00Z", "--json"]]) {
    const { out } = run(argv, dir);
    assert.ok(!out.includes(SECRET) && !out.includes("HAMIS") && !out.includes("titkos_nev"), argv.join(" "));
    assert.ok(!out.includes("itt a kulcs"));
  }
});

test("a --since a korabbi nap fajljat is olvassa, de idore szur", () => {
  const dir = box();
  assert.ok(run(["--events", "--since", "2026-12-15T00:00:00Z"], dir).out.includes("👎"));
  assert.ok(!run(["--events", "--since", "2026-12-16T00:00:00Z"], dir).out.includes("👎"));
});

test("a --chat/--since --events nelkul hasznalati hiba", () => {
  assert.equal(run(["--chat", "42"], box()).rc, 1);
});

test("hamisitott sor: id, reakcio, fajta, csatorna-nev nem visz ki szoveget; hibas --since hiba", () => {
  const dir = tempDir("events-view-");
  const bad = [{ update_id: "TITOK_A" }, { update_id: 1, TITOK_B: {} }, { update_id: 2, message_reaction: { chat: { id: 1 },
    message_id: 3, date: T0, new_reaction: [{ type: "emoji", emoji: "TITOK_C" }, { type: "TITOK_D" }] } },
  { update_id: 3, message: { message_id: 4, date: T0, chat: { id: 1 }, sender_chat: { id: 5, title: "TITOK_E" } } },
  { update_id: 4, message: { message_id: 5, date: 1e20, chat: { id: 1 } } }];
  writeFileSync(join(dir, "events-2026-12-16.jsonl"), bad.map((r) => JSON.stringify(r)).join("\n") + "\n");
  for (const argv of [["--events", "--day", "2026-12-16"], ["--events", "--day", "2026-12-16", "--json"]]) {
    assert.ok(!/TITOK/.test(run(argv, dir).out), run(argv, dir).out);
  }
  for (const s of ["--12", "2026-02-30", "tegnap"]) assert.equal(run(["--events", "--since", s], dir).rc, 1, s);
});
