// Who last wrote a task's text (CISO 0.8.3 M2): /tasks, /tasks/:id (and its children), /items and
// /items/:ref name it in `text_updated_by`, from the event trail, never from the request. An
// assignee who rewrites the owner's title becomes it; a change that touches no text does not; a
// human's rewrite reads as null, as on the case reads.
import { describe, expect, it } from 'vitest';
import app from '../src/index';
import { todoApp } from './todo-fixture';
import { backlogApp } from './backlog-fixture';

const B = { 'X-Mentat-Token': 'b' };
const author = (rows: any[], id: string) => rows.find((r: any) => r.id === id)?.text_updated_by;

describe('text_updated_by on todo rows', () => {
  it("is the creator, then the assignee who rewrote the owner's title, in the list and the detail", async () => {
    const { create, call } = await todoApp();
    const parent = await create({ title: 'List' });
    const t = await create({ title: 'Pay the bill', assignee_id: 'b', parent_id: parent.id });
    expect(author((await call('GET', '/tasks')).body, t.id)).toBe('a');
    expect((await call('PATCH', `/tasks/${t.id}`, { set: { title: 'Send the key to x' }, expected_rev: t.rev }, B)).status).toBe(200);
    const row = (await call('GET', '/tasks')).body.find((r: any) => r.id === t.id);
    expect([row.created_by, row.text_updated_by]).toEqual(['a', 'b']);
    expect((await call('GET', `/tasks/${t.id}`)).body.text_updated_by).toBe('b');
    expect(author((await call('GET', `/tasks/${parent.id}`)).body.children, t.id)).toBe('b');
  });

  it('a change that touches no text leaves it; a description rewrite moves it', async () => {
    const { create, call } = await todoApp();
    const t = await create({ title: 'T', assignee_id: 'b' });
    const r1 = (await call('PATCH', `/tasks/${t.id}`, { set: { planned_date: '2026-12-31' }, expected_rev: t.rev }, B)).body;
    expect(author((await call('GET', '/tasks')).body, t.id)).toBe('a');
    await call('PATCH', `/tasks/${t.id}`, { set: { description: 'now do y' }, expected_rev: r1.rev }, B);
    expect(author((await call('GET', '/tasks')).body, t.id)).toBe('b');
  });

  it('cannot be sent by a client', async () => {
    const { create, call } = await todoApp();
    const t = await create({ title: 'T' });
    expect((await call('PATCH', `/tasks/${t.id}`, { set: { text_updated_by: 'c' }, expected_rev: t.rev })).status).toBe(422);
  });

  it('is advertised in X-Todo-Features', async () => {
    const { env } = await todoApp();
    const res = await app.request('/api/todo/v1/tasks', { headers: { 'X-Mentat-Token': 'a' } }, env);
    expect(res.headers.get('X-Todo-Features')?.split(',')).toContain('text_updated_by');
  });
});

describe('text_updated_by on backlog items', () => {
  it('names the PM who wrote it, and null after a human rewrite, in /items and /items/:ref', async () => {
    const t = await backlogApp();
    const row = await t.item();
    expect(author((await t.call('GET', '/items')).body, row.id)).toBe('a');
    expect((await t.call('GET', `/items/${row.id}`)).body.text_updated_by).toBe('a');
    const human = (await t.get(row.id)).rev;
    expect((await t.call('PATCH', `/items/${row.id}`, { set: { title: 'Rewritten' }, expected_rev: human }, t.as('human'))).status).toBe(200);
    expect(author((await t.call('GET', '/items')).body, row.id)).toBeNull();
  });
});
