// The sign-in rate limit behind the Pages proxy. A subrequest from the Pages
// Function reaches the worker with Cloudflare's own address in
// cf-connecting-ip, so every visitor shares one bucket. The proxy therefore
// passes the real client IP in its own header, vouched for by a shared key;
// the worker believes that header only with the key, and otherwise keeps
// cf-connecting-ip (which Cloudflare's edge sets and a client cannot).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import app, { createApp } from '../src/index';
import { makeDb } from './helpers';

const KEY = 'proxy-key-for-tests-0123456789abcdef';
const PAGES_EGRESS = '2a06:98c0:3600::103';

function env(extra: Record<string, string> = {}) {
  const { DB } = makeDb();
  return { DB, ADMIN_EMAILS: 'owner@example.com', BETTER_AUTH_URL: 'http://localhost:8787', OTP_DRY_RUN: '1',
           BETTER_AUTH_SECRET: 'test-secret-at-least-thirty-two-characters', OTP_SENDER: 'M <noreply@example.com>', ...extra } as any;
}

/** One code request; the send endpoint allows 3 per minute per client. */
const ask = (e: any, headers: Record<string, string>) =>
  app.request('/api/auth/email-otp/send-verification-otp', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify({ email: 'owner@example.com', type: 'sign-in' }),
  }, e);

const viaProxy = (client: string, key = KEY) =>
  ({ 'cf-connecting-ip': PAGES_EGRESS, 'x-mentat-client-ip': client, 'x-mentat-proxy-key': key });

beforeEach(() => void vi.spyOn(console, 'log').mockImplementation(() => {}));
afterEach(() => vi.restoreAllMocks());

describe('sign-in rate limit per real client behind the proxy', () => {
  it("one client's burst through the proxy does not lock out another", async () => {
    const e = env({ PROXY_SECRET: KEY });
    for (let i = 0; i < 3; i++) expect((await ask(e, viaProxy('203.0.113.1'))).status).toBe(200);
    expect((await ask(e, viaProxy('203.0.113.1'))).status).toBe(429);
    expect((await ask(e, viaProxy('203.0.113.2'))).status).toBe(200);
  });

  it('a client-IP header without the right key counts for nothing', async () => {
    const e = env({ PROXY_SECRET: KEY });
    const direct = (i: number, key?: string) => ({
      'cf-connecting-ip': '198.51.100.9',
      'x-mentat-client-ip': `203.0.113.${i}`,
      ...(key === undefined ? {} : { 'x-mentat-proxy-key': key }),
    });
    expect((await ask(e, direct(1))).status).toBe(200);
    expect((await ask(e, direct(2, 'wrong'))).status).toBe(200);
    expect((await ask(e, direct(3, ''))).status).toBe(200);
    expect((await ask(e, direct(4))).status).toBe(429);
  });

  it('without a configured key the header is never believed', async () => {
    const e = env();
    for (let i = 0; i < 3; i++) expect((await ask(e, viaProxy(`203.0.113.${i}`, ''))).status).toBe(200);
    expect((await ask(e, viaProxy('203.0.113.9', ''))).status).toBe(429);
  });

  it('a forged cf-connecting-ip alongside a valid proxy key loses to the vouched header', async () => {
    const e = env({ PROXY_SECRET: KEY });
    for (let i = 0; i < 3; i++) expect((await ask(e, viaProxy('203.0.113.5'))).status).toBe(200);
    // Same real client, rotating what it puts in cf-connecting-ip: still one bucket.
    expect((await ask(e, { ...viaProxy('203.0.113.5'), 'cf-connecting-ip': '192.0.2.77' })).status).toBe(429);
  });

  it('a key shorter than 32 characters counts as no key at all', async () => {
    const short = 'k'.repeat(31);
    const e = env({ PROXY_SECRET: short });
    for (let i = 0; i < 3; i++) expect((await ask(e, viaProxy(`203.0.113.${i}`, short))).status).toBe(200);
    expect((await ask(e, viaProxy('203.0.113.9', short))).status).toBe(429);
  });

  it('a client-IP header with a missing or wrong key is logged, without the key or the address', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const e = env({ PROXY_SECRET: KEY });
    await ask(e, viaProxy('203.0.113.1', 'wrong-key-attempt'));
    await ask(e, { 'cf-connecting-ip': '198.51.100.9', 'x-mentat-client-ip': '203.0.113.2' });
    expect(warn).toHaveBeenCalledTimes(2);
    const logged = JSON.stringify(warn.mock.calls);
    for (const secret of [KEY, 'wrong-key-attempt', '203.0.113.1', '203.0.113.2']) expect(logged).not.toContain(secret);
    warn.mockClear();
    await ask(e, viaProxy('203.0.113.3'));
    expect(warn).not.toHaveBeenCalled();
  });
});

describe('the proxy headers never reach a route', () => {
  const peek = {
    id: 'peek', migrationBand: [900, 909] as [number, number], tables: [],
    registerRoutes(a: any) {
      a.all('/api/peek', (c: any) => c.json({
        key: c.req.header('x-mentat-proxy-key') ?? null,
        vouched: c.req.header('x-mentat-client-ip') ?? null,
        ip: c.req.header('cf-connecting-ip') ?? null,
      }));
    },
  };

  it('a plugin route sees the trusted client in cf-connecting-ip and neither proxy header', async () => {
    const res = await createApp([peek]).request('/api/peek', { headers: viaProxy('203.0.113.4') }, env({ PROXY_SECRET: KEY }));
    expect(await res.json()).toEqual({ key: null, vouched: null, ip: '203.0.113.4' });
  });

  it('an unvouched header is dropped too, and cf-connecting-ip stays', async () => {
    const res = await createApp([peek]).request('/api/peek', { headers: viaProxy('203.0.113.4', 'nope') }, env({ PROXY_SECRET: KEY }));
    expect(await res.json()).toEqual({ key: null, vouched: null, ip: PAGES_EGRESS });
  });
});
