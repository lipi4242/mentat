// Which client a sign-in request comes from, for better-auth's per-IP limits.
//
// Directly on workers.dev, cf-connecting-ip is the caller: Cloudflare's edge
// sets it and overwrites whatever the client sent. Behind the admin's Pages
// proxy it is not: the Pages Function's subrequest arrives with Cloudflare's
// own egress address, the same for every visitor, so one stranger's three
// code requests a minute would lock the owner out. X-Forwarded-For and
// X-Real-IP do not help — a client writes them freely.
//
// So the proxy (admin/functions/api/[[path]].ts) reads cf-connecting-ip at its
// own edge, where it is the real client, and forwards it as
// x-mentat-client-ip next to x-mentat-proxy-key = PROXY_SECRET. Here that
// header is believed only with the exact key (at least MIN_KEY_LENGTH long);
// without it cf-connecting-ip stands, and the mismatch is logged. A caller who skips the proxy does not
// know the key, so it cannot pick its bucket.
import type { MiddlewareHandler } from 'hono';
import type { AppEnv, Env } from '../types';

export const CLIENT_IP = 'x-mentat-client-ip';
export const PROXY_KEY = 'x-mentat-proxy-key';

async function digest(s: string): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));
}

/** Equal-time comparison of two strings (via their digests, so length leaks nothing). */
async function sameKey(a: string, b: string): Promise<boolean> {
  const [x, y] = await Promise.all([digest(a), digest(b)]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

/** Shorter than this, a configured key counts as none: a hand-set short key is guessable. */
export const MIN_KEY_LENGTH = 32;

export async function trustedClientIp(headers: Headers, env: Env): Promise<string | null> {
  const secret = env.PROXY_SECRET?.trim() ?? '';
  const vouched = headers.get(CLIENT_IP)?.trim();
  const edge = headers.get('cf-connecting-ip')?.trim() || null;
  if (!vouched) return edge;
  if (secret.length >= MIN_KEY_LENGTH && (await sameKey(headers.get(PROXY_KEY) ?? '', secret))) return vouched;
  // A client-IP header we cannot believe: a misconfigured pair (key unset, too
  // short or different on the two sides) or someone trying. Say so — never
  // with the key or the address — instead of silently sharing one bucket.
  console.warn('proxy client-ip header ignored', { reason: secret.length >= MIN_KEY_LENGTH ? 'key mismatch' : 'no usable PROXY_SECRET' });
  return edge;
}

/**
 * Global, before every route: cf-connecting-ip becomes the trusted client
 * (better-auth reads that header) and the proxy's two headers are dropped,
 * so no handler — auth or plugin — can read the key or an unvouched IP.
 * The incoming Request's headers are immutable on Workers, hence the copy.
 */
export const trustedClientIpOnly: MiddlewareHandler<AppEnv> = async (c, next) => {
  const req = c.req.raw;
  if (!req.headers.has(CLIENT_IP) && !req.headers.has(PROXY_KEY)) return next();
  const ip = await trustedClientIp(req.headers, c.env);
  const headers = new Headers(req.headers);
  headers.delete(CLIENT_IP);
  headers.delete(PROXY_KEY);
  if (ip) headers.set('cf-connecting-ip', ip);
  else headers.delete('cf-connecting-ip');
  c.req.raw = new Request(req, { headers });
  return next();
};
