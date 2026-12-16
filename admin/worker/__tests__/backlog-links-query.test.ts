import { describe, expect, it } from 'vitest';
import { backlogApp } from './backlog-fixture';

const PR = 'https://github.com/o/r/pull/7';
describe('GET /items?pr=', () => {
  it('matches only items with a live pr link to that exact url', async () => {
    const { call, item, get, human } = await backlogApp() as any;
    const a = await item(), b = await item(), c = await item();
    const link = async (row: any, url: string, kind = 'pr') =>
      (await call('POST', `/items/${row.id}/links`, { kind, url, expected_rev: (await get(row.id)).rev }, { 'X-Mentat-Token': 'a' }));
    expect((await link(a, PR)).status).toBe(200);
    expect((await link(b, PR)).status).toBe(200);
    expect((await link(c, 'https://github.com/o/r/pull/8')).status).toBe(200);
    const ids = async (q: string) => (await call('GET', `/items?pr=${encodeURIComponent(q)}`, undefined, human)).body.map((r: any) => r.id).sort();
    expect(await ids(PR)).toEqual([a.id, b.id].sort());
    const linkId = (await get(b.id)).links[0].id;
    await call('POST', `/links/${linkId}/remove`, { expected_rev: (await get(b.id)).rev }, { 'X-Mentat-Token': 'a' });
    expect(await ids(PR)).toEqual([a.id]);
  });
  it('does not match a non-pr link with the same url', async () => {
    const { call, item, get, human } = await backlogApp() as any;
    const a = await item();
    await call('POST', `/items/${a.id}/links`, { kind: 'url', url: PR, expected_rev: (await get(a.id)).rev }, { 'X-Mentat-Token': 'a' });
    expect((await call('GET', `/items?pr=${encodeURIComponent(PR)}`, undefined, human)).body).toEqual([]);
  });
  it('returns only rows the caller may see', async () => {
    const { call, item, get } = await backlogApp() as any;
    const a = await item();
    await call('POST', `/items/${a.id}/links`, { kind: 'pr', url: PR, expected_rev: (await get(a.id)).rev }, { 'X-Mentat-Token': 'a' });
    expect((await call('GET', `/items?pr=${encodeURIComponent(PR)}`, undefined, { 'X-Mentat-Token': 'c' })).body).toEqual([]);
    expect((await call('GET', `/items?pr=${encodeURIComponent(PR)}`, undefined, { 'X-Mentat-Token': 'a' })).body).toHaveLength(1);
  });
  it('rejects a non-http value with 422', async () => {
    const { call, human } = await backlogApp() as any;
    for (const bad of ['ftp://x/y', 'not a url', 'a'.repeat(2001)]) {
      expect((await call('GET', `/items?pr=${encodeURIComponent(bad)}`, undefined, human)).status).toBe(422);
    }
  });
});
