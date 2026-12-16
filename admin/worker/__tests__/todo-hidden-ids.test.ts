// Ids of tasks the caller cannot read (parent_id, deps) do not ride along on rows it can read.
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const A = { 'X-Mentat-Token': 'a' }, B = { 'X-Mentat-Token': 'b' };

async function setup() {
  const f = await backlogApp();
  const mk = async (set: Record<string, unknown>) => (await f.call('POST', '/tasks', { title: 't', idem_key: crypto.randomUUID(), ...set }, B)).body;
  const parent = await mk({}), mine = await mk({ parent_id: parent.id, assignee_id: 'a' });
  const hiddenDep = await mk({}), shownDep = await mk({ assignee_id: 'a' });
  for (const dep of [hiddenDep, shownDep]) await f.call('POST', `/tasks/${mine.id}/deps`, { depends_on_id: dep.id, expected_rev: (await f.call('GET', `/tasks/${mine.id}`, undefined, B)).body.rev }, B);
  return { ...f, parent, mine, hiddenDep, shownDep };
}

describe('ids of hidden tasks', () => {
  it('detail: an unreadable parent is null and an unreadable dependency is absent', async () => {
    const { call, human, parent, mine, hiddenDep, shownDep } = await setup();
    const asA = (await call('GET', `/tasks/${mine.id}`, undefined, A)).body;
    expect(asA.parent_id).toBeNull();
    expect(asA.deps).toEqual([{ depends_on_id: shownDep.id }]);
    const asHuman = (await call('GET', `/tasks/${mine.id}`, undefined, human)).body;
    expect(asHuman.parent_id).toBe(parent.id);
    expect(asHuman.deps).toHaveLength(2);
    expect(JSON.stringify(asA)).not.toContain(hiddenDep.id);
  });

  it('list: an unreadable parent is null on the row', async () => {
    const { call, mine } = await setup();
    const row = (await call('GET', '/tasks', undefined, A)).body.find((r: any) => r.id === mine.id);
    expect(row.parent_id).toBeNull();
  });
});

describe('POST /tasks/:id/deps existence probe', () => {
  it('an unreadable task and a missing id give the identical response, for add and remove', async () => {
    const f = await backlogApp();
    const mk = async (set: Record<string, unknown>, h: Record<string, string>) => (await f.call('POST', '/tasks', { title: 't', idem_key: crypto.randomUUID(), ...set }, h)).body;
    const mine = await mk({}, A), hidden = await mk({}, B), missing = '01JAB6Z9Q3M8K7T2V5W4X1Y0RS';
    for (const remove of [false, true]) {
      const rev = (await f.call('GET', `/tasks/${mine.id}`, undefined, A)).body.rev;
      const probe = (id: string) => f.call('POST', `/tasks/${mine.id}/deps`, { depends_on_id: id, remove, expected_rev: rev }, A);
      const [gone, secret] = [await probe(missing), await probe(hidden.id)];
      expect(gone.status).toBe(422);
      expect(secret).toEqual(gone);
    }
  });
});
