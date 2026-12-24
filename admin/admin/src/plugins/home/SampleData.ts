// Kitalált adatsor a tesztekhez és a fejlesztői szerverhez (?minta). A kiadott csomagba nem kerül.
import type { BacklogSource, Item } from './backlog';
import type { Agent, Model, Package } from './model';

export const NOW = 1_798_020_000; // 2026-12-23T09:20:00Z
export const agent = (x: Partial<Agent> & { id: string }): Agent => ({ kind: 'local', name: null, role: null, avatar: null, machine: 'helyi', harness: 'claude', provider: 'anthropic', model: 'claude-opus-5-6',
  repo: 'ceg/bolt', folder: null, state: 'idle', since: NOW - 300, seen: NOW - 300, doing: null, telegram: null, manager: false, package: null, old: false, ...x });
export const pack = (x: Partial<Package> & { id: string }): Package => ({ source: 'backlog', key: null, title: x.id, repo: 'ceg/bolt', updated: NOW - 600, stage: 'taken', lead: null, agents: [], checks: [], text: null, links: [], due: null, ...x });
const facts = { host: 'gep', os: 'Ubuntu 26.04', cores: 2, memory: 4, disk: 40, free: 20, tools: ['claude', 'git'] };
const box = { place: null, purpose: null, access: null, doctor: null, state: 'up' as const, seen: NOW, facts };
const check = (id: string, text: string, state: 'accepted' | 'review' | 'open' | 'rejected') => ({ id, text, state, note: state === 'accepted' ? 'Képernyőkép csatolva' : null, agent: null });

export const model: Model = {
  now: NOW, tasks: { started: 4, ongoing: 11, finished: 2 }, unreadable_boards: 0, backlog: 'ready',
  repos: [{ id: 'ceg/bolt', name: 'bolt', slug: 'ceg/bolt', kind: 'mentat' }, { id: 'ceg/zeno', name: 'zeno', slug: 'ceg/zeno', kind: 'agent' }, { id: 'helyi:jegyzet', name: 'jegyzet', slug: null, kind: 'folder' }],
  machines: [{ ...box, id: 'helyi', name: 'Laptop', purpose: 'Fejlesztés', facts: { ...facts, tools: ['claude', 'codex', 'pi', 'opencode'] } },
    { ...box, id: 'a@egy', name: 'Szerver', access: 'ssh a@egy', doctor: ["ssh a@egy 'fleet doctor ", "'"], facts: { ...facts, free: 1 } }],
  agents: [
    agent({ id: 'zeno', kind: 'always', name: 'Zénó', role: 'flottamenedzser', manager: true, machine: 'a@egy', repo: 'ceg/zeno', telegram: 'zeno_bot', doing: 'Napi kör' }),
    agent({ id: 'anna', kind: 'always', name: 'Anna', machine: 'a@egy', state: 'down' }), agent({ id: 'dani', kind: 'always', name: 'Dani', machine: 'a@egy', repo: null, state: 'off', seen: null, old: true }),
    agent({ id: 's1', doing: 'Fejléc', state: 'working', package: 'k1' }), agent({ id: 's2', harness: 'codex', provider: 'openai', model: 'gpt-6.3', folder: 'bolt-uj', state: 'needs_you', package: 'k1' }),
    agent({ id: 's3', harness: 'pi', provider: null, model: null, repo: 'helyi:jegyzet', doing: 'Jegyzetek rendezése' }), agent({ id: 's4', doing: 'Régi próba', old: true }),
  ],
  packages: [
    pack({ id: 'k1', key: 'BOLT-1', title: 'Új honlap', lead: 's2', agents: ['s1', 's2'], due: '2026-12-20', text: 'A teljes leírás.', links: ['https://github.com/ceg/bolt/pull/3'],
      checks: [check('1', 'Telefonon is olvasható', 'accepted'), check('2', 'Két másodperc alatt betölt', 'review'), check('3', 'A kosár megmarad', 'open')] }),
    pack({ id: 'k2', key: 'BOLT-2', title: 'Számlázás', checks: null }),
  ],
  done: [{ id: 'k0', key: 'BOLT-0', title: 'Tervek', at: NOW - 90_000, agents: ['zeno'] }],
};
export const raw = { schema: 1, readable: true, ...model };

const item = (n: number, x: Partial<Item> = {}): Item => ({ id: `i${n}`, key: `BOLT-${n}`, title: `Tétel ${n}`, stage: 'draft', priority: 2, due: null, project: n % 2 ? 'Bolt' : 'Raktár', updated: NOW - 600, checks: null, ...x });
export function sampleBacklog(items = [item(1, { stage: 'taken', checks: [] }), item(2), item(3, { title: 'Fizetés hűségkártyával' }), item(4)]): BacklogSource & { moves: unknown[] } {
  const moves: unknown[] = [];
  return { moves, read: async () => ({ schema: 1, state: 'ready', items }), move: async m => { moves.push(m); }, item: async () => ({ key: 'BOLT-2', title: 'Tétel 2', stage: 'draft', updated: NOW, due: null, project: 'Raktár', text: 'Részletek', links: [], checks: [check('9', 'Kész', 'open')] }) };
}
export const sampleSources = { model: async () => raw, backlog: sampleBacklog() };
