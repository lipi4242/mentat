// GET /tasks: archived, older_than, changed_since, next_due_before; computed next_due,
// missed_since, overdue_days, list/list_id, last_seq/last_actor_handle; the X-Todo-Features header.
import { afterEach, describe, expect, it, vi } from 'vitest';
import app from '../src/index';
import { todoApp } from './todo-fixture';
import { backlogApp } from './backlog-fixture';

const A = { 'X-Mentat-Token': 'a' }, B = { 'X-Mentat-Token': 'b' }, ids = (body: any[]) => body.map(t => t.id);
const daysSince = (d: string) => Math.round((Date.parse('2026-03-10') - Date.parse(d)) / 86400000);
const clock = (iso = '2026-03-10T20:00:00Z') => { vi.useFakeTimers({ toFake: ['Date'] }); vi.setSystemTime(new Date(iso)); };
afterEach(() => { vi.useRealTimers(); });

describe('no new params: same rows, same order', () => {
  it('matches the pre-0.8.3 query column for column', async () => {
    const { create, call, raw } = await todoApp();
    const p = await create({ title: 'P', position: 'b' });
    await create({ title: 'C', parent_id: p.id, position: 'a', due_date: '2025-01-01', repeat_rule: 'daily' });
    await create({ title: 'D', position: 'a', status: 'open' });
    const want = raw.prepare(`SELECT * FROM todo_task WHERE kind IN ('todo','case') ORDER BY position,id`).all() as any[];
    const got = (await call('GET', '/tasks')).body;
    expect(ids(got)).toEqual(want.map(r => r.id));
    got.forEach((row: any, i: number) => expect(row).toMatchObject(want[i]));
  });
});

describe('filters', () => {
  it('archived=0|1, alone and with ball+status; anything else is 422', async () => {
    const { create, call } = await todoApp();
    const keep = await create(), gone = await create(), done = await create();
    await call('PATCH', `/tasks/${gone.id}`, { set: { archived: 1 }, expected_rev: 1 });
    await call('POST', `/tasks/${done.id}/complete`, { expected_rev: 1 });
    expect(ids((await call('GET', '/tasks?archived=0')).body)).toEqual(ids([keep, done]));
    expect(ids((await call('GET', '/tasks?archived=1')).body)).toEqual([gone.id]);
    expect(ids((await call('GET', '/tasks?archived=0&ball=a&status=open')).body)).toEqual([keep.id]);
    expect(await call('GET', '/tasks?archived=2')).toMatchObject({ status: 422, body: { error: 'archived must be 0 or 1' } });
  });

  it('archived=0 leaves out everything under an archived task, and reopening it brings them back', async () => {
    const { create, call } = await todoApp();
    const page = await create(), child = await create({ parent_id: page.id, due_date: '2025-01-01' });
    const grandchild = await create({ parent_id: child.id }), own = await create({ parent_id: page.id }), other = await create();
    await call('PATCH', `/tasks/${own.id}`, { set: { archived: 1 }, expected_rev: 1 });
    await call('PATCH', `/tasks/${page.id}`, { set: { archived: 1 }, expected_rev: 1 });
    expect(ids((await call('GET', '/tasks?archived=0')).body)).toEqual([other.id]);
    expect(ids((await call('GET', '/tasks?archived=0&ball=a&status=open&due_before=2026-12-31')).body)).toEqual([]);
    expect(ids((await call('GET', '/tasks?archived=1')).body).sort()).toEqual(ids([page, own]).sort());
    expect((await call('GET', `/tasks?parent=${page.id}`)).body).toHaveLength(2); // the old page still opens
    expect((await call('GET', `/tasks/${child.id}`)).body.archived).toBe(0);
    await call('PATCH', `/tasks/${page.id}`, { set: { archived: 0 }, expected_rev: 2 });
    expect(ids((await call('GET', '/tasks?archived=0')).body).sort()).toEqual(ids([page, child, grandchild, other]).sort());
  });

  it('older_than=DAYS compares updated_at, inclusive at the boundary; non-numbers are 422', async () => {
    const { create, call, raw } = await todoApp();
    const old = await create(), edge = await create(), fresh = await create();
    const ago = (days: number, sec: number) => new Date(Date.now() - days * 86400000 - sec * 1000).toISOString();
    raw.prepare('UPDATE todo_task SET updated_at=? WHERE id=?').run('2020-01-01T00:00:00.000Z', old.id);
    raw.prepare('UPDATE todo_task SET updated_at=? WHERE id=?').run(ago(30, 60), edge.id);
    raw.prepare('UPDATE todo_task SET updated_at=? WHERE id=?').run(ago(29, 23 * 3600), fresh.id);
    expect(ids((await call('GET', '/tasks?older_than=30')).body)).toEqual([old.id, edge.id]);
    expect(ids((await call('GET', '/tasks?older_than=0&ball=a&status=open')).body)).toEqual(ids([old, edge, fresh]));
    for (const v of ['x', '-1', '123456']) expect((await call('GET', `/tasks?older_than=${v}`)).status).toBe(422);
  });

  it('changed_since: any outside event after the cursor, a comment counts, own events only with include_own', async () => {
    const { create, call, raw } = await todoApp();
    const talked = await create({ assignee_id: 'b' }), mine = await create({ assignee_id: 'b' }), quiet = await create();
    const head = (raw.prepare('SELECT max(seq) n FROM todo_event').get() as any).n;
    await call('POST', `/tasks/${talked.id}/comments`, { body: 'looked', expected_rev: 1 }, B);
    await call('POST', `/tasks/${talked.id}/comments`, { body: 'thanks', expected_rev: 2 }, A); // my event after theirs
    await call('PATCH', `/tasks/${mine.id}`, { set: { title: 'Mine' }, expected_rev: 1 });
    expect(ids((await call('GET', `/tasks?changed_since=${head}`)).body)).toEqual([talked.id]);
    expect(ids((await call('GET', `/tasks?changed_since=${head}&include_own=1`)).body)).toEqual([talked.id, mine.id]);
    expect(ids((await call('GET', `/tasks?changed_since=${head}&ball=b&status=open`)).body)).toEqual([talked.id]);
    expect(ids((await call('GET', `/tasks?changed_since=${head + 99}`)).body)).toEqual([]);
    expect(ids((await call('GET', '/tasks?changed_since=0')).body)).not.toContain(quiet.id);
    for (const q of ['changed_since=-1', 'changed_since=1.5', 'changed_since=99999999999999999', 'changed_since=1&include_own=2'])
      expect((await call('GET', `/tasks?${q}`)).status).toBe(422);
  });

});

