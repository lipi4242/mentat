// brain_ref names a file inside the agent's repo; the server refuses refs that could leave it.
import { describe, it, expect } from 'vitest';
import { casesApp, TAX } from './cases-fixture';

describe('PUT /api/cases/:id — brain_ref shape', () => {
  it.each(['/etc/passwd', '\\windows\\win.ini', '~/.ssh/id_rsa', 'C:\\x.md', 'c:/x.md', '../secret.md', 'agy/../../x.md', 'agy\\..\\x.md', '.env', '.secrets/x.md', 'agy/.hidden/x.md', '.claude/settings.local.json', 'agy/cases/note.txt'])(
    '422s %s and writes nothing', async (ref) => {
      const { put, count } = await casesApp();
      const res = await put(TAX, { title: 'Adó', brain_ref: ref });
      expect(res.status).toBe(422);
      expect(res.body.error).toMatch(/brain_ref/);
      expect(count('cases_case')).toBe(0);
    });

  it('accepts a relative path inside the repo and null', async () => {
    const { put } = await casesApp();
    expect((await put(TAX, { title: 'Adó', brain_ref: 'agy/cases/ado..v2.md' })).status).toBe(201);
    expect((await put(TAX, { title: 'Adó', brain_ref: null, version: 1 })).status).toBe(200);
  });
});
