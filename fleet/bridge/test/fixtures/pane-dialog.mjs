// Kozos hamis pane-ek es tmux/Telegram a pane-dialog tesztekhez.
import { createDialogs } from "../../lib/dialog-wire.mjs";

export const PRIVACY = [
  "⏺ Bash(python3 scripts/draft.py)",
  " Hook tool.check requires confirmation for this command:",
  " This call's input holds your account email address, which may leave this",
  " machine. If nobody asked to send it, go on without it.",
  " [plugin:cc-plugin-privacy]",
  " Do you want to proceed?",
  " ❯ 1. Yes",
  "   2. No",
  " Esc to cancel · Tab to amend",
].join("\n");
export const BOXED = [
  "╭──────────────────────────────────────────────╮",
  "│ Bash command                                 │",
  "│   rm -rf $D/$n                               │",
  "│ Do you want to proceed?                      │",
  "│ ❯ 1. Yes                                     │",
  "│   2. Yes, and don't ask again                │",
  "│   3. No, and tell Claude what to do (esc)    │",
  "╰──────────────────────────────────────────────╯",
].join("\n");

// A szam lenyomasa utan az ablak eltunik (after); after=null: beragadt ablak.
export function fakeTmux(pane, after = "kesz.\n> ") {
  const keys = [];
  const state = { pane };
  const spawn = (cmd, args) => {
    if (args[0] === "capture-pane") return { status: 0, stdout: state.pane };
    keys.push(args);
    if (after !== null) state.pane = after;
    return { status: 0 };
  };
  return { spawn, keys, state };
}
export function fakeTg({ fail = false } = {}) {
  const sent = [];
  let id = 100;
  return { sent, of: (m) => sent.filter((x) => x.method === m),
    tg: async (method, body) => { sent.push({ method, ...body }); return { body: fail ? { ok: false, description: "x" } : { ok: true, result: { message_id: ++id } } }; } };
}
export const settle = async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setImmediate(r)); };

export function setup(pane, { answerIds = ["42"], after, fail, cfg = {} } = {}) {
  const tmux = fakeTmux(pane, after);
  const t = fakeTg({ fail });
  const alerts = [], logs = [], delivered = [];
  let now = 1;
  const d = createDialogs({ session: "s", groupId: "-1", dialogAnswerIds: answerIds, dialogReAlertMs: 600_000, ...cfg },
    { spawn: tmux.spawn, tg: t.tg, alert: async (x) => { alerts.push(x); }, log: (x) => logs.push(x),
      deliver: (l) => delivered.push(l), now: () => now, wait: async () => {} });
  const tick = async (ms) => { now += ms; d.check(); await settle(); };
  const press = async (data, from = 42, chat = -1, messageId = 101) => {
    await d.press({ id: "q", data, from: { id: from, first_name: "K" }, message: { message_id: messageId, chat: { id: chat } } });
    await settle();
  };
  return { tmux, t, alerts, logs, delivered, d, tick, press, answer: async (a) => { const r = d.answer({ chatId: "-1", messageId: 7, fromId: "42", who: "K", ...a }); await settle(); return r; } };
}