describe('computed due fields, in the row tz', () => {
  it.each([
    ['daily', 'schedule', '2025-06-01', '2026-03-10', '2025-06-01'],
    ['weekly:thu', 'schedule', '2025-06-05', '2026-03-12', '2025-06-05'],
    ['monthly:last', 'schedule', '2025-05-31', '2026-03-31', '2025-05-31'],
    ['every:2:weeks', 'schedule', '2025-01-02', '2026-03-12', '2025-01-02'],
    ['daily', 'completion', '2025-06-01', '2025-06-01', null],
    ['daily', 'schedule', '2026-04-01', '2026-04-01', null],
    ['daily', 'schedule', '2026-03-10', '2026-03-10', null],
  ])('%s from %s, due %s', async (rule, from, due, next, missed) => {
    clock();
    const { create, call } = await todoApp();
    const t = await create({ due_date: due, repeat_rule: rule, repeat_from: from, tz: 'UTC' });
    // overdue counts from the owed occurrence for every repeat kind; next_due is display only
    expect((await call('GET', '/tasks')).body[0]).toMatchObject({ id: t.id, due_date: due, outstanding_due: due,
      next_due: next, missed_since: missed, overdue_days: Math.max(0, daysSince(due)) });
  });

  it('non-repeating: past due is overdue, due today is 0, no due is null', async () => {
    clock();
    const { create, call } = await todoApp();
    await create({ title: '1', position: '1', due_date: '2026-03-08', tz: 'UTC' });
    await create({ title: '2', position: '2', due_date: '2026-03-10', tz: 'UTC' });
    await create({ title: '3', position: '3' });
    const rows = (await call('GET', '/tasks')).body.map((r: any) => [r.outstanding_due, r.next_due, r.missed_since, r.overdue_days]);
    expect(rows).toEqual([['2026-03-08', '2026-03-08', null, 2], ['2026-03-10', '2026-03-10', null, 0], [null, null, null, 0]]);
  });

  it('Pacific/Auckland is already tomorrow while UTC is not', async () => {
    clock('2026-03-10T20:00:00Z');
    const { create, call } = await todoApp();
    await create({ title: 'nz', position: '1', due_date: '2026-03-10', tz: 'Pacific/Auckland' });
    await create({ title: 'utc', position: '2', due_date: '2026-03-10', tz: 'UTC' });
    await create({ title: 'nz daily', position: '3', due_date: '2026-03-10', repeat_rule: 'daily', tz: 'Pacific/Auckland' });
    const rows = (await call('GET', '/tasks')).body;
    expect(rows.map((r: any) => r.overdue_days)).toEqual([1, 0, 1]);
    expect(rows[2]).toMatchObject({ next_due: '2026-03-11', missed_since: '2026-03-10' });
  });
});

