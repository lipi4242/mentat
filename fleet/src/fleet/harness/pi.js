// Pi-bővítmény: jelenti, hogy ez az ablak nyitva van, dolgozik, pihen vagy hibával megállt.
import { board } from './board.js';
import { reporter, UNGUARDED } from './report.js';

export default function mentat(pi) {
  const report = reporter('pi');
  let failed = false, now = 'idle', notify = () => {};
  const mail = board({
    wake: text => pi.sendUserMessage(text, { deliverAs: 'followUp' }),
    full: () => notify('Mentat: sok levél jött egymás után, ezért ez az ablak most nem folytatja magától. Írj neki, ha mehet tovább.', 'warning'),
  });
  // a védelem bővítménye ugyanebben a folyamatban fut, és itt hagyja a jelét; hibás kapuval a Pi el sem indul
  const guard = () => globalThis[Symbol.for('mentat.gates')] === true;
  const on = (event, state) => pi.on(event, async (e, ctx) => {
    if (ctx.mode !== 'tui') return; // a segédfutás nem megnyitott munka
    try {
      const s = ctx.sessionManager;
      report.write([{ id: s.getSessionId(), cwd: ctx.cwd, title: s.getSessionName?.(), state: state(e, ctx),
        model: ctx.model && `${ctx.model.provider}/${ctx.model.id}` }], guard()); // a név később is változhat
    } catch { /* a jelentés nem állíthat meg semmit */ }
  });
  on('session_start', (_e, ctx) => {
    if (!guard()) ctx.ui?.notify(UNGUARDED.replace('<program>', 'pi'), 'error');
    return (now = 'idle');
  });
  on('agent_start', () => { mail.stop(); failed = false; return (now = 'working'); });
  // az agent_end után még jöhet újrapróbálás: itt csak megjegyezzük, a végleges jel az agent_settled
  on('agent_end', e => { failed = e.messages?.findLast?.(m => m.role === 'assistant')?.stopReason === 'error'; return 'working'; });
  // levélre a tétlen ablak ébred; hibás vagy megállított kör után a már ott lévő levél nem indítja újra
  on('agent_settled', (e, ctx) => {
    notify = (text, kind) => ctx.ui?.notify(text, kind);
    mail.idle(ctx.cwd, failed || e.aborted === true).catch(() => {});
    return (now = failed ? 'stopped' : 'idle');
  });
  on('ui_prompt_start', () => 'needs_you');
  on('ui_prompt_end', () => now);
  on('session_info_changed', () => now);
  pi.on('input', async e => { if (e.source !== 'extension') mail.human(); });
  // újratöltéskor a védelem is újra bejelentkezik; ha közben elromlott, a régi jel ne maradjon itt
  pi.on('session_shutdown', async () => { mail.stop(); delete globalThis[Symbol.for('mentat.gates')]; report.close(); });
}
