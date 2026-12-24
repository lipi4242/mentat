// Egy repozitórium és egy gép jele. A repó rajza mondja meg, hogy sima, Mentat-aggyal rendelkező vagy agentet futtató.
import { Tooltip } from 'antd';
import { MachineIcon, REPO_ICON } from './icons';
import { to, useShared } from './shared';
import { REPO } from './words';

export function RepoTag({ id }: { id: string | null }) {
  const r = useShared().repos.find(x => x.id === id);
  if (!r) return <span className="rt rt-none">Repó nem ismert</span>;
  return <Tooltip title={<>{REPO[r.kind]}{r.slug && <div>{r.slug}</div>}</>}><a href={to('repo', r.id)} className={`rt rt-${r.kind}`} aria-label={`${r.name}. ${REPO[r.kind]}`}><span aria-hidden>{REPO_ICON[r.kind]}</span><span className="rt-name">{r.name}</span></a></Tooltip>;
}

export function MachineTag({ id }: { id: string | null }) {
  const m = useShared().machines.find(x => x.id === id);
  if (!m) return <span className="rt rt-none">Gépe nem ismert</span>;
  return <a href={to('gep', m.id)} className="rt"><span aria-hidden><MachineIcon own={!m.access} /></span><span className="rt-name">{m.name}</span></a>;
}
