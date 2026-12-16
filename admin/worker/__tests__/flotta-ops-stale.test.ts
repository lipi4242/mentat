// Egy elavult fence-szel érkező eredmény auditja: műveletenként egy esemény, és csak érvényes
// műveleti azonosítóra; a hívás nem írhat korlátlanul sort.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { min, smApp } from './flotta-sm-fixture';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

const staleSetup = async () => {
  const f = await smApp(); const c = (await f.claim(1)).body;
  f.raw.prepare('UPDATE flotta_incident SET fence = fence + 1').run();
  const stale = (t: number, op: string) => f.exec(t, `/ops/${op}/result`, { fence: c.fence, claim: c.claim, outcome: 'ok' });
  const rows = () => f.raw.prepare(`SELECT body FROM flotta_incident_event WHERE kind = 'stale_result'`).all() as { body: string }[];
  return { f, stale, rows };
};

describe('stale result audit', () => {
  it('50 stale results with one op id write one event', async () => {
    const { stale, rows } = await staleSetup();
    for (let i = 0; i < 50; i++) expect((await stale(2, 'op-stale-0001')).body.code).toBe('stale');
    expect(rows()).toHaveLength(1);
  });

  it('an invalid op id writes no event', async () => {
    const { stale, rows } = await staleSetup();
    await stale(2, 'x');
    await stale(2, 'bad%20op%20id%20with%20spaces');
    expect(rows()).toHaveLength(0);
  });

  it('distinct op ids stop at the per-incident hourly cap', async () => {
    const { stale, rows } = await staleSetup();
    for (let i = 0; i < 30; i++) await stale(2, `op-stale-${String(i).padStart(4, '0')}`);
    expect(rows()).toHaveLength(20);
  });
});
