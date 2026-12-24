// A közös szótár: minden nézet ugyanazokkal a szavakkal nevezi meg ugyanazt.
import type { Agent, AgentState, CheckState, Repo, Stage } from './model';

/** Távoli címről nyitva: a fiókok és a belépés a géphez kötöttek, ott nem látszanak. */
export const outside = () => !['localhost', '127.0.0.1'].includes(window.location.hostname);

export const STATE: Record<AgentState, string> = {
  needs_you: 'Rád vár', stopped: 'Hibával megállt', down: 'Leállt', working: 'Dolgozik', background: 'Háttérben dolgozik',
  idle: 'Kész, feladatra vár', unknown: 'Állapota nem ismert', off: 'Kikapcsolva',
};
export const CHECK: Record<CheckState, string> = {
  accepted: 'Elfogadva', review: 'Elfogadásra vár', rejected: 'Javítást kértek', working: 'Folyamatban', blocked: 'Elakadt', open: 'Nyitott', unknown: 'Nem ismert',
};
export const STAGE: Record<Stage, string> = { draft: 'Nyitott', issued: 'Kiadva', taken: 'Folyamatban', review: 'Ellenőrzésen', hold: 'Szünetel', done: 'Befejezett' };
export const REPO: Record<Repo['kind'], string> = {
  plain: 'Repozitórium', mentat: 'Repozitórium Mentat-aggyal: indítható belőle fejlesztő', agent: 'Agent-repozitórium: állandó agent fut belőle', folder: 'Mappa, nem repozitórium',
};
const HARNESS: Record<string, string> = { claude: 'Claude Code', codex: 'Codex', opencode: 'OpenCode', pi: 'Pi' };
export const harnessName = (h: string) => HARNESS[h] ?? h;
const PROVIDER: Record<string, string> = { anthropic: 'Anthropic', openai: 'OpenAI', 'openai-codex': 'OpenAI', openrouter: 'OpenRouter', deepseek: 'DeepSeek', google: 'Google' };
export const providerName = (p: string) => PROVIDER[p] ?? p;

const minutes = (at: number, now: number) => Math.max(0, Math.floor((now - at) / 60));
/** „5 perce”, a jelvényen röviden: „5 p”. */
export function ago(at: number | null, now: number, short = false): string {
  if (at === null) return short ? '–' : 'nem ismert';
  const m = minutes(at, now), [n, long, brief] = m < 60 ? [m, 'perce', 'p'] : m < 1440 ? [Math.floor(m / 60), 'órája', 'ó'] : [Math.floor(m / 1440), 'napja', 'n'];
  return m < 1 ? 'most' : `${n} ${short ? brief : long}`;
}
/** Akinek neve van, azt a neve, a megnyitott munkát a címe azonosítja. */
export const agentName = (a: Agent) => a.name ?? a.doing ?? harnessName(a.harness);
export const monogram = (name: string) => name.split(/[\s–-]+/).filter(w => /^\p{L}/u.test(w)).slice(0, 2).map(w => w[0].toUpperCase()).join('') || '?';
