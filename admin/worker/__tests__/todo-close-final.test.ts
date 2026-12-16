import { describe, expect, it } from 'vitest';
import { todoApp } from './todo-fixture';

describe('complete: a real close (final, reason, evidence)', () => {
  const repeating = (create: any) => create({ due_date: '2026-01-01', repeat_rule: 'daily' });
  const events = (raw: any, id: string) => raw.prepare('SELECT kind, diff_json FROM todo_event WHERE task_id = ? ORDER BY rowid').all(id)
    .map((e: any) => ({ kind: e.kind, diff: JSON.parse(e.diff_json) }));
  it('final on a repeating task ends it: done, no roll, no checklist reset', async () => {
    const { call, create, raw } = await todoApp();
    const task = await repeating(create), step = await create({ parent_id: task.id });
    await call('POST', `/tasks/${step.id}/complete`, { expected_rev: 1 });
    const res = await call('POST', `/tasks/${task.id}/complete`, { expected_rev: 1, final: true });
    expect(res.body).toMatchObject({ status: 'done', due_date: '2026-01-01' });
    expect((await call('GET', `/tasks/${step.id}`)).body.status).toBe('done');
    expect(events(raw, task.id).map((e: any) => e.kind)).toEqual(['created', 'completed']);
    expect(events(raw, step.id).map((e: any) => e.kind)).not.toContain('checklist_reset');
  });
  it('without final a repeating task still rolls; final:false rolls too', async () => {
    const { call, create } = await todoApp();
    const a = await repeating(create), b = await repeating(create);
    const rolled = await call('POST', `/tasks/${a.id}/complete`, { expected_rev: 1 });
    expect(rolled.body.status).toBe('open'); expect(rolled.body.due_date > '2026-01-01').toBe(true);
    expect((await call('POST', `/tasks/${b.id}/complete`, { expected_rev: 1, final: false })).body.status).toBe('open');
  });
  it('completion_mode tells a close from an ordinary completion', async () => {
    const { call, create, raw } = await todoApp();
    const [a, b, c] = [await repeating(create), await repeating(create), await create()];
    await call('POST', `/tasks/${a.id}/complete`, { expected_rev: 1, final: true });
    await call('POST', `/tasks/${b.id}/complete`, { expected_rev: 1 });
    await call('POST', `/tasks/${c.id}/complete`, { expected_rev: 1 });
    expect(events(raw, a.id).pop().diff.completion_mode).toBe('final');
    expect(events(raw, b.id).pop().diff.completion_mode).toBe('occurrence');
    expect(events(raw, c.id).pop().diff.completion_mode).toBe('occurrence');
  });
  it('reason and evidence land in the completion event diff', async () => {
    const { call, create, raw } = await todoApp();
    const task = await create();
    const res = await call('POST', `/tasks/${task.id}/complete`, { expected_rev: 1, final: true, reason: 'done-elsewhere', evidence: 'pr:alice/repo#7' });
    expect(res.status).toBe(200);
    const last = events(raw, task.id).pop();
    expect(last.kind).toBe('completed');
    expect(last.diff).toMatchObject({ status: 'done', reason: 'done-elsewhere', evidence: 'pr:alice/repo#7' });
  });
  it.each([
    [{ reason: 'because' }], [{ reason: 'dropped' }], [{ reason: 7 }],
    [{ evidence: 'no-colon' }], [{ evidence: ':empty' }], [{ evidence: 'pr:' }], [{ evidence: 'pr:' + 'x'.repeat(500) }], [{ evidence: 5 }],
    [{ evidence: 'pr:x then free text' }], [{ evidence: 'pr:x\nsecond line' }], [{ evidence: 'pr:x ' }],
    [{ final: 'yes' }],
  ])('rejects %j with 422 and changes nothing', async extra => {
    const { call, create, raw } = await todoApp();
    const task = await repeating(create);
    expect((await call('POST', `/tasks/${task.id}/complete`, { expected_rev: 1, ...extra })).status).toBe(422);
    expect(events(raw, task.id)).toHaveLength(1);
  });
  it('accepts evidence of exactly 500 characters and every reason', async () => {
    const { call, create } = await todoApp();
    for (const reason of ['done', 'obsolete', 'done-elsewhere', 'duplicate']) {
      const t = await create();
      expect((await call('POST', `/tasks/${t.id}/complete`, { expected_rev: 1, final: true, reason, evidence: 'k:' + 'x'.repeat(498) })).status).toBe(200);
    }
  });
  it('a case still needs children, and records reason and evidence', async () => {
    const { call, create, raw } = await todoApp();
    const kase = (await call('POST', '/tasks', { kind: 'case', title: 'Case', idem_key: crypto.randomUUID() })).body;
    await create({ parent_id: kase.id });
    expect((await call('POST', `/tasks/${kase.id}/complete`, { expected_rev: 1, final: true, reason: 'obsolete' })).status).toBe(409);
    const res = await call('POST', `/tasks/${kase.id}/complete`, { expected_rev: 1, final: true, reason: 'obsolete', evidence: 'note:x', children: 'close' });
    expect(res.body.status).toBe('done');
    expect(events(raw, kase.id).pop().diff).toMatchObject({ reason: 'obsolete', evidence: 'note:x', children: 'close' });
  });
});
