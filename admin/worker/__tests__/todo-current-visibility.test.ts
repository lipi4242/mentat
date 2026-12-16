// A stale-revision answer must not hand over a row the caller cannot read: an invisible id
// answers exactly like a missing one, whatever the revision the caller sends.
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const C = { 'X-Mentat-Token': 'c' };
const STALE = { expected_rev: -1 };

async function world() {
  const app = await backlogApp();
  const task = (await app.call('POST', '/tasks', { title: 'Secret plan', description: 'private words', idem_key: 'sec' }, { 'X-Mentat-Token': 'b' })).body;
  const item = await app.item({ title: 'Secret item' });
  const ac = (await app.get(item.id)).acs[0];
  const link = (await app.call('POST', `/items/${item.id}/links`, { kind: 'url', url: 'https://example.com/x', expected_rev: item.rev }, app.as('a'))).body;
  return { ...app, task, item, ac, link };
}

describe('stale revision on an invisible id', () => {
  it('every task route answers as if the task did not exist', async () => {
    const { call, task } = await world();
    const routes: [string, string, Record<string, unknown>][] = [
      ['POST', 'complete', {}], ['PATCH', '', { set: { title: 'x' } }], ['POST', 'comments', { body: 'hi' }],
      ['POST', 'handback', { note: 'n' }], ['POST', 'labels', { label_ids: [] }], ['POST', 'deps', { depends_on_id: task.id }],
      ['POST', 'move', { parent_id: null }], ['POST', 'review', {}], ['POST', 'confirm', {}], ['POST', 'refs', { add: [{ kind: 'url', value: 'https://x' }] }],
    ];
    for (const [method, tail, extra] of routes) {
      const res = await call(method, `/tasks/${task.id}${tail ? `/${tail}` : ''}`, { ...extra, ...STALE }, C);
      const text = JSON.stringify(res.body);
      expect([method, tail, res.status]).toEqual([method, tail, 404]);
      expect(text).not.toContain('Secret plan');
      expect(text).not.toContain('private words');
      const missing = await call(method, `/tasks/nope${tail ? `/${tail}` : ''}`, { ...extra, ...STALE }, C);
      expect(res.body).toEqual(missing.body);
    }
  });

  it('every item route answers as if the item did not exist', async () => {
    const { call, item, ac, link } = await world();
    const routes: [string, string, Record<string, unknown>][] = [
      ['PATCH', `/items/${item.id}`, { set: { title: 'x' } }],
      ...['issue', 'take', 'hold', 'drop', 'handback', 'submit', 'accept', 'reject'].map(v => ['POST', `/items/${item.id}/${v}`, {}] as [string, string, Record<string, unknown>]),
      ['POST', `/items/${item.id}/acs`, { text: 'AC' }], ['POST', `/items/${item.id}/links`, { kind: 'url', url: 'https://example.com/y' }],
      ['PATCH', `/acs/${ac.id}`, { text: 'AC' }], ['POST', `/acs/${ac.id}/remove`, {}], ['POST', `/links/${link.id}/remove`, {}],
    ];
    for (const [method, path, extra] of routes) {
      const res = await call(method, path, { ...extra, ...STALE }, C);
      expect([method, path, res.status]).toEqual([method, path, 404]);
      expect(JSON.stringify(res.body)).not.toContain('Secret item');
    }
  });

  it('a visible task still reports its own revision conflict', async () => {
    const { call, task } = await world();
    const res = await call('POST', `/tasks/${task.id}/complete`, STALE, { 'X-Mentat-Token': 'b' });
    expect(res.status).toBe(409);
    expect(res.body.current.title).toBe('Secret plan');
  });
});
