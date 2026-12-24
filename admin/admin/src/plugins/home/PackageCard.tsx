// A munkacsomag-kártya: a felületen mindenhol ez jelöl egy munkacsomagot. Cím, repó, feltételek állása, utolsó frissítés.
import { ClockCircleOutlined } from '@ant-design/icons';
import type { Check, Package } from './model';
import { RepoTag } from './RepoTag';
import { to, useShared } from './shared';
import { ago, CHECK, STAGE } from './words';

/** Feltételenként egy szelet; ami nem ismert, az nem nulla. */
export function Progress({ checks }: { checks: Check[] | null }) {
  if (!checks) return <span className="pc-none">Feltételei nem ismertek</span>;
  if (!checks.length) return <span className="pc-none">Nincs feltétele</span>;
  const done = checks.filter(c => c.state === 'accepted').length;
  return <span className="pc-progress" role="img" aria-label={`${checks.length} feltételből ${done} elfogadva`}>
    <span className="pc-bar">{checks.map(c => <i key={c.id} className={`pc-${c.state}`} title={CHECK[c.state]} />)}</span><b>{done}/{checks.length}</b></span>;
}

export function PackageCard({ p }: { p: Package }) {
  const m = useShared();
  return <article className="pc">
    <a className="pc-title stretch" href={to('csomag', p.id)}>{p.key && <span className="pc-key">{p.key}</span>}{p.title}</a>
    <span className="pc-meta">{p.repo && <RepoTag id={p.repo} />}{p.stage !== 'taken' && <span className="pc-stage">{STAGE[p.stage]}</span>}{p.due && <Due day={p.due} now={m.now} />}<time>{ago(p.updated, m.now)}</time></span>
    <Progress checks={p.checks} />
  </article>;
}

export function Due({ day, now }: { day: string; now: number }) {
  const late = day < new Date(now * 1000).toLocaleDateString('sv');
  return <span className={late ? 'home-block' : undefined}><ClockCircleOutlined aria-hidden /> {late ? 'Lejárt: ' : ''}{day}</span>;
}
