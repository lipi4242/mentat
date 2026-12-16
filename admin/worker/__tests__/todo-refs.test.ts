// Refs (0403 todo_ref): POST /tasks/:id/refs, refs on create with per-principal source dedup,
// GET /tasks?ref=kind:value, `refs` on every /tasks row, export round trip, feature header.
import { describe, expect, it } from 'vitest';
import type Database from 'better-sqlite3';
import { todoApp } from './todo-fixture';
import { exportDb, planRestore, restoreSql, type QueryMany } from '../scripts/lib/dump.mjs';
import { makeDb } from './helpers';

const A = { 'X-Mentat-Token': 'a' }, B = { 'X-Mentat-Token': 'b' }, C = { 'X-Mentat-Token': 'c' };
const ids = (rows: any[]) => rows.map(r => r.id);
const kinds = (raw: any, id: string) => raw.prepare('SELECT kind FROM todo_event WHERE task_id = ? ORDER BY seq').all(id).map((e: any) => e.kind);
const runner = (raw: Database.Database): QueryMany => async sqls => sqls.map(s => raw.prepare(s).all() as Record<string, unknown>[]);
/** A task `a` owns that `b` can see (b was its assignee) but no longer write. */
async function seenByB(app: Awaited<ReturnType<typeof todoApp>>) {
  const t = await app.create({ assignee_id: 'b' });
  await app.call('PATCH', `/tasks/${t.id}`, { set: { assignee_id: null }, expected_rev: 1 });
  return { ...t, rev: 2 };
}

describe('POST /tasks/:id/refs', () => {
  it('adds and removes through mutate: rev+1, one refs_updated event, detail stored and returned', async () => {
    const { call, create, raw } = await todoApp();
    const t = await create();
    const add = await call('POST', `/tasks/${t.id}/refs`, { expected_rev: 1, add: [{ kind: 'case', value: 'alice/c-1' }, { kind: 'pr', value: 'https://x/pr/1', detail: 'sha=abc' }] });
    expect(add.status).toBe(200);
    expect(add.body).toMatchObject({ rev: 2, refs: [{ kind: 'case', value: 'alice/c-1', detail: null }, { kind: 'pr', value: 'https://x/pr/1', detail: 'sha=abc' }] });
    const rem = await call('POST', `/tasks/${t.id}/refs`, { expected_rev: 2, remove: [{ kind: 'case', value: 'alice/c-1' }] });
    expect(rem.body).toMatchObject({ rev: 3, refs: [{ kind: 'pr', value: 'https://x/pr/1' }] });
    expect(kinds(raw, t.id)).toEqual(['created', 'refs_updated', 'refs_updated']);
    const diff = JSON.parse((raw.prepare(`SELECT diff_json FROM todo_event WHERE task_id = ? AND kind = 'refs_updated' ORDER BY seq DESC`).get(t.id) as any).diff_json);
    expect(diff).toEqual({ add: [], remove: [{ kind: 'case', value: 'alice/c-1' }] });
    expect((raw.prepare('SELECT removed_at FROM todo_ref WHERE kind = ?').get('case') as any).removed_at).not.toBeNull();
    expect((await call('GET', '/tasks')).body.find((r: any) => r.id === t.id).refs).toEqual([{ kind: 'pr', value: 'https://x/pr/1', detail: 'sha=abc' }]);
  });
  it('a stale rev is 409 and writes nothing; a no-op change writes nothing', async () => {
    const { call, create, count } = await todoApp();
    const t = await create(), before = count();
    expect((await call('POST', `/tasks/${t.id}/refs`, { expected_rev: 7, add: [{ kind: 'url', value: 'https://x' }] })).status).toBe(409);
    expect(count('todo_ref')).toBe(0);
    const noop = await call('POST', `/tasks/${t.id}/refs`, { expected_rev: 1, remove: [{ kind: 'url', value: 'https://x' }] });
    expect(noop).toMatchObject({ status: 200, body: { rev: 1, refs: [] } });
    expect(count()).toBe(before);
  });
  it('a visible non-writer gets 403, an invisible task is 404 (also with a stale rev)', async () => {
    const app = await todoApp(), t = await seenByB(app);
    const body = { expected_rev: 2, add: [{ kind: 'url', value: 'https://x' }] };
    expect((await app.call('POST', `/tasks/${t.id}/refs`, body, B)).status).toBe(403);
    expect((await app.call('POST', `/tasks/${t.id}/refs`, body, C)).status).toBe(404);
    expect((await app.call('POST', `/tasks/${t.id}/refs`, { ...body, expected_rev: 1 }, C))).toMatchObject({ status: 404, body: { error: 'task not found' } });
    expect(app.count('todo_ref')).toBe(0);
  });
  it.each([
    [{ add: [{ kind: 'jira', value: 'X-1' }] }], [{ add: [{ kind: 'url', value: 'has space' }] }], [{ add: [{ kind: 'url', value: '' }] }],
    [{ add: [{ kind: 'url', value: 'x', detail: 'd'.repeat(201) }] }], [{ add: [{ kind: 'url', value: 'x' }, { kind: 'url', value: 'x' }] }],
    [{ add: Array.from({ length: 21 }, (_, i) => ({ kind: 'url', value: `u${i}` })) }], [{}], [{ add: 'url:x' }], [{ add: [], other: 1 }],
  ])('rejects %j with 422', async extra => {
    const { call, create, count } = await todoApp();
    const t = await create();
    expect((await call('POST', `/tasks/${t.id}/refs`, { expected_rev: 1, ...extra })).status).toBe(422);
    expect(count('todo_ref')).toBe(0);
  });
});

