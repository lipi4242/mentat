// lib/deliverer.mjs — tmux-kezbesites pending-vedohaloval.
//
// A `tmux send-keys` sikeres visszaterese NEM kezbesites-garancia, de a
// sikertelen inject biztosan nem az: az ilyen sor lemezes pending-sorba kerul,
// es PENDING_RETRY_MS-enkent ujraprobaljuk. KORLATOS at-least-once: a sor
// `maxPending` melysegnel a LEGREGEBBIT dobja, hangos riasztassal — a
// visszajatszas forrasa ilyenkor is az events-*.jsonl.
import { saveJsonStrict, loadJsonQuarantine } from "./jsonfile.mjs";
import { capPending } from "./pending.mjs";
import { injectLine } from "./inject.mjs";
import { writeHealth } from "./health.mjs";
import { paneSafe } from "./sanitize.mjs";
import * as msg from "./messages.mjs";

export function oldestPendingAgeMs(items, now = Date.now()) {
  if (!items.length) return 0;
  return now - Math.min(...items.map((p) => p.ts || now));
}

export function createDeliverer({
  session, pendingFile, maxPending, pendingAlertMs, healthFile, label,
  alert = async () => {}, edit = null, log = () => {}, onCorrupt = () => {}, inject = injectLine,
  beforeInject = () => {}, onInjected = () => {},
}) {
  let pending = loadJsonQuarantine(pendingFile, [], onCorrupt);
  if (!Array.isArray(pending)) pending = [];
  let pendingAlerted = false;
  // Melyseg-sapka jelzese: EGYSZER a folyamat elete alatt (ne zudits riasztas-aradatot).
  let dropAlerted = false;
  let alertId = null; // a „nem erem el” uzenet: gyogyulaskor ezt irjuk at
  // Az utolso inject engedelykero ablakon akadt el: arrol a kerdes mar kiment (dialog-wire.mjs).
  let atDialog = false;

  // Horgok (3.2 nyugta): beforeInject az inject ELOTT, onInjected csak SIKER utan —
  // kozvetlen es pending-uton egyarant. Hibajuk naplo, a kezbesitest nem allitja meg.
  const hook = (fn, line) => {
    try { fn(line); } catch (e) { log("inject-horog hiba:", e.message); }
  };
  // minden pane-be meno sor (szoveg, media, reakcio, nyugta-ujrainjekt,
  // a pending-sorbol visszajatszott regi sor is) itt megy at a kozos szuron —
  // a horgok ugyanazt a sort latjak, ami a pane-be kerul.
  const tryInject = (raw) => {
    const line = paneSafe(raw);
    hook(beforeInject, line);
    const res = inject(session, line);
    if (!res.ok) { log(res.error); atDialog = !!res.dialog; }
    else hook(onInjected, line);
    return res.ok;
  };

  function pushPending(line) {
    const { items, dropped } = capPending(pending, { line, ts: Date.now() }, maxPending);
    pending = items;
    // STRIKT: a pending az egyetlen tartos masolat egy kezbesitetlen sorrol. Ha
    // nem irodott ki, dobunk — a poll-ciklus igy nem lepteti az offsetet.
    saveJsonStrict(pendingFile, pending);
    if (dropped && !dropAlerted) {
      dropAlerted = true;
      alert(msg.pendingFull()).catch(() => {});
    }
  }

  function deliver(line) {
    // Sorrend-tartas: ha mar all a sor, moge allunk, nem ele vagunk.
    if (pending.length || !tryInject(line)) return pushPending(line);
    log("injected:", line.slice(0, 200));
    writeHealth(healthFile, { last_delivered: Date.now() });
  }

  async function retryPending() {
    while (pending.length) {
      if (!tryInject(pending[0].line)) break;
      log("pending injected:", pending[0].line.slice(0, 160));
      pending.shift();
      try {
        saveJsonStrict(pendingFile, pending);
      } catch (e) {
        // A torles nem ment lemezre: restart utan ez a sor ujra elojon.
        // Duplikacio > vesztes — megallunk, a kovetkezo retry ujraprobalja.
        log("pending mentés hiba (az elem újra elő fog jönni):", e.message);
        break;
      }
    }
    if (!pending.length) {
      if (pendingAlerted) {
        pendingAlerted = false;
        if (!alertId || !edit || !(await edit(alertId, msg.pendingDone()))) await alert(msg.pendingDone());
      }
      return;
    }
    if (!pendingAlerted && !atDialog && oldestPendingAgeMs(pending) > pendingAlertMs) {
      pendingAlerted = true;
      log(`${pending.length} üzenet nem adható át: ${label}, a tmux session nem fogad`);
      alertId = await alert(msg.pendingStuck(pending.length));
    }
  }

  return { deliver, retryPending, depth: () => pending.length };
}
