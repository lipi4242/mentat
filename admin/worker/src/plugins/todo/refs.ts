// Typed references from a task to something outside the store (migration 0403 todo_ref).
// Every ref change goes through `mutate`: rev+1 and a `refs_updated` event in the same batch,
// gated on the CAS. `detail` is stored and returned, never matched. A `source` ref is unique per
// creating principal, so an import replays to the caller's own task and never sees anyone else's.
import type { Context, Hono } from 'hono';
import { current, getTask, marked, mutate } from './store';
import { keys, object, Problem, type Task, type TodoEnv } from './types';
import { visibleWhere } from './visible';
import { requireWriter } from './access';
import { newId } from './id';
import { insideRepo, NOT_INSIDE_REPO } from '../../lib/repo-path.mjs';

export const REF_KINDS = ['case', 'mail', 'event', 'pr', 'url', 'brain', 'source'];
export type Ref = { kind: string; value: string; detail?: string | null };
const MAX = 20;
const same = (a: Ref, b: Ref) => a.kind === b.kind && a.value === b.value;

function checkRef(kind: unknown, value: unknown, adding = true) {
  if (typeof kind !== 'string' || !REF_KINDS.includes(kind)) throw new Problem(`ref kind must be one of ${REF_KINDS.join('|')}`);
  if (typeof value !== 'string' || !/^\S{1,500}$/.test(value)) throw new Problem('ref value must be 1–500 characters without whitespace');
  if (kind === 'brain' && adding && !insideRepo(value)) throw new Problem(`a brain ref must be ${NOT_INSIDE_REPO}`);
}

/** `kind:value` (query string, close-ref) → a ref; the value may itself contain colons. */
export function parseRefText(text: unknown): Ref {
  const at = typeof text === 'string' ? text.indexOf(':') : -1;
  if (at < 1) throw new Problem('ref must be kind:value, e.g. case:alice/c-1');
  const ref = { kind: (text as string).slice(0, at), value: (text as string).slice(at + 1) };
  checkRef(ref.kind, ref.value, false); // a lookup, not a write
  return ref;
}

/** A body list of `{kind, value, detail?}`; duplicates are refused, never silently merged. */
export function parseRefs(input: unknown, name: string, withDetail = true): Ref[] {
  if (input === undefined) return [];
  if (!Array.isArray(input)) throw new Problem(`${name} must be a list of {kind, value}`);
  const out = input.map(item => {
    const r = object(item); keys(r, withDetail ? ['kind', 'value', 'detail'] : ['kind', 'value']);
    checkRef(r.kind, r.value, name !== 'remove'); // an old bad ref can still be removed
    if (r.detail !== undefined && r.detail !== null && (typeof r.detail !== 'string' || r.detail.length > 200)) throw new Problem('ref detail must be text, max 200');
    const ref: Ref = { kind: r.kind as string, value: r.value as string };
    return withDetail ? { ...ref, detail: (r.detail as string | undefined) ?? null } : ref;
  });
  if (out.length > MAX) throw new Problem(`at most ${MAX} refs per call`);
  if (out.some((r, i) => out.findIndex(o => same(o, r)) !== i)) throw new Problem(`${name} lists the same ref twice`);
  return out;
}

/** Live refs of the given tasks. The caller has already filtered the tasks by visibility. */
export async function refsByTask(db: D1Database, ids: string[]) {
  const { results } = await db.prepare(`SELECT task_id, kind, value, detail FROM todo_ref
    WHERE removed_at IS NULL AND task_id IN (SELECT value FROM json_each(?)) ORDER BY created_at, rowid`)
    .bind(JSON.stringify(ids)).all<Ref & { task_id: string }>();
  const out = new Map<string, Ref[]>();
  for (const { task_id, ...r } of results) out.set(task_id, [...(out.get(task_id) ?? []), r]);
  return out;
}

export async function withRefs<T extends { id: string }>(db: D1Database, row: T | null) {
  return row && { ...row, refs: (await refsByTask(db, [row.id])).get(row.id) ?? [] };
}

