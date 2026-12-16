// progress counts only the descendants the caller may read; a hidden child changes nothing
// (neither the counts nor the fact that there is one).
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const A = { 'X-Mentat-Token': 'a' }, B = { 'X-Mentat-Token': 'b' };

async function tree() {
  const f = await backlogApp();
  const mk = async (set: Record<string, unknown>) => (await f.call('POST', '/tasks', { title: 't', idem_key: crypto.randomUUID(), ...set }, B)).body;
  const root = await mk({ assignee_id: 'a' });
  const mine = await mk({ parent_id: root.id, assignee_id: 'a' }), hidden1 = await mk({ parent_id: root.id }), hidden2 = await mk({ parent_id: root.id });
  await f.call('POST', `/tasks/${hidden1.id}/complete`, { expected_rev: 1 }, B);
  await f.call('POST', `/tasks/${hidden2.id}/complete`, { expected_rev: 1 }, B);
  return { ...f, root, mine };
}

describe('progress and visibility', () => {
  it('an agent counts only the children it can read; a human counts all', async () => {
    const { call, human, root } = await tree();
    const list = (await call('GET', '/tasks', undefined, A)).body.find((r: any) => r.id === root.id);
    expect(list.progress).toEqual({ done: 0, total: 1, percent: 0 });
    expect((await call('GET', `/tasks/${root.id}`, undefined, A)).body.progress).toEqual({ done: 0, total: 1, percent: 0 });
    expect((await call('GET', `/tasks/${root.id}`, undefined, human)).body.progress).toEqual({ done: 2, total: 3, percent: 67 });
  });

  it('a task whose children are all hidden has no progress for that agent', async () => {
    const { call, human } = await backlogApp();
    const root = (await call('POST', '/tasks', { title: 'r', idem_key: 'r', assignee_id: 'a' }, B)).body;
    await call('POST', '/tasks', { title: 'c', idem_key: 'c', parent_id: root.id }, B);
    expect((await call('GET', `/tasks/${root.id}`, undefined, A)).body.progress).toBeNull();
    expect((await call('GET', `/tasks/${root.id}`, undefined, human)).body.progress).toEqual({ done: 0, total: 1, percent: 0 });
  });
});
