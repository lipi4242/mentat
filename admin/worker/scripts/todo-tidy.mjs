#!/usr/bin/env node
// Tidy existing todo rows (design §2.6): the agent plans, the owner reads, a human applies.
//
//   node scripts/todo-tidy.mjs --local|--remote [--out plan.json] [--strip-prefix "X: "]… [--set-pm PREFIX=handle]…
//   node scripts/todo-tidy.mjs --local|--remote --apply plan.json --actor <human handle>
//
// Tidy only proposes: the default mode only reads the database, writes the plan
// file (mode 0600: it holds titles) and prints a summary. Nothing PM-related
// happens without an explicit --set-pm per project. --apply refuses an agent principal, takes
// `export.mjs --backup` first, applies each action with a rev guard and one event,
// and lists what it skipped. Prefixes and handles come only from this command line.
// Rules T1–T5: scripts/lib/todo-tidy-plan.mjs. SQL: scripts/lib/todo-tidy-apply.mjs.
import { execFileSync } from 'node:child_process';
import { chmodSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { WORKER_DIR, d1Query, flag, parseTarget } from './lib/d1.mjs';
import { buildPlan } from './lib/todo-tidy-plan.mjs';
import { applyPlan, loadSnapshot } from './lib/todo-tidy-apply.mjs';

const USAGE = 'usage: node scripts/todo-tidy.mjs --local|--remote [--out plan.json] [--strip-prefix P]… [--set-pm PREFIX=handle]…\n' +
  '       node scripts/todo-tidy.mjs --local|--remote --apply plan.json --actor <human handle>';
const argv = process.argv.slice(2);
const target = parseTarget(argv);
const many = (name) => argv.flatMap((a, i) => (a === name && argv[i + 1] !== undefined ? [argv[i + 1]] : []));
const line = (a) => `  ${a.rule} ${a.table ?? 'task'} ${a.id}${a.rev === null ? '' : ` rev ${a.rev}`}: ${JSON.stringify(a.before)} → ${JSON.stringify(a.ref ?? a.after)}`;

if (!target || (argv.includes('--apply') && !(flag(argv, '--apply') && flag(argv, '--actor')))) {
  console.error(USAGE);
  process.exit(1);
}

const query = d1Query(target);
try {
  const planFile = flag(argv, '--apply');
  if (planFile) {
    const plan = JSON.parse(readFileSync(planFile, 'utf8'));
    if (plan.target !== target) throw new Error(`the plan was made against --${plan.target}, not --${target}`);
    const backup = async () => {
      execFileSync('node', [join(WORKER_DIR, 'scripts', 'export.mjs'), `--${target}`, '--backup'], { stdio: ['ignore', 'inherit', 'inherit'] });
    };
    const { applied, skipped } = await applyPlan(query, plan, { actor: flag(argv, '--actor'), backup });
    console.log(`todo-tidy: applied ${applied.length}, skipped ${skipped.length} (moved since the plan or no longer applicable)`);
    for (const a of skipped) console.log(line(a));
    process.exit(skipped.length ? 3 : 0);
  }
  const out = flag(argv, '--out') ?? 'plan.json';
  const options = { stripPrefix: many('--strip-prefix'), setPm: many('--set-pm') };
  const plan = { ...buildPlan(await loadSnapshot(query), options), target, generated_at: new Date().toISOString(), options };
  writeFileSync(out, JSON.stringify(plan, null, 2) + '\n', { mode: 0o600 });
  chmodSync(out, 0o600);
  console.log(`todo-tidy: ${plan.actions.length} action(s) ${JSON.stringify(plan.summary)}, ${plan.report.length} report line(s) → ${out}`);
  for (const a of plan.actions) console.log(line(a));
  for (const r of plan.report) console.log(`  ${r.rule} report ${r.id}: ${r.reason}`);
  console.log('Nothing was written to the database. Read the plan, then: --apply <plan> --actor <human handle>');
} catch (err) {
  console.error(`todo-tidy: ${err instanceof Error ? err.message : err}`);
  process.exit(/agent|disabled|no such principal/.test(String(err)) ? 2 : 1);
}
