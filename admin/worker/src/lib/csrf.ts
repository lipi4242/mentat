// Write-origin check for cookie-carrying requests.
//
// The session cookie is SameSite=Lax. That keeps it off genuinely cross-site
// POSTs, but a sibling subdomain of the same registrable domain is "same-site",
// so a page there (or an XSS on it) can post a form to this API and the cookie
// rides along. A form can send `text/plain` JSON, which c.req.json() parses.
//
// So every state-changing request that carries a cookie must name its origin,
// and that origin must be ours exactly:
// - Origin, when present, decides. Browsers send it on every non-GET fetch and
//   form post; the literal "null" (sandboxed frames, some redirects) is not ours.
// - Only without Origin is the Referer's origin used instead.
// - Neither present: refused. Fail closed — an old or odd client is cheaper to
//   fix than a write we cannot place.
// - A body must be typed JSON (untyped counts as not JSON): a cross-site form
//   cannot send that type without a CORS preflight, which ALLOWED_ORIGINS gates.
//   A bodyless write (e.g. a revoke) needs no type.
//
// A request without any cookie has no ambient credential to borrow, so there
// is nothing to forge: machine tokens (X-Mentat-Token) and the cookie-less
// sign-in calls pass untouched. Reads (GET/HEAD/OPTIONS) change nothing.
import type { MiddlewareHandler } from 'hono';
import type { AppEnv } from '../types';
import { allowedOrigins } from '../types';

const SAFE = new Set(['GET', 'HEAD', 'OPTIONS']);

/** The origin a request claims: Origin if sent at all, else the Referer's, else null. */
export function claimedOrigin(headers: Headers): string | null {
  const origin = headers.get('origin');
  if (origin !== null) return origin.trim();
  const referer = headers.get('referer');
  if (!referer) return null;
  try {
    return new URL(referer).origin;
  } catch {
    return null;
  }
}

function isJson(contentType: string): boolean {
  return contentType.split(';')[0].trim().toLowerCase() === 'application/json';
}

/** A body is there if its length says so, or (no length given) a stream is attached. */
function hasBody(req: Request): boolean {
  const len = req.headers.get('content-length');
  return len !== null ? Number(len) > 0 : req.body !== null;
}

export const sameOriginWrites: MiddlewareHandler<AppEnv> = async (c, next) => {
  if (SAFE.has(c.req.method) || !c.req.header('cookie')) return next();
  // Our own browser origins, plus this API's own origin (a same-origin caller
  // is by definition not a cross-origin one). Exact string match, no suffixes.
  const ours = new Set([...allowedOrigins(c.env), new URL(c.req.url).origin]);
  const claimed = claimedOrigin(c.req.raw.headers);
  if (!claimed || claimed === 'null' || !ours.has(claimed)) {
    return c.json({ error: 'forbidden', reason: 'origin' }, 403);
  }
  const type = c.req.header('content-type');
  if (type === undefined ? hasBody(c.req.raw) : !isJson(type)) return c.json({ error: 'unsupported media type' }, 415);
  return next();
};
