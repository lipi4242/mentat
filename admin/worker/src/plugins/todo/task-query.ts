// GET /tasks query parameters → one WHERE over todo_task `t`. Every filter is SQL; nothing is
// filtered after the query (a next_due window is the CLI's job). Absent parameters keep the
// pre-0.8.3 behaviour.
import type { Context } from 'hono';
import { isIsoDate } from './recurrence';
import { Problem, type TodoEnv } from './types';
import { handleId, KINDS } from './kinds';
import { visibleWhere } from './visible';
import { parseRefText } from './refs';

// An archived list takes what is under it along: the children keep their own flag (reopening the
// list must not have to guess it), so archived=0 looks up the tree. UNION stops on a cycle.
const NO_ARCHIVED_ANCESTOR = `NOT EXISTS (WITH RECURSIVE up(id, parent_id, archived) AS (
  SELECT p.id, p.parent_id, p.archived FROM todo_task p WHERE p.id = t.parent_id
  UNION SELECT p.id, p.parent_id, p.archived FROM todo_task p JOIN up ON p.id = up.parent_id)
  SELECT 1 FROM up WHERE archived = 1)`;

export type TaskQuery = { sql: string; args: (string | number)[] };

export async function taskQuery(c: Context<TodoEnv>): Promise<TaskQuery> {
  const q = c.req.query(), where: string[] = [], args: (string | number)[] = [], db = c.env.DB;
  if (q.root !== undefined && q.root !== '1') throw new Problem('root must be 1');
  if (q.root && q.parent) throw new Problem('choose root or parent');
  if (q.root || q.parent === '') where.push('parent_id IS NULL');
  else if (q.parent) { where.push('parent_id=?'); args.push(q.parent); }
  if (q.ball !== undefined) { where.push('coalesce(assignee_id,owner_id)=?'); args.push(await handleId(db, 'ball', q.ball)); }
  if (q.owner !== undefined) { where.push('owner_id=?'); args.push(await handleId(db, 'owner', q.owner)); }
  if (q.assignee === '') where.push('assignee_id IS NULL');
  else if (q.assignee !== undefined) { where.push('assignee_id=?'); args.push(await handleId(db, 'assignee', q.assignee)); }
  const kinds = q.kind === 'all' ? [...KINDS] : (q.kind ?? 'todo,case').split(',');
  if (kinds.some(k => !(KINDS as readonly string[]).includes(k))) throw new Problem('kind must be todo, case, item, a comma list of them, or all');
  where.push(`kind IN (${kinds.map(() => '?').join(',')})`); args.push(...kinds);
  if (q.label) { where.push('id IN (SELECT task_id FROM todo_task_label WHERE label_id=?)'); args.push(q.label); }
  if (q.status) {
    if (!['open','done','dropped'].includes(q.status)) throw new Problem('status must be open, done or dropped');
    where.push('status=?'); args.push(q.status);
  }
  if (q.due_before) {
    if (!isIsoDate(q.due_before)) throw new Problem('due_before must be YYYY-MM-DD');
    where.push('due_date <= ?'); args.push(q.due_before);
  }
  if (q.archived !== undefined) {
    if (q.archived !== '0' && q.archived !== '1') throw new Problem('archived must be 0 or 1');
    where.push('t.archived = ?'); args.push(Number(q.archived));
    if (q.archived === '0') where.push(NO_ARCHIVED_ANCESTOR);
  }
  if (q.older_than !== undefined) {
    if (!/^\d{1,5}$/.test(q.older_than)) throw new Problem('older_than must be a number of days');
    // updated_at (the last write of any kind), inclusive: exactly N days ago matches.
    where.push("julianday(t.updated_at) <= julianday('now') - ?"); args.push(Number(q.older_than));
  }
  changedSince(c, q, where, args);
  if (q.ref !== undefined) {
    // An exact live match; the visibility clause below keeps it no wider than the task.
    const r = parseRefText(q.ref);
    where.push('EXISTS (SELECT 1 FROM todo_ref r WHERE r.task_id = t.id AND r.kind = ? AND r.value = ? AND r.removed_at IS NULL)');
    args.push(r.kind, r.value);
  }
  const v = visibleWhere(c); where.push(v.sql); args.push(...v.args);
  return { sql: where.join(' AND '), args };
}

// Any event by someone else after the cursor counts, not only the latest one: an outside event
// followed by my own must not vanish. include_own=1 drops the actor test.
function changedSince(c: Context<TodoEnv>, q: Record<string, string>, where: string[], args: (string | number)[]) {
  if (q.include_own !== undefined && q.include_own !== '0' && q.include_own !== '1') throw new Problem('include_own must be 0 or 1');
  if (q.changed_since === undefined) return;
  if (!/^\d+$/.test(q.changed_since) || !Number.isSafeInteger(Number(q.changed_since))) throw new Problem('changed_since must be a nonnegative integer event seq');
  const own = q.include_own === '1';
  where.push(`EXISTS (SELECT 1 FROM todo_event e WHERE e.task_id = t.id AND e.seq > ?${own ? '' : ' AND e.actor_id <> ?'})`);
  args.push(Number(q.changed_since), ...(own ? [] : [c.get('principal')!.id]));
}
