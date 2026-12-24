// lib/pending-call.mjs — az ablakhoz tartozo, valaszra varo eszkozhivas a transzkriptbol: {description, task} vagy null.
//
// Miert: 80x24-es pane-ben egy hosszabb parancs ablakanak a teteje (cim, leiras) nem latszik, es
// egy segedagens ablaka nem mondja meg, milyen feladaton dolgozik. Csak akkor ad valamit, ha
// PONTOSAN EGY fuggo hivas parancsa egyezik az ablakban lathatoval: masik hivas leirasat mutatni
// felrevezetne a jovahagyot. Csak olvas, sosem dob; a parancs torzse nem kerul az eredmenybe.
import { closeSync, openSync, readFileSync, readSync, readdirSync, statSync } from "node:fs";
import { basename, join } from "node:path";
import { findTranscript, sizeOf } from "./transcript.mjs";
import { squash } from "./pane-dialog.mjs";

const TAIL = 1024 * 1024, MAX_FILES = 12, MIN_KEY = 8;

function tailLines(path) {
  let fd;
  try {
    fd = openSync(path, "r");
    const size = sizeOf(path), from = Math.max(0, size - TAIL);
    const buf = Buffer.alloc(size - from);
    const n = readSync(fd, buf, 0, buf.length, from);
    const lines = buf.subarray(0, n).toString("utf8").split("\n");
    return from ? lines.slice(1) : lines;
  } catch { return []; } finally { if (fd !== undefined) closeSync(fd); }
}

function openCalls(path) {
  const open = new Map();
  for (const l of tailLines(path)) {
    if (!l.includes('"tool_use"') && !l.includes('"tool_result"')) continue;
    let content;
    try { content = JSON.parse(l)?.message?.content; } catch { continue; }
    for (const b of Array.isArray(content) ? content : []) {
      if (b?.type === "tool_use") open.set(b.id, b.input || {});
      else if (b?.type === "tool_result") open.delete(b.tool_use_id);
    }
  }
  return [...open.values()];
}

function subagentFiles(main) {
  const dir = join(main.replace(/\.jsonl$/, ""), "subagents");
  try {
    return readdirSync(dir).filter((f) => f.endsWith(".jsonl")).map((f) => join(dir, f))
      .sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs).slice(0, MAX_FILES);
  } catch { return []; }
}

const taskOf = (path) => {
  try { return String(JSON.parse(readFileSync(path.replace(/\.jsonl$/, ".meta.json"), "utf8")).description || ""); }
  catch { return ""; }
};

export function pendingCall({ root, sid, dialog }) {
  if (!root || !sid || dialog.bodyKey.length < MIN_KEY) return null;
  const main = findTranscript(root, sid);
  if (!main) return null;
  const hits = [];
  for (const path of [main, ...subagentFiles(main)]) {
    for (const input of openCalls(path)) {
      const cmd = squash(input.command);
      if (cmd && (dialog.cut ? cmd.endsWith(dialog.bodyKey) : cmd === dialog.bodyKey)) {
        hits.push({ description: String(input.description || ""),
          task: basename(path).startsWith("agent-") ? taskOf(path) : "" });
      }
    }
  }
  return hits.length === 1 ? hits[0] : null;
}
