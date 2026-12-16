// POST /tasks/close-ref {ref, note?, reason?, include_due?}: when an outside case closes, close
// every visible task carrying that live ref which is an open, unarchived, non-repeating todo the
// caller may write. One `mutate` per task, so each close is atomic and rev-gated, and the guard
// re-checks the ref and the state inside the batch. A task with a due_date is an obligation that
// can outlive its case: it is skipped (`has_due`) unless include_due:true. Invisible tasks are
// neither closed nor reported.
import type { Context, Hono } from 'hono';
import { marked, mutate, now } from './store';
import { keys, object, Problem, textField, type Fields, type Task, type TodoEnv } from './types';
import { visibleWhere } from './visible';
import { requireWriter } from './access';
import { mentions, mentionStatements } from './mentions';
import { newId } from './id';
import { parseRefText, type Ref } from './refs';

/** Tasks examined per call; a rerun with `after` continues, so one call never outruns the Worker's budget. */
export const MAX_PER_CALL = 50;
const REASONS = ['done', 'obsolete', 'done-elsewhere', 'duplicate'];
type Skip = { id: string; reason: string };

function parseBody(body: Record<string, unknown>) {
  keys(body, ['ref', 'note', 'reason', 'include_due', 'after']);
  const ref = parseRefText(body.ref);
  const note = body.note === undefined ? null : textField(body.note, 'note', 100000);
  if (body.reason !== undefined && !REASONS.includes(body.reason as string)) throw new Problem(`reason must be one of ${REASONS.join('|')}`);
  if (body.include_due !== undefined && typeof body.include_due !== 'boolean') throw new Problem('include_due must be a boolean');
  if (body.after !== undefined && typeof body.after !== 'string') throw new Problem('after must be a task id');
  return { ref, note, after: (body.after as string | undefined) ?? '', reason: body.reason as string | undefined, includeDue: body.include_due === true };
}

/** Why this task is not closed, or null when it may be. Domain reasons first, like /complete. */
async function skipReason(c: Context<TodoEnv>, t: Task, includeDue: boolean) {
  if (t.kind !== 'todo') return 'not_todo';
  if (t.status !== 'open' || t.archived) return 'not_open';
  if (t.repeat_rule) return 'repeating';
  if (t.due_date && !includeDue) return 'has_due';
  try { await requireWriter(c, t); } catch (e) { if (e instanceof Problem) return 'forbidden'; throw e; }
  return null;
}

async function closeOne(c: Context<TodoEnv>, t: Task, ref: Ref, p: ReturnType<typeof parseBody>) {
  const db = c.env.DB, actor = c.get('principal')!.id, at = now(), comment = newId();
  const ids = p.note ? await mentions(db, p.note) : [];
  const set: Fields = { status: 'done', done_at: at, done_by: actor, assignee_id: null, assignee_note: null };
  const res = await mutate(c, t, 'completed', set, {
    diff: { ...set, completed_due_date: t.due_date, completed_at: at, completion_mode: 'final',
      ...(p.reason ? { reason: p.reason } : {}), ref: `${ref.kind}:${ref.value}`, ...(p.note ? { comment_id: comment } : {}) },
    recipients: ids,
    guard: `EXISTS (SELECT 1 FROM todo_ref WHERE task_id = ? AND kind = ? AND value = ? AND removed_at IS NULL)
      AND EXISTS (SELECT 1 FROM todo_task WHERE id = ? AND status = 'open' AND archived = 0 AND kind = 'todo'
        AND repeat_rule IS NULL AND (? OR due_date IS NULL))`,
    guardArgs: [t.id, ref.kind, ref.value, t.id, p.includeDue ? 1 : 0],
    related: op => p.note ? [
      db.prepare(`INSERT INTO todo_comment (id,task_id,author_id,body,created_at) SELECT ?,?,?,?,? WHERE ${marked}`).bind(comment, t.id, actor, p.note, at, op),
      ...mentionStatements(db, 'comment', comment, ids, op)] : [],
    view: async () => null,
  });
  return res.status === 200;
}

export function registerCloseRef(app: Hono<TodoEnv>) {
  app.post('/tasks/close-ref', async c => {
    const p = parseBody(object(await c.req.json()));
    const v = visibleWhere(c);
    const matching = `FROM todo_task t WHERE EXISTS (SELECT 1 FROM todo_ref r
      WHERE r.task_id = t.id AND r.kind = ? AND r.value = ? AND r.removed_at IS NULL) AND ${v.sql} AND t.id > ?`;
    const args = [p.ref.kind, p.ref.value, ...v.args, p.after];
    const { results: found } = await c.env.DB.prepare(`SELECT t.* ${matching} ORDER BY t.id LIMIT ?`).bind(...args, MAX_PER_CALL + 1).all<Task>();
    const results = found.slice(0, MAX_PER_CALL), last = results.at(-1)?.id ?? null;
    const remaining = found.length > MAX_PER_CALL
      ? (await c.env.DB.prepare(`SELECT COUNT(*) AS n ${matching} AND t.id > ?`).bind(...args, last).first<{ n: number }>())!.n : 0;
    const closed: string[] = [], skipped: Skip[] = [];
    for (const t of results) {
      const reason = await skipReason(c, t, p.includeDue);
      if (reason) skipped.push({ id: t.id, reason });
      else if (await closeOne(c, t, p.ref, p)) closed.push(t.id);
      else skipped.push({ id: t.id, reason: 'conflict' });
    }
    return c.json({ closed, skipped, ...(remaining > 0 ? { more: true, remaining, next_after: last } : {}) });
  });
}
