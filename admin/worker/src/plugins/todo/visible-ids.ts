// Ids of other tasks that ride along on a row (parent_id, deps) tell the caller the task exists.
// Keep an id only if the caller may read that task; otherwise it is absent (null for parent_id).
import type { Context } from 'hono';
import { Problem, type TodoEnv } from './types';
import { visibleWhere } from './visible';

/** The subset of `ids` the caller can read. */
export async function readable(c: Context<TodoEnv>, ids: (string | null)[]): Promise<Set<string>> {
  const want = [...new Set(ids.filter((i): i is string => !!i))];
  if (!want.length) return new Set();
  const v = visibleWhere(c);
  const { results } = await c.env.DB.prepare(`SELECT t.id FROM todo_task t WHERE t.id IN (SELECT value FROM json_each(?)) AND ${v.sql}`)
    .bind(JSON.stringify(want), ...v.args).all<{ id: string }>();
  return new Set(results.map(r => r.id));
}

/** A parent the caller cannot read is refused exactly like one that does not exist. */
export async function requireReadableParent(c: Context<TodoEnv>, parent: unknown) {
  if (typeof parent === 'string' && !(await readable(c, [parent])).has(parent)) throw new Problem('parent_id does not exist');
}
