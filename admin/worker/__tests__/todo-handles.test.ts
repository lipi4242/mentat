import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

describe('readable items and a clear principal error', () => {
  it('item rows and item show carry pm_handle and dev_handle', async () => {
    const t = await backlogApp();
    const row = await t.at('issued');
    const shown = await t.get(row.id);
    expect(shown.pm_handle).toBe('a');
    expect(shown.dev_handle).toBe('b');
    const draft = await t.at('draft');
    expect((await t.get(draft.id)).dev_handle).toBeNull();
  });
  it('the 422 for a bad owner_id or assignee_id names the form and GET /principals', async () => {
    const t = await backlogApp();
    const row = await t.create();
    for (const field of ['owner_id', 'assignee_id']) {
      const res = await t.call('PATCH', `/tasks/${row.id}`, { set: { [field]: 'nobody' }, expected_rev: row.rev }, { 'X-Mentat-Token': 'a' });
      expect(res.status).toBe(422);
      expect(res.body.error).toMatch(/active principal id \(e\.g\. p_x\)/);
      expect(res.body.error).toMatch(/GET \/principals/);
    }
  });
});
