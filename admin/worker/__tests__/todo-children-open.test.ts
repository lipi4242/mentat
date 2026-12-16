// children_open: direct children still open, whether or not the caller can read them.
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const A = { 'X-Mentat-Token': 'a' }, B = { 'X-Mentat-Token': 'b' };

describe('children_open', () => {
  it('an open child whose subtree is done still counts; done and dropped children do not', async () => {
    const f = await backlogApp();
    const mk = async (set: Record<string, unknown>) => (await f.call('POST', '/tasks', { title: 't', idem_key: crypto.randomUUID(), assignee_id: 'a', ...set }, B)).body;
    const root = await mk({}), open = await mk({ parent_id: root.id }), done = await mk({ parent_id: root.id }), dropped = await mk({ parent_id: root.id });
    const grand = await mk({ parent_id: open.id });
    await f.call('POST', `/tasks/${grand.id}/complete`, { expected_rev: 1 }, B);
    await f.call('POST', `/tasks/${done.id}/complete`, { expected_rev: 1 }, B);
    await f.call('PATCH', `/tasks/${dropped.id}`, { expected_rev: 1, set: { status: 'dropped' } }, B);
    const row = (await f.call('GET', '/tasks', undefined, A)).body.find((r: any) => r.id === root.id);
    expect(row.children_open).toBe(1);
    expect(row.progress).toMatchObject({ done: 2, total: 2 })   // the open child's leaf and the done child: done == total, yet one child is open;
    expect((await f.call('GET', `/tasks/${root.id}`, undefined, A)).body.children_open).toBe(1);
    expect((await f.call('GET', `/tasks/${grand.id}`, undefined, A)).body.children_open).toBe(0);
  });

  it('counts an open child the caller cannot read, and exposes only the number', async () => {
    const f = await backlogApp();
    const root = (await f.call('POST', '/tasks', { title: 'r', idem_key: 'r', assignee_id: 'a' }, B)).body;
    await f.call('POST', '/tasks', { title: 'secret', idem_key: 'c', parent_id: root.id }, B);
    const body = (await f.call('GET', '/tasks', undefined, A)).body;
    expect(body).toHaveLength(1);
    expect(body[0]).toMatchObject({ id: root.id, children_open: 1, progress: null });
    expect(JSON.stringify(body)).not.toContain('secret');
  });
});
