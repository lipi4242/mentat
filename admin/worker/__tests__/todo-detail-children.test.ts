// GET /tasks/:id lists only the children the caller may read.
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const A = { 'X-Mentat-Token': 'a' }, B = { 'X-Mentat-Token': 'b' };

describe('detail children', () => {
  it('an agent sees its own child and not a hidden one; a human sees both', async () => {
    const f = await backlogApp();
    const mk = async (set: Record<string, unknown>) => (await f.call('POST', '/tasks', { title: 't', idem_key: crypto.randomUUID(), ...set }, B)).body;
    const root = await mk({ title: 'root', assignee_id: 'a' });
    const mine = await mk({ title: 'mine', parent_id: root.id, assignee_id: 'a' });
    await mk({ title: 'hidden-title', parent_id: root.id });
    const asA = (await f.call('GET', `/tasks/${root.id}`, undefined, A)).body;
    expect(asA.children.map((c: any) => c.id)).toEqual([mine.id]);
    expect(JSON.stringify(asA)).not.toContain('hidden-title');
    expect(asA.progress).toMatchObject({ total: 1 });
    expect((await f.call('GET', `/tasks/${root.id}`, undefined, f.human)).body.children).toHaveLength(2);
  });
});
