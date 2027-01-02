// lib/todo-trust.mjs — kinek a tetel-cime kerulhet az ebresztes soraba.
//
// Ugyanaz a bizalmi lista es ugyanaz a szabaly, mint a motorban (engine anytime_engine/trust.py), hogy
// a sor ne mutasson olyan cimet, amit a `mentat-todo` ugyanannak az agensnek visszatart. Sorrend, mint
// ott: ANYTIME_TODO_TRUSTED (az ures is lista) > a box ~/.config/todo/trusted sora > a repo mentat.json-ja
// (csak ahol a repo helye ismert: desktop). Nincs lista = senki nem idegen.
import { readFileSync } from "node:fs";
import { join } from "node:path";

const split = (s) => String(s).split(",").map((x) => x.trim()).filter(Boolean);

function fromManifest(root) {
  if (!root) return null;
  try {
    const l = JSON.parse(readFileSync(join(root, "mentat.json"), "utf8"))?.components?.engine?.todo_trusted;
    return Array.isArray(l) ? l.map(String) : null;
  } catch { return null; }
}

// boxed: a `trusted` fajl sora ehhez a handle-hoz (vagy null).
export function trustedNames(env, boxed, root) {
  if (env.ANYTIME_TODO_TRUSTED !== undefined) return split(env.ANYTIME_TODO_TRUSTED);
  return boxed ? split(boxed) : fromManifest(root);
}

// Idegen: a letrehozo vagy a szoveg utolso iroja nincs a listan. Letrehozo nelkuli sor is idegen.
export function fromStranger(row, names, me) {
  if (!names) return false;
  const ok = new Set([...names, me?.handle].filter(Boolean).flatMap((n) => [n, `p_${n}`]).concat(me?.id || []));
  if (row?.created_by == null) return true;
  return [row.created_by, row.text_updated_by].some((x) => x != null && !ok.has(x));
}