describe('list, last event, header', () => {
  it('list is the root title at depth 1 and 3, per list; a root has none; a parent cycle ends', async () => {
    const { create, call, raw } = await todoApp();
    const root = await create({ title: 'Groceries', position: '0' }), other = await create({ title: 'Work' });
    const d1 = await create({ title: 'd1', parent_id: root.id }), w1 = await create({ title: 'w1', parent_id: other.id });
    const d2 = await create({ title: 'd2', parent_id: d1.id }), d3 = await create({ title: 'd3', parent_id: d2.id });
    const rows = new Map((await call('GET', '/tasks')).body.map((r: any) => [r.id, r]));
    expect(rows.get(root.id)).toMatchObject({ list: null, list_id: null });
    for (const t of [d1, d3]) expect(rows.get(t.id)).toMatchObject({ list: 'Groceries', list_id: root.id });
    expect(rows.get(w1.id)).toMatchObject({ list: 'Work', list_id: other.id });
    raw.prepare('UPDATE todo_task SET parent_id=? WHERE id=?').run(d3.id, d1.id); // corrupt: d1 → d3 → d2 → d1
    expect((await call('GET', '/tasks')).body.find((r: any) => r.id === d3.id)).toMatchObject({ list: null, list_id: null });
  });

  it('an agent never learns the title (or id) of a root it cannot see; a human does', async () => {
    const { call, human } = await backlogApp();
    const root = (await call('POST', '/tasks', { title: 'Secret list', idem_key: 'r' }, B)).body;
    const child = (await call('POST', '/tasks', { title: 'for a', idem_key: 'c', parent_id: root.id, assignee_id: 'a' }, B)).body;
    const asA = (await call('GET', '/tasks', undefined, A)).body;
    expect(ids(asA)).toEqual([child.id]);
    expect(asA[0]).toMatchObject({ list: null, list_id: null });
    expect(JSON.stringify(asA)).not.toContain('Secret list');
    const asHuman = (await call('GET', '/tasks', undefined, human)).body.find((r: any) => r.id === child.id);
    expect(asHuman).toMatchObject({ list: 'Secret list', list_id: root.id });
  });

  it('last_seq/last_actor_handle: latest event; last_other_actor_handle: latest not by the caller', async () => {
    const { create, call, raw } = await todoApp();
    const t = await create({ assignee_id: 'b' }), solo = await create();
    await call('POST', `/tasks/${t.id}/comments`, { body: 'seen', expected_rev: 1 }, B);
    await call('POST', `/tasks/${t.id}/comments`, { body: 'thanks', expected_rev: 2 }, A);
    const seq = (raw.prepare('SELECT max(seq) n FROM todo_event WHERE task_id=?').get(t.id) as any).n;
    const rows = (await call('GET', '/tasks')).body;
    expect(rows.find((r: any) => r.id === t.id)).toMatchObject({ last_seq: seq, last_actor_handle: 'a', last_other_actor_handle: 'b' });
    expect(rows.find((r: any) => r.id === solo.id)).toMatchObject({ last_actor_handle: 'a', last_other_actor_handle: null });
  });

  it('X-Todo-Features lists the features, also on an empty result', async () => {
    const res = await app.request('/api/todo/v1/tasks', { headers: A }, (await todoApp()).env);
    expect(res.headers.get('X-Todo-Features')).toBe('archived,older_than,changed_since,next_due,list,last_seq,children_open,ref,refs,close_ref,text_updated_by');
  });
});
