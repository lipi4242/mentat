import { describe, expect, it } from 'vitest';
import app from '../src/index';
import { SECURITY_HEADERS } from '../src/lib/security-headers';
import { makeEnv } from './helpers';

describe('security headers', () => {
  it('are on every answer, also on a refusal and an unknown route', async () => {
    for (const path of ['/api/health', '/api/nincs', '/api/tokens', '/api/local-login/x']) {
      const res = await app.request(`http://localhost${path}`, {}, makeEnv());
      for (const [name, value] of Object.entries(SECURITY_HEADERS)) expect(res.headers.get(name), `${path} ${name}`).toBe(value);
    }
  });
});
