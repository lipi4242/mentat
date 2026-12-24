// A backlog: egyetlen sorrend, amit minden szűrés ugyanúgy mutat.
import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, apiGet, apiSend } from '../../lib/api';
import type { Check, Stage } from './model';

const BASE = '/api/mentat-home/v1/';
export type Item = { id: string; key: string; title: string; stage: Stage; priority: number | null; due: string | null; project: string | null; updated: number | null; checks: Check[] | null };
export type Backlog = { state: 'off' | 'loading' | 'silent' | 'ready'; items: Item[] };
export type Move = { item: string; before?: string; after?: string };
export type ItemSource = (id: string) => Promise<unknown>;
export type BacklogSource = { read: () => Promise<unknown>; move: (m: Move) => Promise<unknown>; item: ItemSource };
export const localBacklog: BacklogSource = {
  read: () => apiGet(BASE + 'backlog'), move: m => apiSend('POST', BASE + 'order', m), item: id => apiSend('POST', BASE + 'item', { item: id }),
};

export function parseBacklog(raw: unknown): Backlog | null {
  const v = raw as { schema?: unknown; state?: unknown; items?: unknown } | null;
  if (!v || v.schema !== 1 || !['off', 'loading', 'silent', 'ready'].includes(v.state as string) || !Array.isArray(v.items)) return null;
  return v.items.every(i => i && typeof i.id === 'string' && typeof i.title === 'string') ? { state: v.state as Backlog['state'], items: v.items as Item[] } : null;
}

/** A tétel új helye a teljes listában; a szomszéd lehet a szűrt nézetből való. */
export function moved(items: Item[], m: Move): Item[] {
  const it = items.find(i => i.id === m.item), rest = items.filter(i => i.id !== m.item), at = rest.findIndex(i => i.id === (m.before ?? m.after));
  return it && at >= 0 ? [...rest.slice(0, at + (m.before ? 0 : 1)), it, ...rest.slice(at + (m.before ? 0 : 1))] : items;
}

export function useBacklog(source: BacklogSource) {
  const [data, setData] = useState<Backlog | null>(null), [error, setError] = useState<string | null>(null);
  // a mozgatások egymás után mennek ki; ami egy mozgatás előtt vagy közben olvasódott, az már a régi sorrend
  const queue = useRef<Promise<unknown>>(Promise.resolve()), waiting = useRef(0), moves = useRef(0);
  const load = useCallback(async () => {
    const before = moves.current, v = await source.read().then(parseBacklog, () => null);
    if (waiting.current || before !== moves.current) return v;
    if (v) setData(v);
    setError(v ? null : 'A lista most nem frissül.');
    return v;
  }, [source]);
  const wait = data?.state === 'loading' ? 3_000 : 60_000;
  useEffect(() => {
    void load();
    const t = setInterval(() => { if (document.visibilityState === 'visible') void load(); }, wait);
    return () => clearInterval(t);
  }, [load, wait]);
  const move = async (m: Move) => {
    setData(d => d && { ...d, items: moved(d.items, m) });
    moves.current += 1; waiting.current += 1;
    const sent = queue.current.then(() => source.move(m));
    queue.current = sent.catch(() => undefined);
    const failed = await sent.then(() => null, (e: unknown) => ({ own: e instanceof ApiError && (e.body as { error?: unknown } | null)?.error }));
    waiting.current -= 1;
    if (!failed) { setError(null); return; }
    await load(); // a kiszolgáló sorrendje igaz, nem a képernyőé
    setError(typeof failed.own === 'string' ? failed.own : 'Az áthelyezés nem sikerült, a sorrend nem változott.');
  };
  return { data, error, move, reload: load };
}
