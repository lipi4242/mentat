// OpenCode-ablak bővítménye: a megnyitott füleket és állapotukat jelenti. A háttérszerver közös, ezért az ablak a mérce.
import { reporter, UNGUARDED } from './report.js';

const EVERY = 2000, PATIENCE = 30_000;

export function sessions(ctx, failed = new Set()) {
  const route = ctx.ui.router.current(), all = ctx.ui.tabs.enabled() ? ctx.ui.tabs.list() : [];
  // az OpenCode a régi füleket is megjegyzi, minden ablakban: csak az számít, ami elöl van, vagy amivel történik valami
  const tabs = all.filter(t => t.active || t.busy || t.attention || failed.has(t.sessionID));
  const open = tabs.length ? tabs : route.type === 'session' ? [{ sessionID: route.sessionID }] : [];
  const m = ctx.ui.model?.current(), model = m && `${m.providerID}/${m.modelID}`;
  // üres kezdőképernyő: az ablak nyitva van, de még nincs benne munka
  if (!open.length) return [{ id: `ablak-${process.pid}`, cwd: ctx.location?.directory ?? process.cwd(), title: null, state: 'idle', model }];
  return open.map(t => {
    const s = ctx.data.session.get(t.sessionID), asks = ctx.data.session.permission.list(t.sessionID)?.length || ctx.data.session.form.list(t.sessionID)?.length;
    const busy = t.busy ?? ctx.data.session.status(t.sessionID) === 'running';
    return { id: t.sessionID, cwd: s?.location?.directory ?? ctx.location?.directory ?? process.cwd(), title: t.title ?? s?.title, model,
      state: asks ? 'needs_you' : busy ? 'working' : failed.has(t.sessionID) || t.unread === 'error' ? 'stopped' : 'idle' };
  });
}

/** Fut-e a védelem az összes megnyitott mappában: true, false, vagy null, ha a szerver (még) nem mondta meg.
 *  A védelem külön, a szerverben fut; ha nem töltődik be, az OpenCode csak a naplójába írja. */
export async function guarded(ctx, folders) {
  const each = await Promise.all(folders.map(async directory => {
    try {
      const { data } = await ctx.client.plugin.list({ location: { directory } });
      return data?.length ? data.some(p => p.id === 'mentat-gates' && p.state?.status === 'active') : null; // üres: még tölt
    } catch { return null; }
  }));
  return each.includes(false) ? false : each.includes(null) || !each.length ? null : true;
}

export default {
  id: 'mentat.report',
  setup(ctx) {
    const report = reporter('opencode'), failed = new Set();
    let guard = null, misses = 0, told = false, sure = Date.now(), busy = false, closed = false;
    const tick = () => { if (closed) return; try { report.write(sessions(ctx, failed), guard); } catch { /* a jelentés nem állíthat meg semmit */ } };
    const watch = async () => {
      if (busy) return;
      busy = true;
      try {
        const now = await guarded(ctx, [...new Set(sessions(ctx, failed).map(s => s.cwd))]);
        misses = now === false ? misses + 1 : 0;
        guard = misses === 1 ? null : now; // betöltés közben egy pillanatra hiányozhat: kétszer egymás után számít
        if (guard !== null) sure = Date.now();
        const bad = guard === false || Date.now() - sure > PATIENCE;
        if (bad && !told) ctx.ui.toast.show({ title: 'Mentat', message: UNGUARDED.replace('<program>', 'opencode'), variant: 'error', duration: 60_000 });
        told = bad;
      } catch { guard = null; }
      busy = false;
      tick();
    };
    // az aktív fülön a hiba nem „olvasatlan”, ezért a végrehajtás saját jele kell
    const off = [ctx.data.on('session.execution.failed', e => { failed.add(e.data.sessionID); tick(); }),
      ctx.data.on('session.execution.started', e => { failed.delete(e.data.sessionID); tick(); })];
    watch();
    const timer = setInterval(watch, EVERY);
    timer.unref?.();
    return () => { closed = true; off.forEach(f => f()); clearInterval(timer); report.close(); };
  },
};
