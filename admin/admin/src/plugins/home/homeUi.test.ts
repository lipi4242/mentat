// @ts-nocheck: a csomagban nincs @types/node, ez a teszt viszont a fájlrendszert nézi.
// A kiadott home-ui/ pontosan a mostani forrásból épül: elfelejtett fordítás vagy kézzel átírt csomag piros.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, it } from 'vitest';

it('a home-ui/ friss (ha nem: npx vite build --config vite.home.config.ts, és commitold)', () => {
  const out = mkdtempSync(join(tmpdir(), 'home-ui-'));
  try {
    // Külön folyamat, mert a vitest NODE_ENV=test értékétől a React fejlesztői változata kerülne be.
    execFileSync('env', ['NODE_ENV=production', 'node', 'node_modules/vite/bin/vite.js', 'build', '--config', 'vite.home.config.ts', '--logLevel', 'error', '--outDir', out]);
    expect(readdirSync('home-ui').sort()).toEqual(readdirSync(out).sort());
    // Egyenként és rövid üzenettel: egy 600 kB-os eltérés kiírása olvashatatlan.
    for (const name of readdirSync(out)) expect(readFileSync(join('home-ui', name), 'utf8') === readFileSync(join(out, name), 'utf8'), `${name} eltér a forrástól`).toBe(true);
  } finally { rmSync(out, { recursive: true, force: true }); }
}, 60_000);
