// Computed fields on every GET /tasks row. Nothing here is stored.
// outstanding_due is the owed occurrence (= due_date) and drives overdue_days for every repeat
// kind, so a projection never hides an overdue obligation. next_due is display only: the next
// scheduled occurrence on or after today, with missed_since naming the owed one it skipped.
import type { Context } from 'hono';
import { nextDate, todayIn } from './recurrence';
import type { Task, TodoEnv } from './types';
import { actorId } from './kinds';
import { visibleWhere } from './visible';
import { refsByTask } from './refs';
import { readable } from './visible-ids';
import { textAuthors } from './text-author';

export const FEATURES = 'archived,older_than,changed_since,next_due,list,last_seq,children_open,ref,refs,close_ref,text_updated_by';
const DAY = 86400000;
const stamp = (d: string) => Date.parse(`${d}T00:00:00Z`);
const shift = (d: string, n: number) => new Date(stamp(d) + n * DAY).toISOString().slice(0, 10);

type DueRow = Pick<Task, 'due_date' | 'repeat_rule' | 'repeat_from' | 'tz'>;

/** outstanding_due, next_due, missed_since and overdue_days, with today taken in the row's tz. */
export function dueFields(row: DueRow, now = new Date()) {
  const owed = row.due_date;
  if (!owed) return { outstanding_due: null, next_due: null, missed_since: null, overdue_days: 0 };
  let today: string;
  try { today = todayIn(row.tz, now); } catch { today = now.toISOString().slice(0, 10); }
  const onSchedule = !!row.repeat_rule && row.repeat_from !== 'completion';
  let next = owed;
  if (onSchedule && owed < today) {
    // nextDate returns the first occurrence after "yesterday", i.e. on or after today.
    try { next = nextDate(row.repeat_rule!, owed, shift(today, -1), 'schedule'); } catch { /* a legacy rule nextDate rejects keeps due_date */ }
  }
  return {
    outstanding_due: owed, next_due: next,
    missed_since: onSchedule && owed < next ? owed : null,
    overdue_days: Math.max(0, Math.round((stamp(today) - stamp(owed)) / DAY)),
  };
}

type Node = { id: string; parent_id: string | null; title: string };

/** Parent id → its root ancestor, walking up only from the returned rows' parents. A root the
 *  caller cannot see is left out (visibleWhere in the same query), so its title never leaks.
 *  UNION (not UNION ALL) ends a corrupt parent cycle. */
async function lists(c: Context<TodoEnv>, rows: Task[]) {
  const parents = [...new Set(rows.map(r => r.parent_id).filter((p): p is string => !!p))];
  if (!parents.length) return new Map<string, Node>();
  const v = visibleWhere(c);
  const { results } = await c.env.DB.prepare(`WITH RECURSIVE up(start, id, parent_id) AS (
      SELECT p.id, p.id, p.parent_id FROM todo_task p WHERE p.id IN (SELECT value FROM json_each(?))
      UNION SELECT up.start, a.id, a.parent_id FROM todo_task a JOIN up ON a.id = up.parent_id)
    SELECT up.start, t.id, t.parent_id, t.title FROM up JOIN todo_task t ON t.id = up.id
    WHERE up.parent_id IS NULL AND ${v.sql}`).bind(JSON.stringify(parents), ...v.args).all<Node & { start: string }>();
  return new Map(results.map(r => [r.start, r]));
}

type Last = { task_id: string; seq: number | null; handle: string | null; other: string | null };

/** Per returned row: its latest event (seq, actor handle) and the latest actor other than `me`. */
async function lastEvents(db: D1Database, ids: string[], me: string) {
  const { results } = await db.prepare(`SELECT j.value AS task_id, l.seq, lp.handle, op.handle AS other
    FROM json_each(?) j
    LEFT JOIN todo_event l ON l.seq = (SELECT max(seq) FROM todo_event WHERE task_id = j.value)
    LEFT JOIN todo_principal lp ON lp.id = l.actor_id
    LEFT JOIN todo_event o ON o.seq = (SELECT max(seq) FROM todo_event WHERE task_id = j.value AND actor_id <> ?)
    LEFT JOIN todo_principal op ON op.id = o.actor_id`).bind(JSON.stringify(ids), me).all<Last>();
  return new Map(results.map(r => [r.task_id, r]));
}

export async function enrich<T extends Task>(c: Context<TodoEnv>, rows: T[], now = new Date()) {
  if (!rows.length) return [];
  // Rows are already visibleWhere-filtered, so their events' actors are no wider than the task.
  const ids = rows.map(r => r.id);
  const [roots, last, refs, seen, authors] = await Promise.all([lists(c, rows), lastEvents(c.env.DB, ids, actorId(c)),
    refsByTask(c.env.DB, ids), readable(c, rows.map(r => r.parent_id)), textAuthors(c.env.DB, ids)]);
  return rows.map(row => {
    const root = (row.parent_id && roots.get(row.parent_id)) || null, ev = last.get(row.id);
    return { ...row, parent_id: row.parent_id && seen.has(row.parent_id) ? row.parent_id : null, ...dueFields(row, now), list: root?.title ?? null, list_id: root?.id ?? null, refs: refs.get(row.id) ?? [],
      last_seq: ev?.seq ?? null, last_actor_handle: ev?.handle ?? null, last_other_actor_handle: ev?.other ?? null,
      text_updated_by: authors.get(row.id) ?? null };
  });
}
