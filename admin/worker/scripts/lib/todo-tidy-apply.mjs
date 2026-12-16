// Read the snapshot the tidy planner needs, and apply a plan (design §2.6).
//
// SQL SAFETY. `wrangler d1 execute` cannot bind parameters, so values are inlined
// with q() (single quotes doubled, NUL refused). Column names and rules come from
// allowlists below, never from the plan file. Every task action has the shape of
// mutate() in src/plugins/todo/store.ts: a todo_event that exists only if the row
// still has the planned rev, then the related rows and the UPDATE guarded by that
// event's op_id. A row that moved since the plan is skipped and reported.
import { SCHEMA } from './todo-tidy-plan.mjs';

const EVENT = { T1: 'tidy_list', T2: 'tidy_duplicate', T4: 'tidy_pm', T5: 'tidy_ref' };
const FIELDS = { title: 'text', parent_id: 'text', position: 'text', archived: 'int', default_pm_id: 'text' };
const CHUNK = 25;

const q = (v) => {
  if (v === null || v === undefined) return 'NULL';
  if (typeof v === 'number') { if (!Number.isSafeInteger(v)) throw new Error(`bad number ${v}`); return String(v); }
  const s = String(v);
  if (s.includes('\0')) throw new Error('NUL in a value');
  return `'${s.replace(/'/g, "''")}'`;
};
const ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
function newId() { // same shape as src/plugins/todo/id.ts
  let t = Date.now(), p = '';
  for (let i = 0; i < 10; i++) { p = ALPHABET[t % 32] + p; t = Math.floor(t / 32); }
  return p + [...crypto.getRandomValues(new Uint8Array(16))].map((n) => ALPHABET[n % 32]).join('');
}

export async function loadSnapshot(query) {
  const [tasks, eventCounts, principals, projects, items, refTable] = await query([
    'SELECT id, parent_id, position, title, description, status, kind, owner_id, repeat_rule, due_date, archived, rev, created_at FROM todo_task',
    'SELECT task_id, count(*) AS n FROM todo_event WHERE task_id IS NOT NULL GROUP BY task_id',
    'SELECT p.id, p.handle, p.kind, p.disabled_at, t.scopes FROM todo_principal p LEFT JOIN agent_token t ON t.id = p.agent_token_id',
    'SELECT id, prefix, default_pm_id FROM backlog_project',
    'SELECT task_id, project_id FROM backlog_item',
    "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'todo_ref'",
  ]);
  const refs = refTable.length ? (await query(['SELECT task_id, kind, value FROM todo_ref WHERE removed_at IS NULL']))[0] : null;
  return { tasks, eventCounts, principals, projects, items, refs };
}

/** Validate a plan read from disk before any SQL is built from it. */
export function checkPlan(plan) {
  if (plan?.schema !== SCHEMA || !Array.isArray(plan.actions)) throw new Error(`not a ${SCHEMA} plan`);
  for (const a of plan.actions) {
    if (!EVENT[a.rule]) throw new Error(`action ${a.id}: rule ${a.rule} is never applied`);
    if (typeof a.id !== 'string' || !a.id) throw new Error('action without an id');
    for (const k of Object.keys(a.after ?? {})) if (!FIELDS[k]) throw new Error(`action ${a.id}: field "${k}" is not tidy-writable`);
    if (a.table === 'backlog_project' ? Object.keys(a.after).join() !== 'default_pm_id' : !Number.isSafeInteger(a.rev)) throw new Error(`action ${a.id}: bad rev or table`);
    if (a.ref && (a.ref.kind !== 'brain' || typeof a.ref.value !== 'string')) throw new Error(`action ${a.id}: bad ref`);
  }
}

const insertEvent = (op, task, at, actor, a, recipients, from) =>
  `INSERT INTO todo_event (op_id,task_id,at,actor_id,kind,diff_json,recipients_json) SELECT ${q(op)}, ${task}, ${q(at)}, ${q(actor)}, ${q(EVENT[a.rule])}, ` +
  `${q(JSON.stringify({ rule: a.rule, before: a.before, after: a.after, ...(a.comment ? { comment: a.comment } : {}), ...(a.ref ? { ref: a.ref } : {}) }))}, ${recipients} ${from}`;

