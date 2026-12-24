// Ki kivel dolgozik, és mi kerül előre. Tiszta függvények, a nézetek ezekből rajzolnak.
import type { Agent, Model, Package } from './model';

export type Group = { key: string; packages: Package[]; lone: Agent | null; agents: Agent[] };
const URGENT: Record<Agent['state'], number> = { needs_you: 0, stopped: 0, down: 0, working: 1, background: 2, idle: 3, unknown: 4, off: 5 };
export const urgent = (a: Agent) => URGENT[a.state] === 0;
export const byUrgency = (a: Agent, b: Agent) => Number(b.manager) - Number(a.manager) || URGENT[a.state] - URGENT[b.state] || (b.seen ?? 0) - (a.seen ?? 0);
const STALE = 7 * 86_400;
const heat = (g: Group) => Math.min(9, ...g.agents.map(a => URGENT[a.state]));
const time = (g: Group) => Math.max(0, ...g.packages.map(p => p.updated ?? 0), g.lone?.seen ?? 0);

/** Akik ugyanazokon a csomagokon dolgoznak, egy csoport. Csomag nélkül a megnyitott munka önmagában áll. */
export function arrange(m: Model, old: boolean) {
  // egy hete nem mozdult csomagon most senki nem dolgozik, akárki nevén van
  const stale = (p: Package) => p.updated !== null && m.now - p.updated > STALE, shown = m.packages.filter(p => old || !stale(p));
  const groups = new Map<string, Group>(), nobody: Package[] = [], busy = new Set<string>();
  for (const p of shown) {
    // a vezető elöl; a többi a csomag sorrendjében
    const ids = [...new Set([p.lead, ...p.agents])], agents = ids.flatMap(id => m.agents.find(a => a.id === id) ?? []);
    if (!agents.length) { nobody.push(p); continue; }
    agents.forEach(a => busy.add(a.id));
    const key = [p.lead, ...agents.map(a => a.id)].join('\n');
    const g = groups.get(key) ?? { key, packages: [], lone: null, agents };
    g.packages.push(p); groups.set(key, g);
  }
  const free = m.agents.filter(a => !busy.has(a.id));
  const lone = free.filter(a => a.kind === 'local' && (old || !a.old));
  for (const a of lone) groups.set(a.id, { key: a.id, packages: [], lone: a, agents: [a] });
  return {
    groups: [...groups.values()].sort((a, b) => heat(a) - heat(b) || time(b) - time(a)), nobody,
    stale: m.packages.filter(stale).length,
    ready: free.filter(a => a.kind === 'always' && !a.old && a.state !== 'off').sort(byUrgency),
    hidden: free.filter(a => a.kind === 'local' && a.old).length,
  };
}

export type RepoRow = { id: string | null; always: Agent[]; local: Agent[] };
/** Az Agentek nézet sorai: repónként az állandók és a megnyitottak. */
export function byRepo(m: Model, old: boolean, machine?: string): { rows: RepoRow[]; hidden: number } {
  const all = m.agents.filter(a => !machine || a.machine === machine), rows = new Map<string | null, RepoRow>();
  for (const a of all.filter(x => old || !x.old).sort(byUrgency)) {
    const r = rows.get(a.repo) ?? { id: a.repo, always: [], local: [] };
    r[a.kind].push(a); rows.set(a.repo, r);
  }
  // az ismeretlen helyű a végére; egyébként az elsőként érkező (vezér, majd sürgősebb) rendez
  return { rows: [...rows.values()].sort((a, b) => Number(a.id === null) - Number(b.id === null)), hidden: all.filter(a => a.old).length };
}

const LOW_DISK = 0.05;
/** Ami magától nem áll helyre. `href`: ahol a részlete látszik. */
export function warnings(m: Model): { text: string; machine?: string; agent?: string }[] {
  return [
    ...m.agents.filter(a => a.state === 'down').map(a => ({ text: `${a.name} leállt.`, agent: a.id })),
    ...m.agents.filter(a => a.state === 'stopped').map(a => ({ text: `${a.name ?? a.doing ?? 'Egy megnyitott munka'} hibával megállt.`, agent: a.id })),
    ...m.machines.filter(x => x.state === 'silent').map(x => ({ text: `${x.name} nem válaszol.`, machine: x.id })),
    ...m.machines.filter(x => x.facts && x.facts.free / x.facts.disk < LOW_DISK).map(x => ({ text: `${x.name} lemeze majdnem tele: ${gb(x.facts!.free)} szabad.`, machine: x.id })),
    ...m.machines.filter(x => x.state === 'up' && x.listed === false).map(x => ({ text: `${x.name}: az állandó agentek listája most nem olvasható.`, machine: x.id })),
    ...(m.unreadable_boards ? [{ text: `${m.unreadable_boards} közös munkatábla nem olvasható.` }] : []),
    ...(m.ignored_boxes ? [{ text: 'A ~/.config/mentat/home.json hibás: egy sora vagy az egész fájl nem értelmezhető, vagy egy szerver kétszer szerepel.' }] : []),
    ...(m.backlog === 'silent' ? [{ text: 'A backlog most nem frissül.' }] : []),
  ];
}
export const gb = (n: number) => `${n.toLocaleString('hu-HU')} GB`;
/** Aki él és nem régóta csendes: ugyanaz a kör, amit az Agentek nézet alapból mutat. */
export const running = (a: Agent) => !a.old && a.state !== 'off' && a.state !== 'down' && a.state !== 'unknown';
