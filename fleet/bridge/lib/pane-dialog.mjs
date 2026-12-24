// lib/pane-dialog.mjs — MI az engedelykero ablak a pane-ben (a pane-guard.mjs csak azt mondja meg, HOGY all-e).
//
// A Claude Code sajat ablaka (2.1.356, valodi felvetelek: test/fixtures/dialog-windows.mjs):
//   ──── (0. oszloptol) · cim · leiras · ╌╌╌╌ · a parancs torzse · ╌╌╌╌ · │ az ok · ⚠ idokorlat · kerdes · opciok
// A torzs sorai mindig behuzva allnak, ezert a 0. oszlopbol indulo vonalat a parancs nem
// hamisithatja. Kis pane-ben az ablak teteje kilog: ilyenkor cim es leiras nincs (cut).
// A regi hook-ablaknal nincs vonal: ott a kerdes folotti osszefuggo blokk szamit.
//
// A parancs torzse SOHA nem megy ki (titok is lehet benne): csak az ujjlenyomatba es a
// transzkript-parositasba (pending-call.mjs) kerul.
import { createHash } from "node:crypto";
import { TAIL_LINES, permissionDialog } from "./pane-guard.mjs";

const QUESTION = /Do you want to [^\n]{0,200}\?/;
const OPTION = /^(?:❯\s*)?(\d)\.\s+(.+)$/;
const FOOTER = /^(?:esc|tab|enter|ctrl|shift|↑|↓)\b|^[↑↓]/i;
const HOOK = /^Hook\b.*\brequires confirmation\b/;
const PLUGIN = /\[plugin:[^\]\s]{1,80}\]/;
const TOP = /^[─━]{20,}\s*$/, EDGE = /^╌{20,}\s*$/;
const TIMED = /automatically block this request in (\d+):(\d\d)/;
const HEAD_MAX = 12; // vonal nelkuli ablaknal ennyi sor a kerdes folott tartozhat hozza
const clip = (s, n = 200) => (s.length > n ? s.slice(0, n - 1) + "…" : s);
const strip = (l) => l.replace(/^[\s│|╭╰─]+/, "").replace(/[\s│|╮╯─]+$/, "");
const flat = (ls) => ls.join(" ").replace(/\s+/g, " ").trim();
// Szokoz es keretvonal nelkul: a tordelestol fuggetlen osszevetes a parancs szovegevel.
export const squash = (s) => String(s ?? "").replace(/[\s│]+/g, "");

function firstSentence(t) {
  const m = t.match(/^.*?[.!?](?=\s|$)/);
  return clip(m ? m[0] : t);
}

// Az opciok; a tort sor a megelozo opciohoz tartozik (kulonben a hatso "No" elveszne).
function readOptions(lines) {
  const out = [];
  for (const l of lines) {
    const m = l.match(OPTION);
    if (m) out.push({ key: m[1], label: m[2].trim() });
    else if (!out.length && !l) continue;
    else if (!out.length || !l || FOOTER.test(l)) break;
    else out[out.length - 1].label += ` ${l}`;
  }
  return out.map((o) => ({ key: o.key, label: clip(o.label, 80) }));
}

const lastIndex = (ls, from, re) => { let i = from; while (i >= 0 && !re.test(ls[i])) i--; return i; };

function readFramed(raw, q, low) {
  const up = lastIndex(raw, low - 1, EDGE);
  const top = up >= 0 ? lastIndex(raw, up - 1, TOP) : -1;
  const cut = top < 0;
  const head = cut ? [] : raw.slice(top + 1, up).map(strip).filter(Boolean);
  const reason = raw.slice(low + 1, q).filter((l) => /^ │/.test(l)).map(strip);
  return { from: cut ? 0 : top + 1, cut, title: head[0] || "", description: flat(head.slice(1)), reason,
    bodyKey: squash(raw.slice(cut && up < 0 ? 0 : up + 1, low).join("")) };
}

function readPlain(lines, q) {
  let s = q;
  while (s > 0 && lines[s - 1] !== "" && q - s < HEAD_MAX) s--;
  const head = lines.slice(s, q);
  const hi = head.findIndex((l) => HOOK.test(l));
  return { from: s, cut: false, title: hi >= 0 ? "" : head.find(Boolean) || "", description: "",
    reason: hi >= 0 ? head.slice(hi) : [], bodyKey: "" };
}

// {fingerprint, title, description, agent, source, hook, why, timedMs, cut, bodyKey, question, options} vagy null.
export function readDialog(text) {
  if (!permissionDialog(text)) return null;
  const raw = text.replace(/\s+$/, "").split("\n").slice(-TAIL_LINES);
  const lines = raw.map(strip);
  const q = lastIndex(lines, lines.length - 1, QUESTION);
  if (q < 0) return null;
  const low = lastIndex(raw, q - 1, EDGE);
  const w = low >= 0 ? readFramed(raw, q, low) : readPlain(lines, q);
  const options = readOptions(lines.slice(q + 1));
  const hi = w.reason.findIndex((l) => HOOK.test(l));
  const plugin = w.reason.join(" ").match(PLUGIN)?.[0] || "";
  const why = firstSentence(flat(w.reason.slice(hi + 1)).replace(/\[(?:plugin:)?[^\]\s]{1,80}\]/g, "").trim());
  const between = flat(lines.slice(Math.max(low, w.from), q)).match(TIMED);
  // A visszaszamlalo masodpercenkent mas: a ⚠-bekezdes nem resze az azonossagnak.
  const notice = raw.findIndex((l, i) => i >= w.from && i > low && i < q && /^\s*⚠/.test(l));
  const block = [...lines.slice(w.from, notice >= 0 ? notice : q), lines[q], ...options.map((o) => `${o.key}. ${o.label}`)];
  return {
    fingerprint: createHash("sha256").update(block.join("\n")).digest("hex").slice(0, 12),
    title: clip(w.title, 120), description: clip(w.description), agent: / · from the .+ agent$/.test(w.title),
    source: plugin || (hi >= 0 ? clip(w.reason[hi]) : "") || clip(w.title, 120), hook: hi >= 0 ? clip(w.reason[hi]) : "",
    why, timedMs: between ? (Number(between[1]) * 60 + Number(between[2])) * 1000 : 0,
    cut: w.cut, bodyKey: w.bodyKey, question: clip(lines[q]), options,
  };
}
