// Amit minden jelvény elér: a modell, és az adatlapok címe. Az adatlap cím, nem ablak: vissza lehet belőle lépni, és el lehet küldeni.
import { createContext, useContext } from 'react';
import type { Model } from './model';

export type Detail = 'agent' | 'csomag' | 'gep' | 'repo';
export const to = (kind: Detail, id: string) => `#${kind}/${encodeURIComponent(id)}`;
export const SharedContext = createContext<Model | null>(null);
export function useShared(): Model {
  const m = useContext(SharedContext);
  if (!m) throw new Error('A jelvénynek kell a közös modell.');
  return m;
}
