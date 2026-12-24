// A közös adatmodell a felületen: agent, repozitórium, munkacsomag, gép. A fleet/home_model.py adja.
import { useCallback, useEffect, useRef, useState } from 'react';
import { apiGet } from '../../lib/api';

export const MODEL_PATH = '/api/mentat-home/v1/model';
const STATES = ['needs_you', 'stopped', 'down', 'working', 'background', 'idle', 'unknown', 'off'] as const;
export type AgentState = (typeof STATES)[number];
export type Agent = {
  id: string; kind: 'always' | 'local'; name: string | null; role: string | null; avatar: string | null; machine: string | null; harness: string;
  provider: string | null; model: string | null; repo: string | null; folder: string | null; state: AgentState; since: number | null; seen: number | null;
  doing: string | null; telegram: string | null; manager: boolean; package: string | null; old: boolean;
};
export type Repo = { id: string; name: string; slug: string | null; kind: 'plain' | 'mentat' | 'agent' | 'folder' };
export type CheckState = 'accepted' | 'review' | 'rejected' | 'working' | 'blocked' | 'open' | 'unknown';
export type Check = { id: string; text: string; note: string | null; state: CheckState; agent: string | null };
export type Stage = 'draft' | 'issued' | 'taken' | 'review' | 'hold' | 'done';
export type Package = {
  id: string; source: 'board' | 'backlog'; key: string | null; title: string; repo: string | null; updated: number | null; stage: Stage; lead: string | null;
  agents: string[]; checks: Check[] | null; text: string | null; links: string[]; due: string | null;
};
export type Facts = { host: string; os: string; cores: number | null; memory: number | null; disk: number; free: number; tools: string[] };
export type Machine = {
  id: string; name: string; place: string | null; purpose: string | null; access: string | null; doctor: [string, string] | null;
  state: 'up' | 'silent' | 'loading'; seen: number | null; facts: Facts | null; listed?: boolean;
};
export type Done = { id: string; key: string; title: string; at: number | null; agents: string[] };
export type Tasks = { started: number; ongoing: number; finished: number };
export type Model = {
  now: number; agents: Agent[]; repos: Repo[]; packages: Package[]; machines: Machine[]; done: Done[]; tasks: Tasks | null; unreadable_boards: number; ignored_boxes?: number;
  backlog: 'off' | 'loading' | 'silent' | 'ready';
};

const list = (x: unknown): x is { id: string }[] => Array.isArray(x) && x.every(r => r && typeof (r as { id: unknown }).id === 'string');

/** Más alakú válaszból nem lesz üres felület: null, és a hívó megmondja, hogy nem látja az állapotot. */
export function parseModel(raw: unknown): Model | null {
  const v = raw as (Model & { schema: unknown; readable: unknown }) | null;
  if (!v || v.schema !== 1 || v.readable !== true || typeof v.now !== 'number') return null;
  if (!list(v.agents) || !list(v.repos) || !list(v.packages) || !list(v.machines) || !list(v.done)) return null;
  if (!v.agents.every(a => typeof a.harness === 'string') || !v.packages.every(p => Array.isArray(p.agents) && typeof p.title === 'string')) return null;
  // egy ismeretlen állapotszó nem viheti el az oldalt, és nem is lehet belőle „dolgozik”
  return { ...v, agents: v.agents.map(a => (STATES.includes(a.state) ? a : { ...a, state: 'unknown' })) };
}

export type ModelSource = () => Promise<unknown>;
export const localModel: ModelSource = () => apiGet(MODEL_PATH);
export type Live = { model: Model | null; failed: boolean; reload: () => void };

export function useModel(source: ModelSource, every = 5_000): Live {
  const [live, setLive] = useState<{ model: Model | null; failed: boolean }>({ model: null, failed: false });
  const busy = useRef(false), on = useRef(false);
  const reload = useCallback(async () => {
    if (busy.current) return; // egy lassú válaszra nem torlódik rá a következő
    busy.current = true;
    const m = await source().then(parseModel, () => null);
    busy.current = false;
    if (on.current) setLive(old => (m ? { model: m, failed: false } : { model: old.model, failed: true }));
  }, [source]);
  useEffect(() => {
    on.current = true;
    const load = () => { if (document.visibilityState === 'visible') void reload(); };
    void reload();
    const t = setInterval(load, every);
    document.addEventListener('visibilitychange', load);
    return () => { on.current = false; clearInterval(t); document.removeEventListener('visibilitychange', load); };
  }, [reload, every]);
  return { ...live, reload: () => void reload() };
}
