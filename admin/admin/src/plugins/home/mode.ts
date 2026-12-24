// Világos / sötét / rendszer. Csak ezen a gépen, a böngészőben; hiányzó tárolónál a rendszeré.
import { useEffect, useState } from 'react';

export type Mode = 'rendszer' | 'vilagos' | 'sotet';
const KEY = 'mentat-home-tema';
export function loadMode(): Mode {
  try { const v = localStorage.getItem(KEY); return v === 'vilagos' || v === 'sotet' ? v : 'rendszer'; } catch { return 'rendszer'; }
}
export function saveMode(m: Mode) { try { localStorage.setItem(KEY, m); } catch { /* privát ablak: a választás erre a megnyitásra szól */ } }

export function useDark(mode: Mode): boolean {
  const [system, setSystem] = useState(() => window.matchMedia('(prefers-color-scheme: dark)').matches);
  useEffect(() => {
    const q = window.matchMedia('(prefers-color-scheme: dark)'), on = () => setSystem(q.matches);
    q.addEventListener('change', on);
    return () => q.removeEventListener('change', on);
  }, []);
  return mode === 'rendszer' ? system : mode === 'sotet';
}
