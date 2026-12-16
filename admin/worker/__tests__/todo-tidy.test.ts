// todo-tidy (design §2.6): planner on a seeded SQLite (real migrations); apply via d1.mjs's queryMany shape.
import { describe, it, expect } from 'vitest';
import { makeDb } from './helpers';
// The script libs ship without .d.mts; a non-literal specifier keeps them `any` for tsc.
const [{ buildPlan, normTitle }, { applyPlan, loadSnapshot }] = await Promise.all(['todo-tidy-plan', 'todo-tidy-apply'].map((f) => import(`../scripts/lib/${f}.mjs`)));

function seed(only?: (file: string) => boolean) {
  const { raw } = makeDb(only);
  const query = async (sqls: string[]) => sqls.map((s) => { const st = raw.prepare(s); return st.reader ? (st.all() as Record<string, unknown>[]) : (st.run(), []); });
  const tok = raw.prepare(`INSERT INTO agent_token (id,label,token_hash,scopes,expires_at) VALUES (?,?,?,?,'2999-01-01')`);
  tok.run('k1', 'importer', 'h1', 'todo:write todo:import'); tok.run('k2', 'bot', 'h2', 'todo:write');
  const pr = raw.prepare(`INSERT INTO todo_principal (id,kind,handle,display_name,auth_email,agent_token_id,created_by,idem_key) VALUES (?,?,?,?,?,?,'fx',?)`);
  pr.run('p_alice', 'human', 'alice', 'Alice', 'alice@example.com', null, 'a'); pr.run('p_bob', 'human', 'bob', 'Bob', 'bob@example.com', null, 'b');
  pr.run('p_imp', 'agent', 'importer', 'Imp', null, 'k1', 'i'); pr.run('p_bot', 'agent', 'bot', 'Bot', null, 'k2', 'o');
  let n = 0;
  const task = (title: string, o: Record<string, unknown> = {}) => {
    const id = `T${String(++n).padStart(25, '0')}`, r = { parent_id: null, owner_id: 'p_alice', created_at: `2026-01-${String(n).padStart(2, '0')}`, kind: 'todo', status: 'open', description: null, repeat_rule: null, due_date: null, ...o };
    raw.prepare(`INSERT INTO todo_task (id,parent_id,position,title,description,status,kind,due_date,repeat_rule,owner_id,idem_key,created_at,created_by,updated_at,updated_by)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`).run(id, r.parent_id, `P${String(n).padStart(3, '0')}`, title, r.description, r.status, r.kind, r.due_date, r.repeat_rule, r.owner_id, id, r.created_at, r.owner_id, r.created_at, r.owner_id);
    return id;
  };
  const events = (id: string, k: number) => { for (let i = 0; i < k; i++) raw.prepare(`INSERT INTO todo_event (op_id,task_id,at,actor_id,kind,diff_json,recipients_json) VALUES (?,?,'x','p_alice','created','{}','[]')`).run(`${id}-${i}-${Math.random()}`, id); };
  const get = (id: string) => raw.prepare('SELECT * FROM todo_task WHERE id = ?').get(id) as Record<string, any>;
  const count = (sql: string) => (raw.prepare(`SELECT count(*) AS n FROM ${sql}`).get() as { n: number }).n;
  const plan = async (o: Record<string, unknown> = {}) => buildPlan(await loadSnapshot(query), { today: '2026-12-14', ...o });
  const apply = (p: unknown, actor = 'bob', backup = async () => {}) => applyPlan(query, p, { actor, backup });
  return { raw, query, task, events, get, count, plan, apply };
}
describe('todo-tidy plan', () => {
  it('normalizes case, emoji and punctuation, and never groups emoji-only titles', () => {
    expect(normTitle('🚀 Launch!!  the  Ship')).toBe(normTitle('launch the ship 🎉'));
    expect(normTitle('Öntözés, kert')).toBe('öntözés kert');
    expect(normTitle('🎉')).toBe('');
  });
  it('T1: strips a prefix, merges into the existing list, archives the empty header; plan mode writes nothing', async () => {
    const t = seed();
    const pre = t.task('X: Shop'), a = t.task('milk', { parent_id: pre }), b = t.task('bread', { parent_id: pre });
    const shop = t.task('Shop'), c = t.task('eggs', { parent_id: shop });
    const gar = t.task('X: Garden'); t.task('weed', { parent_id: gar });
    const snapshot = JSON.stringify(t.raw.prepare('SELECT * FROM todo_task ORDER BY id').all());
    const p = await t.plan({ stripPrefix: ['X: '] });
    expect(JSON.stringify(t.raw.prepare('SELECT * FROM todo_task ORDER BY id').all())).toBe(snapshot);
    expect(t.count('todo_event')).toBe(0);
    expect(p.actions.every((x: any) => x.rule === 'T1' && 'rev' in x && 'before' in x && 'after' in x)).toBe(true);
    const r = await t.apply(p);
    expect(r.skipped).toEqual([]);
    expect([t.get(a).parent_id, t.get(b).parent_id, t.get(c).parent_id]).toEqual([shop, shop, shop]);
    expect(t.get(a).position > t.get(c).position && t.get(b).position > t.get(a).position).toBe(true);
    expect(t.get(pre).archived).toBe(1);
    expect(t.get(gar).title).toBe('Garden');
    expect(t.count(`todo_event WHERE kind = 'tidy_list' AND actor_id = 'p_bob'`)).toBe(r.applied.length);
    expect((await t.plan({ stripPrefix: ['X: '] })).actions).toEqual([]);
  });
  it('T1+T2: twin roots from a double import, 3 duplicate children each, end as one list of 3', async () => {
    const t = seed();
    const twinA = t.task('Inbox 📥'), twinB = t.task('inbox');
    t.events(twinB, 2);
    for (const root of [twinA, twinB]) for (const title of ['Call bob', 'Pay rent!', '🚀 Launch']) t.task(title, { parent_id: root });
    const p = await t.plan();
    expect(p.actions.filter((x: any) => x.rule === 'T2')).toHaveLength(3);
    expect((await t.apply(p)).skipped).toEqual([]);
    expect(t.get(twinA).archived).toBe(1);
    expect(t.count(`todo_task WHERE parent_id = '${twinB}' AND archived = 0`)).toBe(3);
    expect(t.count(`todo_comment WHERE body LIKE 'duplicate of T%'`)).toBe(3);
    expect((await t.plan()).actions).toEqual([]);
  });
  it('T2: keeps the duplicate with most events, then the oldest', async () => {
    const t = seed();
    const list = t.task('List'), old = t.task('Pay', { parent_id: list }), busy = t.task('pay', { parent_id: list });
    t.events(busy, 3); t.events(old, 1);
    const x = t.task('Call', { parent_id: list }), y = t.task('call', { parent_id: list });
    const archived = (await t.plan()).actions.filter((a: any) => a.rule === 'T2').map((a: any) => [a.id, a.comment]);
    expect(archived).toEqual([[old, `duplicate of ${busy}`], [y, `duplicate of ${x}`]]);
  });
  it('T3 only reports: a long-missed repeating row and an open row under a done parent', async () => {
    const t = seed();
    const rep = t.task('Water', { due_date: '2026-10-01', repeat_rule: 'daily' });
    const done = t.task('Old', { status: 'done' }), orphan = t.task('left', { parent_id: done });
    const p = await t.plan();
    expect(p.actions).toEqual([]);
    expect(p.report.map((r: any) => r.id).sort()).toEqual([rep, orphan].sort());
  });
  it('T4: only an explicit --set-pm sets the project PM; no item is reassigned, explicit PMs are reported', async () => {
    const t = seed();
    t.raw.exec(`INSERT INTO backlog_project (id,prefix,name,created_by,idem_key) VALUES ('pj','ARA','Ara','p_alice','x')`);
    const imp = t.task('Imported', { kind: 'item', owner_id: 'p_imp' }), own = t.task('Mine', { kind: 'item' });
    t.raw.exec(`INSERT INTO backlog_item (task_id,project_id,number) VALUES ('${imp}','pj',1), ('${own}','pj',2)`);
    const none = await t.plan();
    expect([none.actions, none.report]).toEqual([[], []]);
    await expect(t.plan({ setPm: ['NOPE=bob'] })).rejects.toThrow(/NOPE/);
    const p = await t.plan({ setPm: ['ARA=bob'] });
    expect(p.report).toEqual([expect.objectContaining({ rule: 'T4', id: own })]);
    const r = await t.apply(p);
    expect(r.applied).toHaveLength(1);
    expect(t.raw.prepare(`SELECT default_pm_id FROM backlog_project`).get()).toEqual({ default_pm_id: 'p_bob' });
    expect([t.get(imp).owner_id, t.get(own).owner_id]).toEqual(['p_imp', 'p_alice']);
    expect(t.count(`todo_event WHERE kind = 'tidy_pm' AND task_id IS NULL`)).toBe(1);
    expect((await t.plan({ setPm: ['ARA=bob'] })).actions).toEqual([]);
  });
  it('T5: nothing when the database predates todo_ref (no 0403)', async () => {
    const t = seed((f) => !f.startsWith('0403_'));
    t.task('Case', { description: 'see brain: notes/cases/a.md' });
    expect(t.count(`sqlite_master WHERE name = 'todo_ref'`)).toBe(0);
    expect((await t.plan()).actions).toEqual([]);
  });
  it('T5: with the real 0403 todo_ref, proposes and applies brain refs from the description', async () => {
    const t = seed();
    const id = t.task('Case', { description: 'see brain: notes/cases/a.md and brain: ../x.md' });
    const p = await t.plan();
    expect(p.actions.map((a: any) => a.ref)).toEqual([{ kind: 'brain', value: 'notes/cases/a.md' }]);
    await t.apply(p);
    expect(t.raw.prepare('SELECT task_id, kind, value FROM todo_ref').all()).toEqual([{ task_id: id, kind: 'brain', value: 'notes/cases/a.md' }]);
    expect(t.get(id).description).toContain('brain: notes/cases/a.md');
    expect((await t.plan()).actions).toEqual([]);
  });
});

