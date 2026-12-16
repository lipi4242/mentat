import { describe, expect, it } from 'vitest';
import app from '../src/index';
import { todoApp } from './todo-fixture';

describe('feed transparency', () => {
  async function feed() {
    const t = await todoApp();
    t.raw.prepare('DELETE FROM todo_event').run();
    const add = (actor: string, recipients: string[]) => t.raw.prepare(
      `INSERT INTO todo_event (op_id,task_id,at,actor_id,kind,diff_json,recipients_json) VALUES (?,NULL,'2026-01-01T00:00:00Z',?,'x','{}',?)`)
      .run(crypto.randomUUID(), actor, JSON.stringify(recipients));
    // seq 1 for a, 2 for b, 3 own (a acts, b only), 4 for a and b, 5 for b, 6 for a
    add('b', ['a']); add('a', ['b']); add('a', ['b']); add('c', ['a', 'b']); add('c', ['b']); add('b', ['a']);
    const raw = (path: string) => app.request(`/api/todo/v1${path}`, { headers: { 'X-Mentat-Token': 'a' } }, t.env);
    return { ...t, raw: t.raw, get: raw };
  }
  it('names the actor on every row', async () => {
    const { get } = await feed();
    const rows = await (await get('/changes?for=a')).json() as any[];
    expect(rows.map(r => [r.seq, r.actor_handle])).toEqual([[1, 'b'], [4, 'c'], [6, 'b']]);
  });
  it('adds no count headers', async () => {
    const { get } = await feed();
    const res = await get('/changes?for=a');
    expect(res.headers.get('X-Seq-Head')).toBeNull();
    expect(res.headers.get('X-Skipped-Not-Mine')).toBeNull();
  });
  it('shows an agent only events it received, whatever the actor', async () => {
    const { get } = await feed();
    const rows = await (await get('/changes?for=a&limit=2')).json() as any[];
    expect(rows.map(r => r.seq)).toEqual([1, 4]);
  });
  it('keeps the body a list', async () => {
    const { get } = await feed();
    expect(Array.isArray(await (await get('/changes?for=a')).json())).toBe(true);
  });
});
