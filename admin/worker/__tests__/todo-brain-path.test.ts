// A brain pointer is a repo-relative .md note: the same rule for todo refs, a todo case's brain_ref,
// the cases plugin and the tidy script.
import { describe, expect, it } from 'vitest';
import { todoApp } from './todo-fixture';
import { insideRepo } from '../src/lib/repo-path.mjs';

const { buildPlan } = await import(`../scripts/lib/${'todo-tidy-plan'}.mjs`);

const BAD = ['../x.md', 'a/../x.md', '/etc/x.md', '~/notes.md', 'C:\\x.md', 'a\\..\\x.md', '.hidden/x.md', 'a/.git/x.md', 'notes.txt',
  'file:///x.md', 'https://h/x.md', 'a//b.md', 'notes/'];

describe('insideRepo', () => {
  it('accepts a relative .md note and nothing else', () => {
    expect(['notes/a.md', 'a.md', 'cases/2026/x-y.md'].map(insideRepo)).toEqual([true, true, true]);
    expect(BAD.filter(insideRepo)).toEqual([]);
  });
});

describe('brain pointers in the todo plugin', () => {
  it('refuses a brain ref outside the repo, on create and on add', async () => {
    const app = await todoApp();
    const t = await app.create();
    for (const value of BAD.filter(v => !/\s/.test(v))) {
      const add = await app.call('POST', `/tasks/${t.id}/refs`, { expected_rev: 1, add: [{ kind: 'brain', value }] });
      expect([value, add.status]).toEqual([value, 422]);
      const make = await app.call('POST', '/tasks', { title: 'x', idem_key: `b-${value}`, refs: [{ kind: 'brain', value }] });
      expect([value, make.status]).toEqual([value, 422]);
    }
    const ok = await app.call('POST', `/tasks/${t.id}/refs`, { expected_rev: 1, add: [{ kind: 'brain', value: 'notes/a.md' }] });
    expect(ok.status).toBe(200);
  });

  it('still lets a stored bad ref be removed', async () => {
    const app = await todoApp();
    const t = await app.create();
    app.raw.prepare(`INSERT INTO todo_ref (id, task_id, kind, value, created_by, created_at) VALUES ('r1', ?, 'brain', '../old.md', 'a', 'now')`).run(t.id);
    const res = await app.call('POST', `/tasks/${t.id}/refs`, { expected_rev: 1, remove: [{ kind: 'brain', value: '../old.md' }] });
    expect(res.status).toBe(200);
  });

  it('refuses a case brain_ref outside the repo', async () => {
    const app = await todoApp();
    for (const brain_ref of BAD) {
      const res = await app.call('POST', '/tasks', { kind: 'case', title: 'c', idem_key: `c-${brain_ref}`, case: { brain_ref } });
      expect([brain_ref, res.status]).toEqual([brain_ref, 422]);
    }
    const ok = await app.call('POST', '/tasks', { kind: 'case', title: 'c', idem_key: 'c-ok', case: { brain_ref: 'cases/a.md' } });
    expect(ok.status).toBe(201);
  });
});

describe('tidy T5', () => {
  it('proposes only refs inside the repo', () => {
    const description = BAD.filter(v => !/[\s'"`<>()]/.test(v)).map(v => `brain: ${v}`).join(' and ') + ' and brain: notes/ok.md';
    const snap = { refs: [], eventCounts: [], principals: [], projects: [], items: [], labels: [], tasks: [{ id: 't1', rev: 1, status: 'open', archived: 0, description, title: 'T', kind: 'todo' }] };
    const plan = buildPlan(snap as any, { today: '2026-12-14' });
    expect(plan.actions.filter((a: any) => a.ref).map((a: any) => a.ref.value)).toEqual(['notes/ok.md']);
  });
});
