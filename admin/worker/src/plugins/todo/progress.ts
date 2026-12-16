import type { Context } from 'hono';
import type { TodoEnv } from './types';
import { visibleWhere } from './visible';

export type Progress = { done: number; total: number; percent: number };

const CHUNK = 40;   // D1 allows 100 bound variables per statement; an agent's visibility filter binds 7 per use

// children_open counts ALL direct children still open, readable or not: a bare number (no ids,
// no titles), so an agent never closes a parent that has open work it cannot see.
// Leaves of the subtree under each requested row, as the caller sees it: a descendant counts only
// if the caller may read it (visibleWhere), independent of list filters. A dropped branch
// contributes nothing; a node with no visible child is a leaf. One recursive aggregate per chunk
// of rows (UNION, not UNION ALL: a corrupt parent cycle must end), so the cost follows the requested rows' subtrees, not the whole table.
function chunkQuery(c: Context<TodoEnv>, ids: string[]) {
  const t = visibleWhere(c, 't'), k = visibleWhere(c, 'k');
  const sql = `WITH RECURSIVE sub(root, id) AS (
      SELECT id, id FROM todo_task WHERE id IN (${ids.map(() => '?').join(',')})
      UNION
      SELECT s.root, t.id FROM sub s JOIN todo_task t ON t.parent_id = s.id WHERE t.status <> 'dropped' AND ${t.sql})
    SELECT s.root AS root,
      (SELECT count(*) FROM todo_task o WHERE o.parent_id = s.root AND o.status = 'open') AS children_open,
      (SELECT count(*) FROM todo_task k WHERE k.parent_id = s.root AND ${k.sql}) AS children,
      sum(s.id <> s.root AND NOT EXISTS (SELECT 1 FROM todo_task k WHERE k.parent_id = s.id AND ${k.sql})) AS total,
      sum(s.id <> s.root AND NOT EXISTS (SELECT 1 FROM todo_task k WHERE k.parent_id = s.id AND ${k.sql})
          AND (SELECT status FROM todo_task d WHERE d.id = s.id) = 'done') AS done
    FROM sub s GROUP BY s.root`;
  return c.env.DB.prepare(sql).bind(...ids, ...t.args, ...k.args, ...k.args, ...k.args);
}

export async function withProgress<T extends { id: string }>(c: Context<TodoEnv>, rows: T[]) {
  if (!rows.length) return [];
  const ids = [...new Set(rows.map(r => r.id))], chunks: string[][] = [];
  for (let i = 0; i < ids.length; i += CHUNK) chunks.push(ids.slice(i, i + CHUNK));
  const out = await Promise.all(chunks.map(ch => chunkQuery(c, ch).all<{ root: string; children: number; children_open: number; total: number | null; done: number | null }>()));
  const by = new Map(out.flatMap(r => r.results).map(r => [r.root, r]));
  return rows.map(row => {
    const a = by.get(row.id);
    const total = a?.total ?? 0, done = a?.done ?? 0;
    const progress: Progress | null = a?.children ? { done, total, percent: total ? Math.round(100 * done / total) : 0 } : null;
    return { ...row, progress, children_open: a?.children_open ?? 0 };
  });
}
