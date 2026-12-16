// Who last wrote a task's text (CISO 0.8.3 M2), the todo twin of the cases plugin's AUTHORS: the
// actor of the newest event that created the task or changed text an agent reads as the task —
// title, description, an item's request quote, an assignee note, a case's fields, an AC. A change
// of status, dates or tree does not count, nor does clearing a field (a handback nulls the note). An agent reads as its principal id, a human (or an
// actor no longer on record) as NULL. Computed from the event trail, never from a request: an
// assignee may PATCH the owner's title, and `created_by` alone would hide that.
import type { Task } from './types';

const ALWAYS = ['created', 'imported', 'import_filled', 'ac_added', 'ac_edited'];
const KEYS = ['title', 'description', 'request_quote', 'request_ref', 'assignee_note', 'case'];
const list = (xs: string[]) => xs.map(x => `'${x}'`).join(',');

/** task id → text_updated_by, for the given ids (one query). */
export async function textAuthors(db: D1Database, ids: string[]) {
  if (!ids.length) return new Map<string, string | null>();
  const { results } = await db.prepare(`SELECT j.value AS task_id,
      (SELECT CASE WHEN p.kind = 'agent' THEN e.actor_id END FROM todo_event e LEFT JOIN todo_principal p ON p.id = e.actor_id
        WHERE e.task_id = j.value AND (e.kind IN (${list(ALWAYS)})
          OR EXISTS (SELECT 1 FROM json_each(e.diff_json) f WHERE f.key IN (${list(KEYS)}) AND f.type <> 'null'))
        ORDER BY e.seq DESC LIMIT 1) AS text_updated_by
    FROM json_each(?) j`).bind(JSON.stringify(ids)).all<{ task_id: string; text_updated_by: string | null }>();
  return new Map(results.map(r => [r.task_id, r.text_updated_by]));
}

/** The rows with `text_updated_by` set (absent from the map = no text event on record = null). */
export async function withTextAuthors<T extends Pick<Task, 'id'>>(db: D1Database, rows: T[]) {
  const by = await textAuthors(db, rows.map(r => r.id));
  return rows.map(r => ({ ...r, text_updated_by: by.get(r.id) ?? null }));
}

/** A detail (a task with `children`): the task and each child. */
export async function detailWithTextAuthors<T extends Pick<Task, 'id'> & { children?: Pick<Task, 'id'>[] }>(db: D1Database, d: T) {
  const [top, ...kids] = await withTextAuthors(db, [d, ...(d.children ?? [])]);
  return d.children ? { ...top, children: kids } : top;
}
