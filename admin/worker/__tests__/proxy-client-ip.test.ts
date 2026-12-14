// The admin's Pages proxy: it forwards the client IP it sees at the edge,
// vouched for by the shared key, and never what the browser claims.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { onRequest } from '../../admin/functions/api/[[path]]';

const KEY = 'proxy-key-for-tests-0123456789abcdef';

async function forwarded(env: Record<string, string>, headers: Record<string, string>): Promise<Headers> {
  let seen: Request | undefined;
  vi.stubGlobal('fetch', async (req: Request) => {
    seen = req;
    return new Response('{}', { status: 200 });
  });
  const request = new Request('https://admin.example.com/api/auth/email-otp/send-verification-otp', {
    method: 'POST',
    headers,
    body: '{}',
  });
  await (onRequest as any)({ request, env: { API_ORIGIN: 'https://api.example.workers.dev', ...env } });
  return seen!.headers;
}

afterEach(() => vi.unstubAllGlobals());

describe('Pages proxy client IP', () => {
  it('passes the edge-seen client IP with the key, over anything the browser sent', async () => {
    const h = await forwarded({ PROXY_SECRET: KEY }, {
      'cf-connecting-ip': '203.0.113.7',
      'x-mentat-client-ip': '192.0.2.1',
      'x-mentat-proxy-key': 'guess',
    });
    expect(h.get('x-mentat-client-ip')).toBe('203.0.113.7');
    expect(h.get('x-mentat-proxy-key')).toBe(KEY);
  });

  it('without a configured key it forwards neither header, even if the browser sent them', async () => {
    const h = await forwarded({}, { 'cf-connecting-ip': '203.0.113.7', 'x-mentat-client-ip': '192.0.2.1', 'x-mentat-proxy-key': 'guess' });
    expect(h.get('x-mentat-client-ip')).toBeNull();
    expect(h.get('x-mentat-proxy-key')).toBeNull();
  });
});