describe('todo-tidy apply', () => {
  it('skips an action whose row moved since the plan, and the actions chained on it', async () => {
    const t = seed();
    const twinA = t.task('Inbox'), twinB = t.task('inbox'); t.events(twinB, 1);
    const moved = t.task('Pay', { parent_id: twinA }); t.task('pay', { parent_id: twinB });
    const p = await t.plan();
    t.raw.exec(`UPDATE todo_task SET rev = rev + 1 WHERE id = '${moved}'`);
    const r = await t.apply(p);
    expect(r.skipped.map((a: any) => a.id)).toEqual([moved, twinA]); // the header still holds a child
    expect([t.get(moved).parent_id, t.get(twinA).archived]).toEqual([twinA, 0]);
    expect(t.count(`todo_event WHERE task_id = '${moved}'`)).toBe(0);
  });
  it('refuses an agent or unknown actor before the backup; takes the backup before any write', async () => {
    const t = seed();
    const a = t.task('Inbox'); t.task('x', { parent_id: a }); const b = t.task('inbox'); t.task('y', { parent_id: b });
    const p = await t.plan();
    let backups = 0;
    await expect(t.apply(p, 'bot', async () => { backups++; })).rejects.toThrow(/agent/);
    await expect(t.apply(p, 'nobody', async () => { backups++; })).rejects.toThrow(/no such principal/);
    expect(backups).toBe(0);
    await t.apply(p, 'alice', async () => { backups++; expect(t.count('todo_event')).toBe(0); });
    expect(backups).toBe(1);
  });
  it('refuses a tampered plan (unknown column or rule) before writing', async () => {
    const t = seed();
    const bad = { schema: 'mentat.todo-tidy/1', actions: [{ rule: 'T1', id: 'T1', rev: 1, before: {}, after: { 'rev = 9, title': 'x' } }] };
    await expect(t.apply(bad)).rejects.toThrow(/field/);
    await expect(t.apply({ ...bad, actions: [{ ...bad.actions[0], rule: 'T3', after: {} }] })).rejects.toThrow(/rule/);
    await expect(t.apply({ ...bad, actions: [{ ...bad.actions[0], after: { owner_id: 'p_bob' } }] })).rejects.toThrow(/field/);
    expect(t.count('todo_event')).toBe(0);
  });
});
