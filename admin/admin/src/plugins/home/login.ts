// A Claude-fiókok belépése ezen a gépen. A kód csak a küldő kérés törzsében él: nem tároljuk, nem írjuk URL-be.
import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, apiGet, apiSend } from '../../lib/api';
import { outside } from './words';

export const LOGIN_PATH = '/api/mentat-home/v1/login';
const SOON_MS = 3 * 86_400_000, IDLE_MS = 300_000, OPEN_MS = 2_000, SEEN = 'mentat-home-belepve';

const PHASES = ['browser', 'checking', 'done', 'failed', 'expired', 'cancelled'] as const;
export type Phase = (typeof PHASES)[number];
export type Account = { account: string; state: 'ok' | 'out' | 'unknown'; email: string | null; expires_at: string | null; login: Phase | null };
export type LoginView = { installed: boolean; accounts: Account[] };
export type LoginAction = { action: 'start' | 'cancel'; account: string } | { action: 'code'; account: string; code: string };
export type LoginSource = { read: () => Promise<unknown>; send: (a: LoginAction) => Promise<unknown>; now: () => number };

export const localLogin: LoginSource = {
  read: async () => (outside() ? { schema: 1, installed: false, accounts: [] } : apiGet(LOGIN_PATH)), send: a => apiSend('POST', LOGIN_PATH, a), now: () => Date.now(),
};

/** Ismeretlen alak = null: abból nem lehet „belépve”. */
export function parseLogin(raw: unknown): LoginView | null {
  const v = raw as { schema?: unknown; installed?: unknown; accounts?: unknown } | null;
  if (!v || v.schema !== 1 || typeof v.installed !== 'boolean' || !Array.isArray(v.accounts)) return null;
  const text = (x: unknown) => x === null || typeof x === 'string';
  const ok = v.accounts.every((a: Account | null) => a && typeof a.account === 'string' && ['ok', 'out', 'unknown'].includes(a.state)
    && text(a.email) && text(a.expires_at) && (a.login === null || PHASES.includes(a.login)));
  return ok ? { installed: v.installed, accounts: v.accounts as Account[] } : null;
}

export const isOpen = (a: Account) => a.login === 'browser' || a.login === 'checking';
export const accountName = (a: Account) => (a.account === 'shared' ? 'Alapfiók' : a.account);
export function daysLeft(a: Account, now: number): number | null {
  const t = a.expires_at ? Date.parse(a.expires_at) : NaN;
  return a.state === 'ok' && Number.isFinite(t) ? Math.max(0, Math.ceil((t - now) / 86_400_000)) : null;
}
const soon = (a: Account, now: number) => a.state === 'ok' && !!a.expires_at && Date.parse(a.expires_at) - now < SOON_MS;

function seen(): string[] {
  try { const v = JSON.parse(localStorage.getItem(SEEN) ?? '[]'); return Array.isArray(v) ? v : []; } catch { return []; }
}
function remember(v: LoginView) {
  try { localStorage.setItem(SEEN, JSON.stringify([...new Set([...seen(), ...v.accounts.filter(a => a.state === 'ok').map(a => a.account)])])); } catch { /* privát ablak */ }
}
/** Csak az kér figyelmet, ami működött, és most nem, vagy mindjárt lejár. Egy sosem használt fiók nem. */
export const needsLogin = (v: LoginView | null, now: number) =>
  (v?.accounts ?? []).filter(a => !isOpen(a) && (soon(a, now) || (a.state === 'out' && seen().includes(a.account))));

export type Logins = { view: LoginView | null; error: string | null; now: number; act: (a: LoginAction) => Promise<string | null> };

export function useLogins(source: LoginSource): Logins {
  const [view, setView] = useState<LoginView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);
  const load = useCallback(async () => {
    try {
      const v = parseLogin(await source.read());
      if (!alive.current) return;
      if (v) { remember(v); setView(v); }
      setError(v ? null : 'A belépés állapota most nem olvasható.');
    } catch { if (alive.current) setError('A belépés állapota most nem olvasható.'); }
  }, [source]);
  const busy = !!view?.accounts.some(isOpen);
  useEffect(() => {
    alive.current = true; void load();
    const go = () => { if (document.visibilityState === 'visible') void load(); };
    const t = setInterval(go, busy ? OPEN_MS : IDLE_MS);
    document.addEventListener('visibilitychange', go);
    return () => { alive.current = false; clearInterval(t); document.removeEventListener('visibilitychange', go); };
  }, [load, busy]);
  const act = async (a: LoginAction) => {
    try { await source.send(a); return null; } catch (e) {
      const own = e instanceof ApiError && (e.body as { error?: unknown } | null)?.error;
      return typeof own === 'string' ? own : 'Nem sikerült. Próbáld újra.';
    } finally { await load(); }
  };
  return { view, error, now: source.now(), act };
}
