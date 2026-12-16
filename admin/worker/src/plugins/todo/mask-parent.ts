// A parent_id the caller cannot read tells it that task exists. Every JSON answer passes through here,
// so the write answers, lists, 409 `current` rows and event diffs all hide it the way the detail view does.
import type { Context, MiddlewareHandler } from 'hono';
import type { TodoEnv } from './types';
import { isHuman } from './kinds';
import { readable } from './visible-ids';

type Holder = { parent_id: unknown };
// Event rows carry their diff as a JSON string; `reparse` puts the masked diff back.
function collect(value: unknown, found: Holder[], reparse: (() => void)[]) {
  if (Array.isArray(value)) return value.forEach(v => collect(v, found, reparse));
  if (!value || typeof value !== 'object') return;
  const obj = value as Record<string, unknown>;
  if (typeof obj.parent_id === 'string') found.push(obj as Holder);
  if (typeof obj.diff_json === 'string') {
    try {
      const diff = JSON.parse(obj.diff_json); collect(diff, found, reparse);
      reparse.push(() => { obj.diff_json = JSON.stringify(diff); });
    } catch { /* not JSON: nothing to mask */ }
  }
  for (const [k, v] of Object.entries(obj)) if (k !== 'diff_json') collect(v, found, reparse);
}

export async function maskParents(c: Context<TodoEnv>, body: unknown) {
  const found: Holder[] = [], reparse: (() => void)[] = [];
  collect(body, found, reparse);
  if (!found.length) return body;
  const seen = await readable(c, found.map(h => h.parent_id as string));
  for (const h of found) if (!seen.has(h.parent_id as string)) h.parent_id = null;
  reparse.forEach(f => f());
  return body;
}

export const maskParentIds: MiddlewareHandler<TodoEnv> = async (c, next) => {
  await next();
  if (isHuman(c) || !c.res.headers.get('content-type')?.includes('application/json')) return;
  const body = await maskParents(c, await c.res.clone().json().catch(() => undefined));
  if (body === undefined) return;
  const headers = new Headers(c.res.headers); headers.delete('content-length');
  c.res = new Response(JSON.stringify(body), { status: c.res.status, headers });
};
