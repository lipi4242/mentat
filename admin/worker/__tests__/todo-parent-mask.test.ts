// A parent the caller cannot read must not leave through any answer, and must not be told apart
// from a parent that does not exist.
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const B = { 'X-Mentat-Token': 'b' }, C = { 'X-Mentat-Token': 'c' };

async function world() {
  const app = await backlogApp();
  const parent = (await app.call('POST', '/tasks', { title: 'Private parent', idem_key: 'p' }, B)).body;
  const kid = (await app.call('POST', '/tasks', { title: 'Shared child', idem_key: 'k', parent_id: parent.id, assignee_id: 'c' }, B)).body;
  return { ...app, parent, kid };
}

describe('an unreadable parent_id', () => {
  it('is null in write answers, the 409 current row and the change feed', async () => {
    const { call, parent, kid } = await world();
    expect((await call('GET', `/tasks/${kid.id}`, undefined, C)).body.parent_id).toBeNull();
    const comment = await call('POST', `/tasks/${kid.id}/comments`, { body: 'hi', expected_rev: kid.rev }, C);
    expect(comment.status).toBe(200);
    expect(comment.body.parent_id).toBeNull();
    const stale = await call('POST', `/tasks/${kid.id}/comments`, { body: 'hi', expected_rev: -1 }, C);
    expect(stale.status).toBe(409);
    expect(stale.body.current.parent_id).toBeNull();
    const feed = JSON.stringify((await call('GET', '/changes?for=c', undefined, C)).body);
    expect(feed).not.toContain(parent.id);
    // The author still sees it.
    expect((await call('GET', `/tasks/${kid.id}`, undefined, B)).body.parent_id).toBe(parent.id);
  });

  it('is hidden on the item list', async () => {
    const { call, item, act, as } = await backlogApp();
    const parent = await item({ title: 'Parent item' });
    const kid = await item({ title: 'Child item', parent: parent.id });
    expect((await act(kid.id, 'issue', { dev: 'c' })).status).toBe(200);
    const rows = (await call('GET', '/items', undefined, as('c'))).body;
    const mine = (Array.isArray(rows) ? rows : rows.items).find((r: any) => r.id === kid.id);
    expect(mine.parent_id).toBeNull();
  });

  it('answers creating under or moving to it like a parent that does not exist', async () => {
    const { call, parent, kid } = await world();
    const make = (p: string) => call('POST', '/tasks', { title: 'x', idem_key: `i-${p}`, parent_id: p }, C);
    const hidden = await make(parent.id), missing = await make('nope');
    expect(hidden.status).toBe(422);
    expect(hidden.body).toEqual(missing.body);
    const move = (p: string) => call('POST', `/tasks/${kid.id}/move`, { parent_id: p, expected_rev: kid.rev }, C);
    const [h, m] = [await move(parent.id), await move('nope')];
    expect(h.status).toBe(m.status);
    expect(h.body).toEqual(m.body);
  });
});
