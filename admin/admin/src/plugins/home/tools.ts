// Codex, Pi, OpenCode: fenn van-e és be van-e lépve. Csak olvasás; a helyi szolgáltatás a háttérben kérdez.
import { useEffect, useState } from 'react';
import { ApiError, apiGet, apiSend } from '../../lib/api';

export const TOOLS_PATH = '/api/mentat-home/v1/tools';
const CHECK_MS = 2_000, IDLE_MS = 60_000;
export const TOOL_NAMES = { codex: 'Codex', pi: 'Pi', opencode: 'OpenCode' } as const;
const STATES = ['ok', 'out', 'unknown', 'checking'];

export type Tool = { tool: keyof typeof TOOL_NAMES; installed: boolean; state: 'ok' | 'out' | 'unknown' | 'checking'; providers: string[]; mentat?: 'none' | 'old' | 'fresh' | null };
export type ToolsSource = { read: () => Promise<unknown>; install: (tool: string) => Promise<unknown> };
export const localTools: ToolsSource = { read: () => apiGet(TOOLS_PATH), install: tool => apiSend('POST', TOOLS_PATH, { install: tool }) };

/** Ismeretlen alak = null: abból nem lehet sem „belépve”, sem „nincs belépve”. */
export function parseTools(raw: unknown): Tool[] | null {
  const v = raw as { schema?: unknown; tools?: unknown } | null;
  if (!v || v.schema !== 1 || !Array.isArray(v.tools)) return null;
  const ok = v.tools.every((t: Tool | null) => t && Object.hasOwn(TOOL_NAMES, t.tool) && typeof t.installed === 'boolean'
    && STATES.includes(t.state) && Array.isArray(t.providers) && t.providers.every(p => typeof p === 'string'));
  return ok ? v.tools as Tool[] : null;
}

export function useTools(source: ToolsSource) {
  const [tools, setTools] = useState<Tool[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [turn, setTurn] = useState(0);
  const checking = !!tools?.some(t => t.state === 'checking');
  useEffect(() => {
    let alive = true;
    const load = async () => {
      const v = await source.read().then(parseTools, () => null);
      if (!alive) return;
      setTools(v); setFailed(!v);
    };
    const go = () => { if (document.visibilityState === 'visible') void load(); };
    void load();
    const t = setInterval(go, checking ? CHECK_MS : IDLE_MS);
    document.addEventListener('visibilitychange', go);
    return () => { alive = false; clearInterval(t); document.removeEventListener('visibilitychange', go); };
  }, [source, checking, turn]);
  /** Null, ha sikerült; különben a kiírható ok. */
  const install = async (tool: string): Promise<string | null> => {
    try { await source.install(tool); setTurn(n => n + 1); return null; } catch (e) {
      const own = e instanceof ApiError && (e.body as { error?: unknown } | null)?.error;
      return typeof own === 'string' ? own : 'Most nem sikerült. Próbáld újra.';
    }
  };
  return { tools, failed, install };
}
