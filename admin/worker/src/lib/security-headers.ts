// Headers on every API answer: it is data, so nothing may frame it, run in it or guess its type.
// The pages' own headers are admin/public/_headers (Cloudflare Pages).
import type { MiddlewareHandler } from 'hono';
import type { AppEnv } from '../types';

export const SECURITY_HEADERS: Record<string, string> = {
  'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
  'X-Frame-Options': 'DENY',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
};

export const securityHeaders: MiddlewareHandler<AppEnv> = async (c, next) => {
  await next();
  for (const [name, value] of Object.entries(SECURITY_HEADERS)) c.header(name, value);
};
