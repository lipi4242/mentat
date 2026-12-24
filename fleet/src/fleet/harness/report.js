// A megnyitott munkák közös jelentése: egy futó program egy fájlt vezet, ~/.mentat/live/<harness>-<pid>.json.
// Beszélgetés, parancs és kulcs nem kerül bele. Hiba esetén hallgat: a jelentés miatt munka nem állhat meg.
import { mkdirSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

export const UNGUARDED = 'A Mentat védelme itt NEM fut: ez az ablak kulcsfájlt is megnyithat. Ellenőrzés: python3 -m fleet.harness_install <program> --check';

const started = Date.now() / 1000 - process.uptime();

export function reporter(harness) {
  const dir = join(homedir(), '.mentat', 'live'), file = join(dir, `${harness}-${process.pid}.json`), known = new Map();
  let last = '';
  return {
    /** sessions: [{ id, cwd, title, state, model }] — a „mióta” itt keletkezik, amikor az állapot változik.
     *  guard: fut-e a védelem (mentat-gates): true, false, vagy null, ha nem tudjuk; a null sosem jelent védettet */
    write(sessions, guard = null) {
      try {
        const rows = sessions.map(({ id, cwd, title, state, model }) => {
          const old = known.get(id), since = old?.state === state ? old.since : Date.now() / 1000;
          known.set(id, { state, since });
          return { id, cwd, title: title || null, state, since, model: model || null };
        });
        const text = JSON.stringify({ schema: 1, harness, pid: process.pid, started, guard, sessions: rows });
        if (text === last) return;
        mkdirSync(dir, { recursive: true, mode: 0o700 });
        writeFileSync(`${file}.uj`, text, { mode: 0o600 });
        renameSync(`${file}.uj`, file);
        last = text;
      } catch { /* a következő változás újra próbálja */ }
    },
    close() { last = ''; try { rmSync(file, { force: true }); } catch { /* a Home a leállt folyamatot úgyis kihagyja */ } },
  };
}