describe('GET /tasks?ref=kind:value', () => {
  it('is an exact live match over visible rows; a removed ref stops matching; re-add matches again', async () => {
    const { call, create } = await todoApp();
    const one = await create({ refs: [{ kind: 'pr', value: 'https://x/pr/1' }] });
    await create({ refs: [{ kind: 'pr', value: 'https://x/pr/10' }] });
    expect(ids((await call('GET', '/tasks?ref=pr:https://x/pr/1')).body)).toEqual([one.id]);
    expect((await call('GET', '/tasks?ref=pr:https://x/pr/1', undefined, B)).body).toEqual([]);
    await call('POST', `/tasks/${one.id}/refs`, { expected_rev: 1, remove: [{ kind: 'pr', value: 'https://x/pr/1' }] });
    expect((await call('GET', '/tasks?ref=pr:https://x/pr/1')).body).toEqual([]);
    await call('POST', `/tasks/${one.id}/refs`, { expected_rev: 2, add: [{ kind: 'pr', value: 'https://x/pr/1' }] });
    expect(ids((await call('GET', '/tasks?ref=pr:https://x/pr/1')).body)).toEqual([one.id]);
    for (const bad of ['nokind', 'jira:X', 'url:', 'url:a b']) expect((await call('GET', `/tasks?ref=${encodeURIComponent(bad)}`)).status).toBe(422);
  });
});

describe('POST /tasks with refs: source dedup per creating principal', () => {
  const src = { kind: 'source', value: 'linear:ARA-1' };
  it('the same creator gets its task back with deduplicated:true, and nothing it sent is applied', async () => {
    const { call, count, raw } = await todoApp();
    const first = await call('POST', '/tasks', { title: 'Imported', idem_key: 'k1', refs: [src] });
    expect(first.status).toBe(201);
    expect(first.body.refs).toEqual([{ ...src, detail: null }]);
    const again = await call('POST', '/tasks', { title: 'Changed', due_date: '2026-01-01', idem_key: 'k2', refs: [src, { kind: 'url', value: 'https://x' }] });
    expect(again).toMatchObject({ status: 200, body: { id: first.body.id, title: 'Imported', due_date: null, rev: 1, deduplicated: true } });
    expect(again.body.refs).toEqual([{ ...src, detail: null }]);
    expect(count('todo_task')).toBe(1); expect(count('todo_ref')).toBe(1);
    expect(kinds(raw, first.body.id)).toEqual(['created']);
  });
  it("another principal's identical source creates a new task: no 409, no leak", async () => {
    const { call } = await todoApp();
    const mine = await call('POST', '/tasks', { title: 'A', idem_key: 'k', refs: [src] });
    const theirs = await call('POST', '/tasks', { title: 'B', idem_key: 'k', refs: [src] }, B);
    expect(theirs.status).toBe(201);
    expect(theirs.body.id).not.toBe(mine.body.id);
    expect(theirs.body.deduplicated).toBeUndefined();
    expect(JSON.stringify(theirs.body)).not.toContain(mine.body.id);
  });
  it('losing the unique-index race answers with the winner, deduplicated', async () => {
    const { call, create, env, raw } = await todoApp();
    const winner = await create({ title: 'Winner' });
    const batch = env.DB.batch.bind(env.DB);
    (env.DB as any).batch = async (stmts: any) => {
      (env.DB as any).batch = batch;
      raw.prepare(`INSERT INTO todo_ref (id,task_id,kind,value,created_by,created_at) VALUES ('r1',?,'source',?,'a','2026-01-01')`).run(winner.id, src.value);
      return batch(stmts);
    };
    const lost = await call('POST', '/tasks', { title: 'Loser', idem_key: 'k9', refs: [src] });
    expect(lost).toMatchObject({ status: 200, body: { id: winner.id, title: 'Winner', deduplicated: true } });
    expect(raw.prepare(`SELECT count(*) AS n FROM todo_task WHERE title = 'Loser'`).get()).toEqual({ n: 0 });
  });
});

describe('a source held on a task the caller can no longer see', () => {
  it('is 409 with a clear message, names no task, and creates nothing', async () => {
    const { call, count, raw } = await todoApp();
    raw.prepare(`INSERT INTO todo_task (id,title,status,tz,repeat_from,owner_id,position,kind,created_by,updated_by,created_at,updated_at,idem_key)
      VALUES ('HIDDEN00000000000000000001','Secret title','open','UTC','schedule','b','a','todo','b','b','2026-01-01','2026-01-01','h')`).run();
    raw.prepare(`INSERT INTO todo_ref (id,task_id,kind,value,created_by,created_at) VALUES ('r1','HIDDEN00000000000000000001','source','linear:ARA-9','a','2026-01-01')`).run();
    const res = await call('POST', '/tasks', { title: 'Again', idem_key: 'k', refs: [{ kind: 'source', value: 'linear:ARA-9' }] });
    expect(res.status).toBe(409);
    expect(res.body.error).toMatch(/already imported this source/);
    expect(JSON.stringify(res.body)).not.toMatch(/HIDDEN00000000000000000001|Secret title/);
    expect(count('todo_task')).toBe(1);
  });
});

describe('export → restore keeps todo_ref', () => {
  it('round-trips refs after their task', async () => {
    const app = await todoApp();
    await app.create({ refs: [{ kind: 'case', value: 'alice/c-1', detail: 'd' }] });
    const dump = await exportDb(runner(app.raw));
    expect(dump.tables.todo_ref).toHaveLength(1);
    expect(dump.order.indexOf('todo_task')).toBeLessThan(dump.order.indexOf('todo_ref'));
    const { raw: dst } = makeDb();
    dst.exec(restoreSql(dump, planRestore(dump)));
    expect(dst.prepare('SELECT kind, value, detail FROM todo_ref').all()).toEqual([{ kind: 'case', value: 'alice/c-1', detail: 'd' }]);
  });
});
