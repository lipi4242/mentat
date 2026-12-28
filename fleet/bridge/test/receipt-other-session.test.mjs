// A session.id egy masik sessionre mutat (egy egyszeri `claude -p` irta at), az agens kozben a
// sajatjaban megkapta az uzenetet: ne kuldjuk ujra, es ne irjuk ki, hogy nem erkezett meg.
import test from "node:test";
import assert from "node:assert/strict";
import { appendFileSync, utimesSync, writeFileSync } from "node:fs";
import { LINE, queued, setup, user } from "./receipt-fixture.mjs";

for (const [name, entry] of [["user-sor", user(LINE)], ["munka kozben kapott sor", queued(LINE)]]) {
  test(`masik elo sessionben megvan (${name}) -> confirmed, nincs ujrainjektalas`, () => {
    const s = setup("proba");
    const r = s.mk();
    writeFileSync(s.tpath("agens"), user("regi"));
    r.record(LINE);
    appendFileSync(s.tpath("agens"), entry);
    r.check();
    assert.equal(s.results.length, 0, "a hataridoig a kijelolt sessiont figyeljuk");
    s.clock.t += 121_000;
    r.check();
    assert.deepEqual(s.reinjected, []);
    assert.equal(s.results[0]?.status, "confirmed");
    assert.equal(s.results[0]?.detail, "other session");
    assert.equal(r.depth(), 0);
  });
}

test("masik sessionben csak a msg= egyezik (mas bot uzenete) vagy idezet -> tovabbra is ujrakuldes, majd unconfirmed", () => {
  const s = setup("proba");
  const r = s.mk();
  r.record(LINE);
  writeFileSync(s.tpath("masik"), user(LINE.replace(": x", ": egeszen mas")) + user(`idezem: ${LINE}`));
  s.clock.t += 121_000; r.check();
  assert.deepEqual(s.reinjected, [LINE]);
  s.clock.t += 121_000; r.check();
  assert.equal(s.results[0]?.status, "unconfirmed");
});

test("az injektalas elott lezart session nem szamit", () => {
  const s = setup("proba");
  const r = s.mk();
  writeFileSync(s.tpath("regi"), user(LINE));
  utimesSync(s.tpath("regi"), 500, 500); // a hamis ora 1000 mp-nel jar
  r.record(LINE);
  s.clock.t += 121_000; r.check();
  assert.deepEqual(s.reinjected, [LINE]);
});