/** Plain inserts for a brand-new task (they ride in its create batch). */
export function refInserts(db: D1Database, task: string, refs: Ref[], actor: string, at: string) {
  return refs.map(r => db.prepare('INSERT INTO todo_ref (id,task_id,kind,value,detail,created_by,created_at) VALUES (?,?,?,?,?,?,?)')
    .bind(newId(), task, r.kind, r.value, r.detail ?? null, actor, at));
}

/** The caller's own task already holding one of these sources live, if the caller can still see it.
 *  Ordered, so a race always resolves to the same (first) task. */
export async function ownSourceTask(c: Context<TodoEnv>, refs: Ref[]) {
  const values = refs.filter(r => r.kind === 'source').map(r => r.value);
  if (!values.length) return null;
  const v = visibleWhere(c);
  return c.env.DB.prepare(`SELECT t.* FROM todo_ref r JOIN todo_task t ON t.id = r.task_id
    WHERE r.created_by = ? AND r.kind = 'source' AND r.removed_at IS NULL AND r.value IN (SELECT value FROM json_each(?)) AND ${v.sql}
    ORDER BY r.created_at, r.id LIMIT 1`).bind(c.get('principal')!.id, JSON.stringify(values), ...v.args).first<Task>();
}

export function registerRefs(app: Hono<TodoEnv>) {
  app.post('/tasks/:id/refs', async c => {
    const body = object(await c.req.json()); keys(body, ['add', 'remove', 'expected_rev']);
    const add = parseRefs(body.add, 'add'), remove = parseRefs(body.remove, 'remove', false);
    if (!add.length && !remove.length) throw new Problem('add or remove must list a ref');
    if (add.length + remove.length > MAX) throw new Problem(`at most ${MAX} refs per call`);
    if (add.some(a => remove.some(r => same(a, r)))) throw new Problem('a ref cannot be both added and removed');
    const row = await current(c, body); if (row instanceof Response) return row;
    await requireWriter(c, row);
    const db = c.env.DB, actor = c.get('principal')!.id;
    // Every ref change bumps rev, so under the CAS this snapshot is the state the batch writes on.
    const live = (await refsByTask(db, [row.id])).get(row.id) ?? [];
    const adds = add.filter(a => !live.some(l => same(l, a))), removes = remove.filter(r => live.some(l => same(l, r)));
    if (!adds.length && !removes.length) return c.json(await withRefs(db, row));
    if (adds.some(a => a.kind === 'source')) await refuseHeldSource(c, adds);
    return mutate(c, row, 'refs_updated', {}, {
      diff: { add: adds, remove: removes },
      view: (d, id) => getTask(d, id).then(t => withRefs(d, t)),
      related: op => [
        ...removes.map(r => db.prepare(`UPDATE todo_ref SET removed_at = ? WHERE task_id = ? AND kind = ? AND value = ? AND removed_at IS NULL AND ${marked}`)
          .bind(new Date().toISOString(), row.id, r.kind, r.value, op)),
        ...adds.map(r => db.prepare(`INSERT INTO todo_ref (id,task_id,kind,value,detail,created_by,created_at) SELECT ?,?,?,?,?,?,? WHERE ${marked}`)
          .bind(newId(), row.id, r.kind, r.value, r.detail ?? null, actor, new Date().toISOString(), op)),
      ],
    });
  });
}

/** The caller's own live source elsewhere would break todo_ref_source: say so instead of a 500. */
async function refuseHeldSource(c: Context<TodoEnv>, adds: Ref[]) {
  const held = await c.env.DB.prepare(`SELECT 1 FROM todo_ref WHERE created_by = ? AND kind = 'source' AND removed_at IS NULL
    AND value IN (SELECT value FROM json_each(?))`).bind(c.get('principal')!.id, JSON.stringify(adds.filter(a => a.kind === 'source').map(a => a.value))).first();
  if (held) throw new Problem('you already hold this source ref on another task; find it with GET /tasks?ref=source:… and remove it there first');
}
