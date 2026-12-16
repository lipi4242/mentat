// Plan the one-off tidy of existing todo rows (design §2.6, rules T1–T5). Pure: it
// takes a snapshot (loadSnapshot in todo-tidy-apply.mjs) and returns actions, each
// with the rev it was planned against, so the apply step can skip a row that moved.
// No product name lives here: prefixes and handles come from the caller's argv.
import { insideRepo } from '../../src/lib/repo-path.mjs';
export const SCHEMA = 'mentat.todo-tidy/1';
const DAY = 864e5;

/** Casefold, drop emoji, punctuation and symbols, collapse spaces. */
export function normTitle(s) {
  return s.normalize('NFKC').toLowerCase()
    .replace(/[\p{P}\p{S}\p{Extended_Pictographic}‍️]/gu, ' ').replace(/\s+/g, ' ').trim();
}

/** The next position after `last`: the rule of `after` in src/plugins/todo/tree.ts. */
export function after(last) {
  if (last === null) return 'U';
  for (let i = last.length - 1; i >= 0; i--) {
    if (last[i] < '~') return last.slice(0, i) + String.fromCharCode(last.charCodeAt(i) + 1);
  }
  return `${last}U`;
}

/** `PREFIX=handle` → { prefix, handle }. */
export function parseSetPm(s) {
  const m = /^([A-Z][A-Z0-9]{0,7})=(\S+)$/.exec(s);
  if (!m) throw new Error(`--set-pm wants PREFIX=handle, got "${s}"`);
  return { prefix: m[1], handle: m[2] };
}

const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
const groupBy = (list, key) => {
  const m = new Map();
  for (const x of list) { const k = key(x); if (k !== null) m.set(k, [...(m.get(k) ?? []), x]); }
  return [...m.values()];
};

