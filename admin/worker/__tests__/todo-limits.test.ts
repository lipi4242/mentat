// A token holder cannot fill the database or the worker's memory with one request.
import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const B = { 'X-Mentat-Token': 'b' };
const MB = 1024 * 1024;

describe('todo size limits', () => {
  it('refuses a body over 1 MB before reading it as JSON, and takes an ordinary one', async () => {
    const f = await backlogApp();
    const big = await f.call('POST', '/tasks', { title: 't', idem_key: 'big', assignee_id: 'a', description: 'x'.repeat(MB + 1) }, B);
    expect(big.status).toBe(413);
    expect(big.body.error).toBe('body is too large');
    expect((await f.call('POST', '/tasks', { title: 't', idem_key: 'ok', assignee_id: 'a', description: 'x'.repeat(90000) }, B)).status).toBe(201);
  });

  it('an import may carry more than a normal call, but not without end', async () => {
    const f = await backlogApp();
    expect((await f.call('POST', '/items/import', { junk: 'x'.repeat(2 * MB) }, B)).status).not.toBe(413);
    expect((await f.call('POST', '/items/import', { junk: 'x'.repeat(10 * MB + 1) }, B)).status).toBe(413);
  });

  it('limits the note to the assignee', async () => {
    const f = await backlogApp();
    const note = (n: number, key: string) => f.call('POST', '/tasks', { title: 't', idem_key: key, assignee_id: 'a', assignee_note: 'x'.repeat(n) }, B);
    expect((await note(10001, 'n1')).status).toBe(422);
    expect((await note(10000, 'n2')).status).toBe(201);
  });
});
