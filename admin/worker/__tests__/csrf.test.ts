// Cookie-carrying writes must come from one of our own origins. SameSite=Lax
// lets a same-site sibling subdomain ride the session cookie, so the Origin
// (or, without it, the Referer) is checked exactly, and a write that shows
// neither is refused. A machine token carries no cookie and is not affected.
import { describe, it, expect } from 'vitest';
import app from '../src/index';
import { makeDb, makeEnv } from './helpers';
import { signIn } from './sign-in';
import { allowedOrigins } from '../src/types';

const OWN = 'https://admin.example.com';

async function session() {
  const { DB } = makeDb();
  const env = makeEnv({ DB, BETTER_AUTH_SECRET: 'test-secret-not-a-real-one', ALLOWED_ORIGINS: `${OWN},http://localhost:5173` });
  const cookie = (await signIn(app, env, 'owner@example.com'))!;
  expect(cookie).toBeTruthy();
  return { env, cookie };
}

const mint = (env: any, headers: Record<string, string>, type = 'application/json') =>
  app.request(
    '/api/tokens',
    {
      method: 'POST',
      headers: { 'Content-Type': type, ...headers },
      body: JSON.stringify({ label: 'a', scopes: 'cases:write', days: 1 }),
    },
    env,
  );

describe('cookie writes: exact origin match, fail closed', () => {
  it('refuses a foreign Origin', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie, Origin: 'https://evil.example' })).status).toBe(403);
  });

  it('refuses a same-site sibling subdomain', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie, Origin: 'https://blog.example.com' })).status).toBe(403);
    expect((await mint(env, { cookie, Origin: 'https://admin.example.com.evil.example' })).status).toBe(403);
    expect((await mint(env, { cookie, Origin: 'null' })).status).toBe(403);
  });

  it('refuses a write with neither Origin nor Referer', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie })).status).toBe(403);
  });

  it('judges by Referer only when Origin is missing, and exactly', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie, Referer: 'https://blog.example.com/x' })).status).toBe(403);
    expect((await mint(env, { cookie, Referer: `${OWN}/settings/tokens` })).status).toBe(200);
  });

  it('a present Origin decides: a foreign one is refused even next to our own Referer', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie, Origin: 'https://evil.example', Referer: `${OWN}/settings` })).status).toBe(403);
  });

  it('ALLOWED_ORIGINS entries are compared in canonical form (lower case, no trailing slash)', async () => {
    const { DB } = makeDb();
    const env = makeEnv({ DB, BETTER_AUTH_SECRET: 'test-secret-not-a-real-one', ALLOWED_ORIGINS: ' https://Admin.Example.com/ , http://LOCALHOST:5173/' });
    const cookie = (await signIn(app, env, 'owner@example.com'))!;
    expect((await mint(env, { cookie, Origin: OWN })).status).toBe(200);
    expect((await mint(env, { cookie, Origin: 'http://localhost:5173' })).status).toBe(200);
    expect(allowedOrigins(env)).toEqual([OWN, 'http://localhost:5173']);
  });

  it('lets our own origin through', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie, Origin: OWN })).status).toBe(200);
  });

  it('refuses a non-JSON body (a cross-site form can only send text/plain or form types)', async () => {
    const { env, cookie } = await session();
    expect((await mint(env, { cookie, Origin: OWN }, 'text/plain')).status).toBe(415);
    expect((await mint(env, { cookie, Origin: OWN }, 'application/x-www-form-urlencoded')).status).toBe(415);
    expect((await mint(env, { cookie, Origin: OWN }, 'application/json; charset=utf-8')).status).toBe(200);
  });

  it('a write with a body must say it is JSON; a bodyless write needs no type', async () => {
    const { env, cookie } = await session();
    const untyped = new Request('http://localhost/api/tokens', {
      method: 'POST', headers: { cookie, Origin: OWN },
      body: new Blob([JSON.stringify({ label: 'a', scopes: 'cases:write', days: 1 })]),
    });
    expect(untyped.headers.get('content-type')).toBeNull();
    expect((await app.request(untyped, undefined, env)).status).toBe(415);
    const bodyless = await app.request('/api/tokens/nope/revoke', { method: 'POST', headers: { cookie, Origin: OWN } }, env);
    expect(bodyless.status).toBe(404);
  });

  it('reads are not touched', async () => {
    const { env, cookie } = await session();
    expect((await app.request('/api/tokens', { headers: { cookie } }, env)).status).toBe(200);
  });

  it('a machine token without a cookie needs no Origin', async () => {
    const { env, cookie } = await session();
    const { token } = (await (await mint(env, { cookie, Origin: OWN })).json()) as any;
    const res = await app.request(
      '/api/cases/01JAB6Z9Q3M8K7T2V5W4X1Y0RS',
      { method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-Mentat-Token': token }, body: '{"title":"x"}' },
      env,
    );
    expect(res.status).toBe(201);
  });
});