export function buildPlan(snap, { stripPrefix = [], setPm = [], today = new Date().toISOString().slice(0, 10) } = {}) {
  const rows = new Map(snap.tasks.map((r) => [r.id, { ...r }]));
  const nEvents = new Map(snap.eventCounts.map((e) => [e.task_id, e.n]));
  const actions = [], report = [];
  const act = (rule, row, set, extra = {}) => {
    const before = Object.fromEntries(Object.keys(set).map((k) => [k, row[k] ?? null]));
    actions.push({ rule, id: row.id, rev: row.rev, before, after: set, ...extra });
    Object.assign(row, set); row.rev += 1;
  };
  const all = () => [...rows.values()];
  const kids = (id) => all().filter((r) => r.parent_id === id).sort((a, b) => cmp(a.position, b.position) || cmp(a.id, b.id));
  const live = (r) => r.status === 'open' && !r.archived && r.kind === 'todo';
  // most events first, then the oldest
  const rank = (a, b) => ((nEvents.get(b.id) ?? 0) - (nEvents.get(a.id) ?? 0)) || cmp(a.created_at, b.created_at) || cmp(a.id, b.id);
  const strip = (title) => {
    const p = stripPrefix.find((x) => title.startsWith(x));
    return p && title.slice(p.length).trim() ? title.slice(p.length).trim() : title;
  };

  // T1: list headers — strip a prefix; merge roots with the same owner and normalized title.
  const roots = all().filter((r) => r.parent_id === null && live(r));
  for (const g of groupBy(roots, (r) => (normTitle(strip(r.title)) ? `${r.owner_id}\0${normTitle(strip(r.title))}` : null))) {
    if (!g.some((r) => kids(r.id).length)) continue; // childless roots are plain todos: T2's job
    const plain = g.filter((r) => strip(r.title) === r.title);
    const target = [...(plain.length ? plain : g)].sort(rank)[0];
    if (strip(target.title) !== target.title) act('T1', target, { title: strip(target.title) });
    let pos = kids(target.id).at(-1)?.position ?? null;
    for (const src of g.filter((r) => r !== target)) {
      for (const k of kids(src.id)) act('T1', k, { parent_id: target.id, position: (pos = after(pos)) });
      act('T1', src, { archived: 1 }, { empty: true });
    }
  }

  // T2: duplicate leaves in the same list (after T1), same owner and normalized title.
  const listOf = (r) => { let x = r; while (x.parent_id && rows.has(x.parent_id)) x = rows.get(x.parent_id); return x.id; };
  const dupKey = (r) => (live(r) && normTitle(r.title) ? `${r.owner_id}\0${r.parent_id ? listOf(r) : ''}\0${normTitle(r.title)}` : null);
  for (const g of groupBy(all(), dupKey)) {
    if (g.length < 2) continue;
    const [keep, ...rest] = [...g].sort(rank);
    for (const r of rest) {
      if (kids(r.id).length) report.push({ rule: 'T2', id: r.id, reason: `duplicate of ${keep.id} but has children: merge by hand` });
      else act('T2', r, { archived: 1 }, { keep: keep.id, comment: `duplicate of ${keep.id}` });
    }
  }

  // T3: report only, never applied.
  const cutoff = new Date(Date.parse(`${today}T00:00:00Z`) - 30 * DAY).toISOString().slice(0, 10);
  for (const r of all().filter((x) => x.status === 'open' && !x.archived)) {
    const parent = r.parent_id ? rows.get(r.parent_id) : null;
    if (r.repeat_rule && r.due_date && r.due_date < cutoff) report.push({ rule: 'T3', id: r.id, reason: `repeating, due ${r.due_date} (over 30 days past)` });
    if (parent && (parent.status !== 'open' || parent.archived)) report.push({ rule: 'T3', id: r.id, reason: `open under a ${parent.archived ? 'archived' : parent.status} parent` });
  }

  // T4: only on an explicit --set-pm. Sets the project's default PM; never reassigns an
  // item. Importer-owned items get the PM by inheritance (server side); an item with an
  // explicit owner who is not that PM is ambiguous and only reported.
  const importers = new Set(snap.principals.filter((p) => (p.scopes ?? '').split(/\s+/).includes('todo:import')).map((p) => p.id));
  for (const { prefix, handle } of setPm.map(parseSetPm)) {
    const proj = snap.projects.find((p) => p.prefix === prefix);
    if (!proj) throw new Error(`--set-pm ${prefix}=${handle}: no project with prefix ${prefix}`);
    const pm = snap.principals.find((p) => p.handle === handle && !p.disabled_at);
    if (!pm) throw new Error(`--set-pm ${prefix}=${handle}: no active principal @${handle}`);
    if (proj.default_pm_id !== pm.id) {
      actions.push({ rule: 'T4', table: 'backlog_project', id: proj.id, rev: null, before: { default_pm_id: proj.default_pm_id ?? null }, after: { default_pm_id: pm.id } });
    }
    for (const it of snap.items.filter((i) => i.project_id === proj.id)) {
      const r = rows.get(it.task_id);
      if (r && r.status === 'open' && !importers.has(r.owner_id) && r.owner_id !== pm.id) {
        report.push({ rule: 'T4', id: r.id, reason: `${prefix} item has its own PM (${r.owner_id}), not @${handle}: left as is, decide by hand` });
      }
    }
  }

  // T5: `brain: <repo-relative path>.md` in an open description → a brain ref (needs todo_ref).
  if (snap.refs) {
    const have = new Set(snap.refs.map((x) => `${x.task_id}\0${x.kind}\0${x.value}`));
    for (const r of all().filter((x) => x.status === 'open' && !x.archived && x.description)) {
      for (const [, path] of r.description.matchAll(/\bbrain:\s*([^\s'"`<>()]+?\.md)(?![\w/.-])/g)) {
        if (!insideRepo(path) || path.length > 500) continue;
        if (have.has(`${r.id}\0brain\0${path}`)) continue;
        have.add(`${r.id}\0brain\0${path}`);
        act('T5', r, {}, { ref: { kind: 'brain', value: path } });
      }
    }
  }

  const summary = {};
  for (const a of actions) summary[a.rule] = (summary[a.rule] ?? 0) + 1;
  return { schema: SCHEMA, actions, report, summary };
}
