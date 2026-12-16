// A menedzser maga zárja a saját tükör-feladatát: a következő szinkronok nem írhatnak újabb
// `task` eseményt és nem fogyaszthatják az óránkénti keretet (hamis túlterhelés-incidens).
import { afterEach, describe, expect, it, vi } from 'vitest';
import { flottaApp, green, min, red } from './flotta-fixture';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const taskEvents = (f: Awaited<ReturnType<typeof flottaApp>>) =>
  (f.raw.prepare(`SELECT count(*) AS n FROM flotta_incident_event WHERE kind = 'task'`).get() as { n: number }).n;

describe('todo mirror: closed task replay', () => {
  it('writes no further task events once the owner closed the mirror task', async () => {
    const f = await flottaApp();
    f.raw.prepare('UPDATE flotta_fleet SET max_tasks_per_hour = 3, deadman_min = 100000').run();
    await f.report('gondnok', [green('gondnok'), red('alice', 'git')]);
    expect(f.tasks()).toHaveLength(1);
    expect(taskEvents(f)).toBe(1);
    f.raw.prepare(`UPDATE todo_task SET status = 'done', done_at = ?`).run(min(1).toISOString());
    for (let i = 2; i < 12; i++) await f.cron(min(i));
    expect(taskEvents(f)).toBe(1);
    expect(f.tasks()).toHaveLength(1);
    expect(f.incidents().filter(i => i.check_key === 'tulterheles')).toHaveLength(0);
  });
});
