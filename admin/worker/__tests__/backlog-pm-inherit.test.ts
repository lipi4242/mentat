import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

// Agents: a, b, c. `c` is the importer; `a` becomes the project default PM after the import.
const payload = (n: number) => ({ ext_ref: `linear:u${n}`, project: 'APP', number: n, title: `Issue ${n}`, priority: 2, estimate: 1,
  stage: 'draft', dev: null, archived: false, created_at: '2026-01-01T00:00:00Z', idem_key: `imp:${n}`,
  acs: [{ source_id: `linear:u${n}:ac:1`, text: 'works' }] });
async function setup() {
  const t = await backlogApp();
  t.raw.prepare("UPDATE agent_token SET scopes = 'todo:write todo:import' WHERE id = 'c'").run();
  const c = { 'X-Mentat-Token': 'c' };
  await t.call('POST', '/projects', { prefix: 'APP', name: 'Apps', idem_key: 'app' }, c);
  const imported = async (n: number) => t.get((await t.call('POST', '/items/import', payload(n), c)).body.key.toLowerCase());
  const setPm = (id: string | null) => t.raw.prepare('UPDATE backlog_project SET default_pm_id = ? WHERE prefix = ?').run(id, 'APP');
  const drop = async (id: string, who: string) => t.call('POST', `/items/${id}/drop`, { expected_rev: (await t.get(id)).rev, note: 'x' }, t.as(who));
  return { ...t, setPm, imported, drop };
}

describe('project default PM inheritance', () => {
  it('lets the default PM drop and hold an item imported by the importer', async () => {
    const t = await setup();
    const one = await t.imported(1), two = await t.imported(2);
    expect(one.owner_id).toBe('c');
    t.setPm('a');
    expect((await t.drop(one.id, 'a')).status).toBe(200);
    expect((await t.act(two.id, 'hold', { note: 'w' }, 'a')).status).toBe(200);
  });
  it('lets the default PM accept an importer-owned item in review', async () => {
    const t = await setup();
    const row = await t.imported(1);
    t.setPm('a');
    expect((await t.act(row.id, 'issue', { dev: 'b' }, 'a')).status).toBe(200);
    expect((await t.act(row.id, 'take', {}, 'b')).status).toBe(200);
    expect((await t.submit(row.id)).status).toBe(200);
    expect((await t.act(row.id, 'accept', { checks: await t.checks(row.id) }, 'a')).status).toBe(200);
  });
  it('refuses a non-PM agent on an importer-owned item', async () => {
    const t = await setup();
    const row = await t.imported(1);
    t.setPm('a');
    expect((await t.drop(row.id, 'b')).status).toBe(404);
  });
  it('refuses the default PM on an explicitly set PM, even one holding todo:import now', async () => {
    const t = await setup();
    const row = await t.imported(1);
    t.setPm('a');
    t.raw.prepare('UPDATE todo_task SET owner_id = ? WHERE id = ?').run('b', row.id);
    expect((await t.drop(row.id, 'a')).status).toBe(403);
    // an item merely owned by a principal that holds todo:import is not importer-owned without the import event
    const plain = await t.at('draft');
    t.raw.prepare('UPDATE todo_task SET owner_id = ? WHERE id = ?').run('c', plain.id);
    expect((await t.drop(plain.id, 'a')).status).toBe(403);
  });
  it('does not inherit an item the importer principal created by hand (no import event)', async () => {
    const t = await setup();
    const row = await t.item({ project: 'APP' }, 'c');
    expect(row.owner_id).toBe('c');
    t.setPm('a');
    expect((await t.drop(row.id, 'a')).status).toBe(403);
  });
  it('refuses the default PM once the importer item is reassigned to a regular agent', async () => {
    const t = await setup();
    const row = await t.imported(1);
    t.setPm('a');
    t.raw.prepare('UPDATE todo_task SET owner_id = ? WHERE id = ?').run('b', row.id);
    expect((await t.drop(row.id, 'a')).status).toBe(403);
  });
  it('refuses the default PM on an item created by someone else and reassigned to the importer', async () => {
    const t = await setup();
    const row = await t.at('draft');
    t.setPm('a');
    t.raw.prepare('UPDATE todo_task SET owner_id = ? WHERE id = ?').run('c', row.id);
    expect((await t.drop(row.id, 'a')).status).toBe(403);
  });
  it('stops inheriting when the importer token loses todo:import', async () => {
    const t = await setup();
    const row = await t.imported(1);
    t.setPm('a');
    t.raw.prepare("UPDATE agent_token SET scopes = 'todo:write' WHERE id = 'c'").run();
    expect((await t.drop(row.id, 'a')).status).toBe(403);
  });
  it.each(['drop', 'reject', 'edit', 'ac-edit'])('the default PM can %s on an importer-owned item', async verb => {
    const t = await setup();
    const row = await t.imported(1);
    t.setPm('a');
    if (verb === 'reject') {
      await t.act(row.id, 'issue', { dev: 'b' }, 'a'); await t.act(row.id, 'take', {}, 'b'); await t.submit(row.id);
      const res = await t.act(row.id, 'reject', { checks: await t.checks(row.id, false), note: 'n' }, 'a');
      return expect(res.status).toBe(200);
    }
    const rev = (await t.get(row.id)).rev;
    const res = verb === 'drop' ? await t.drop(row.id, 'a')
      : verb === 'edit' ? await t.call('PATCH', `/items/${row.id}`, { set: { title: 'New' }, expected_rev: rev }, t.as('a'))
      : await t.call('PATCH', `/acs/${row.acs[0].id}`, { text: 'works better', expected_rev: rev }, t.as('a'));
    expect(res.status).toBe(200);
  });
  it('without a default PM, importer-owned items stay with the importer', async () => {
    const t = await setup();
    const row = await t.imported(1);
    expect((await t.drop(row.id, 'a')).status).toBe(404);
    expect((await t.drop(row.id, 'c')).status).toBe(200);
  });
});
