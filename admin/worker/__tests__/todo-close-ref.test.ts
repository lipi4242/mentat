// POST /tasks/close-ref: one server call closes, atomically per task, every visible open
// unarchived non-repeating todo carrying a live ref the caller can write. Others are skipped with
// a reason; invisible tasks are neither closed nor reported.
import { describe, expect, it } from 'vitest';
import { todoApp } from './todo-fixture';

const B = { 'X-Mentat-Token': 'b' }, C = { 'X-Mentat-Token': 'c' };
const REF = { kind: 'case', value: 'alice/c-1' }, refs = [REF];
const close = (app: any, body: Record<string, unknown> = {}, h?: Record<string, string>) =>
  app.call('POST', '/tasks/close-ref', { ref: 'case:alice/c-1', ...body }, h);
const get = (app: any, id: string) => app.raw.prepare('SELECT status, rev FROM todo_task WHERE id = ?').get(id);

describe('POST /tasks/close-ref', () => {
  it('closes a matching open todo; the note is a comment in the same operation', async () => {
    const app = await todoApp();
    const t = await app.create({ refs }), other = await app.create({ refs: [{ kind: 'case', value: 'alice/c-2' }] });
    const res = await close(app, { note: 'case closed', reason: 'done-elsewhere' });
    expect(res).toMatchObject({ status: 200, body: { closed: [t.id], skipped: [] } });
    expect(get(app, t.id)).toEqual({ status: 'done', rev: 2 });
    expect(get(app, other.id).status).toBe('open');
    const ev = app.raw.prepare(`SELECT op_id, kind, diff_json FROM todo_event WHERE task_id = ? ORDER BY seq DESC`).get(t.id) as any;
    expect(ev.kind).toBe('completed');
    expect(JSON.parse(ev.diff_json)).toMatchObject({ status: 'done', completion_mode: 'final', reason: 'done-elsewhere', ref: 'case:alice/c-1' });
    expect(app.raw.prepare('SELECT body FROM todo_comment WHERE task_id = ?').all(t.id)).toEqual([{ body: 'case closed' }]);
    expect((await close(app)).body).toEqual({ closed: [], skipped: [{ id: t.id, reason: 'not_open' }] });
  });

  it('skips repeating, item, case and forbidden tasks with a reason and leaves them untouched', async () => {
    const app = await todoApp();
    const rep = await app.create({ refs, due_date: '2026-01-01', repeat_rule: 'daily' });
    const item = await app.create({ refs });
    app.raw.prepare(`UPDATE todo_task SET kind = 'item' WHERE id = ?`).run(item.id);
    const kase = (await app.call('POST', '/tasks', { kind: 'case', title: 'K', idem_key: 'k', refs })).body;
    const theirs = await app.create({ refs, assignee_id: 'b' });
    await app.call('PATCH', `/tasks/${theirs.id}`, { set: { assignee_id: null }, expected_rev: 1 });
    const res = await close(app, {}, B);
    expect(res.body.closed).toEqual([]);
    expect(res.body.skipped).toEqual([{ id: theirs.id, reason: 'forbidden' }]);
    const mine = (await close(app)).body;
    expect(mine.closed).toEqual([theirs.id]);
    expect(new Map(mine.skipped.map((s: any) => [s.id, s.reason]))).toEqual(new Map([[rep.id, 'repeating'], [item.id, 'not_todo'], [kase.id, 'not_todo']]));
    for (const t of [rep, item, kase]) expect(get(app, t.id)).toEqual({ status: 'open', rev: 1 });
  });

  it('never closes a task with a due_date unless include_due:true', async () => {
    const app = await todoApp();
    const due = await app.create({ refs, due_date: '2026-05-01' });
    expect((await close(app)).body).toEqual({ closed: [], skipped: [{ id: due.id, reason: 'has_due' }] });
    expect(get(app, due.id).status).toBe('open');
    expect((await close(app, { include_due: true })).body).toEqual({ closed: [due.id], skipped: [] });
    expect(get(app, due.id).status).toBe('done');
  });

  it('an invisible task is neither closed nor reported', async () => {
    const app = await todoApp();
    const t = await app.create({ refs });
    expect((await close(app, {}, C)).body).toEqual({ closed: [], skipped: [] });
    expect(get(app, t.id)).toEqual({ status: 'open', rev: 1 });
  });

  it('a ref removed between lookup and write does not close the task', async () => {
    const app = await todoApp();
    const t = await app.create({ refs });
    const batch = app.env.DB.batch.bind(app.env.DB);
    (app.env.DB as any).batch = async (stmts: any) => {
      (app.env.DB as any).batch = batch;
      app.raw.prepare(`UPDATE todo_ref SET removed_at = '2026-01-01' WHERE task_id = ?`).run(t.id);
      return batch(stmts);
    };
    expect((await close(app, { note: 'x' })).body).toEqual({ closed: [], skipped: [{ id: t.id, reason: 'conflict' }] });
    expect(get(app, t.id)).toEqual({ status: 'open', rev: 1 });
    expect(app.count('todo_comment')).toBe(0);
  });

  it.each([[{ ref: 'nokind' }], [{ ref: undefined }], [{ reason: 'because' }], [{ include_due: 'yes' }], [{ note: '' }], [{ other: 1 }]])(
    'rejects %j with 422', async extra => {
      const app = await todoApp();
      const t = await app.create({ refs });
      expect((await close(app, extra)).status).toBe(422);
      expect(get(app, t.id).status).toBe('open');
    });

  it('closes at most 50 per call and says how many remain so a rerun continues', async () => {
    const app = await todoApp();
    for (let i = 0; i < 52; i++) await app.create({ refs, idem_key: `many-${i}` });
    const first = await close(app);
    expect(first.status).toBe(200);
    expect(first.body.closed).toHaveLength(50);
    expect(first.body).toMatchObject({ more: true, remaining: 2 });
    const rest = await close(app, { after: first.body.next_after });
    expect(rest.body.closed).toHaveLength(2);
    expect(rest.body.more).toBeUndefined();
    expect(app.raw.prepare(`SELECT COUNT(*) AS n FROM todo_task WHERE status = 'open'`).get()).toEqual({ n: 0 });
  });

  it('a skipped task does not block the cursor', async () => {
    const app = await todoApp();
    for (let i = 0; i < 51; i++) await app.create({ refs, idem_key: `due-${i}`, due_date: '2030-01-01' });
    const first = await close(app);
    expect(first.body).toMatchObject({ closed: [], more: true, remaining: 1 });
    expect(first.body.skipped).toHaveLength(50);
    const rest = await close(app, { after: first.body.next_after });
    expect(rest.body.more).toBeUndefined();
    expect(rest.body.skipped).toHaveLength(1);
  });
});