function taskStatements(a, actor, at) {
  const op = newId(), marker = `EXISTS (SELECT 1 FROM todo_event WHERE op_id = ${q(op)})`;
  const guards = [`t.id = ${q(a.id)}`, `t.rev = ${q(a.rev)}`];
  if (a.empty) guards.push('NOT EXISTS (SELECT 1 FROM todo_task c WHERE c.parent_id = t.id)');
  if (a.keep) guards.push(`EXISTS (SELECT 1 FROM todo_task k WHERE k.id = ${q(a.keep)} AND k.status = 'open' AND k.archived = 0)`);
  if (a.ref) guards.push(`NOT EXISTS (SELECT 1 FROM todo_ref r WHERE r.task_id = t.id AND r.kind = ${q(a.ref.kind)} AND r.value = ${q(a.ref.value)} AND r.removed_at IS NULL)`);
  const recipients = `(SELECT json_group_array(DISTINCT value) FROM json_each(json_array(t.owner_id, t.assignee_id)) WHERE value IS NOT NULL)`;
  const related = [];
  if (a.comment) related.push(`INSERT INTO todo_comment (id,task_id,author_id,body,created_at) SELECT ${q(newId())}, ${q(a.id)}, ${q(actor)}, ${q(a.comment)}, ${q(at)} WHERE ${marker}`);
  if (a.ref) related.push(`INSERT INTO todo_ref (id,task_id,kind,value,created_by,created_at) SELECT ${q(newId())}, ${q(a.id)}, ${q(a.ref.kind)}, ${q(a.ref.value)}, ${q(actor)}, ${q(at)} WHERE ${marker}`);
  const set = [...Object.entries(a.after).map(([k, v]) => `${k} = ${q(v)}`), `updated_at = ${q(at)}`, `updated_by = ${q(actor)}`, 'rev = rev + 1'];
  return [
    insertEvent(op, 't.id', at, actor, a, recipients, `FROM todo_task t WHERE ${guards.join(' AND ')}`),
    ...related,
    `UPDATE todo_task SET ${set.join(', ')} WHERE id = ${q(a.id)} AND rev = ${q(a.rev)} AND ${marker} RETURNING id`,
  ];
}

function projectStatements(a, actor, at) {
  const op = newId(), was = `default_pm_id IS ${q(a.before.default_pm_id)}`;
  const recipients = q(JSON.stringify([a.after.default_pm_id, a.before.default_pm_id].filter(Boolean)));
  return [
    insertEvent(op, 'NULL', at, actor, a, recipients, `WHERE EXISTS (SELECT 1 FROM backlog_project WHERE id = ${q(a.id)} AND ${was})`),
    `UPDATE backlog_project SET default_pm_id = ${q(a.after.default_pm_id)} WHERE id = ${q(a.id)} AND ${was} AND EXISTS (SELECT 1 FROM todo_event WHERE op_id = ${q(op)}) RETURNING id`,
  ];
}

/**
 * Apply `plan` as the human `actor` (a handle). Refuses an agent, a disabled or an
 * unknown principal before anything else; then `backup()`; then the actions in order.
 */
export async function applyPlan(query, plan, { actor, backup, now = () => new Date().toISOString() }) {
  checkPlan(plan);
  const [[p]] = await query([`SELECT id, kind, disabled_at FROM todo_principal WHERE handle = ${q(actor)}`]);
  if (!p) throw new Error(`--actor ${actor}: no such principal`);
  if (p.kind !== 'human') throw new Error(`--actor ${actor} is an agent: only a human applies a tidy plan`);
  if (p.disabled_at) throw new Error(`--actor ${actor} is disabled`);
  await backup();
  const applied = [], skipped = [];
  for (let i = 0; i < plan.actions.length; i += CHUNK) {
    const batch = plan.actions.slice(i, i + CHUNK).map((a) => ({ a, sql: (a.table === 'backlog_project' ? projectStatements : taskStatements)(a, p.id, now()) }));
    const results = await query(batch.flatMap((b) => b.sql));
    let at = 0;
    for (const b of batch) {
      at += b.sql.length;
      (results[at - 1].length ? applied : skipped).push(b.a);
    }
  }
  return { applied, skipped };
}
