// Gépek: hol fut a flotta. Egy gép adatlapja az Agentek nézet, arra a gépre szűrve.
import { gb, running } from './arrange';
import { AgentRows } from './AgentsPage';
import { Brand, MachineIcon } from './icons';
import type { Machine } from './model';
import { Copy, Fact, Page } from './Page';
import { to, useShared } from './shared';
import { ago } from './words';

const BRANDED = ['claude', 'codex', 'pi', 'opencode'];
const LABEL = { up: 'Elérhető', silent: 'Nem válaszol', loading: 'Lekérdezés…' };
const State = ({ x }: { x: Machine }) => <span className={`mc-state mc-${x.state}`}>{LABEL[x.state]}</span>;
function Disk({ x }: { x: Machine }) {
  if (!x.facts) return null;
  const { disk, free } = x.facts, used = Math.min(100, Math.round((1 - free / disk) * 100));
  return <span className="mc-disk" role="img" aria-label={`Lemez: ${used}% foglalt, ${gb(free)} szabad`}><span><i className={used > 95 ? 'mc-full' : undefined} style={{ width: `${used}%` }} /></span>{gb(free)} szabad</span>;
}

export function MachinesView() {
  const m = useShared();
  return <Page title="Gépek" wide><ul className="mc-list">{m.machines.map(x => { const here = m.agents.filter(a => a.machine === x.id && running(a)).length;
    return <li key={x.id} className="mc"><span className="mc-icon" aria-hidden><MachineIcon own={!x.access} /></span>
      <div><a className="stretch mc-name" href={to('gep', x.id)}>{x.name}</a>{x.purpose && <span className="home-muted">{x.purpose}</span>}</div>
      <State x={x} /><span className="home-muted">{x.state === 'up' && x.listed !== false ? `${here} futó agent` : '–'}</span><Disk x={x} />
      <span className="mc-tools">{x.facts?.tools.filter(t => BRANDED.includes(t)).map(t => <Brand key={t} of={t} />)}</span></li>; })}</ul>
    {m.machines.length < 2 && <p className="home-muted home-lead">Szerver még nincs bekötve. A ~/.config/mentat/home.json fájlban adhatod meg, ssh-címmel.</p>}</Page>;
}

export function MachinePage({ id }: { id: string }) {
  const m = useShared(), x = m.machines.find(y => y.id === id);
  if (!x) return <Page title="Ez a gép nincs bekötve" back={['gepek', 'Gépek']}><p className="home-lead">Lekerült a beállítások közül.</p></Page>;
  const f = x.facts;
  return <Page title={x.name} wide back={['gepek', 'Gépek']}>
    <dl className="home-facts ap-facts">
      <Fact label="Állapot"><State x={x} />{x.state === 'silent' && <span className="home-muted"> · utolsó válasz {ago(x.seen, m.now)}</span>}</Fact>
      {x.purpose && <Fact label="Mire való">{x.purpose}</Fact>}
      {x.place && <Fact label="Hol van">{x.place}</Fact>}
      <Fact label="Rendszer">{f?.os ?? 'nem ismert'}</Fact>
      {f && <Fact label="Teljesítmény">{[f.cores && `${f.cores} mag`, f.memory && `${gb(f.memory)} memória`].filter(Boolean).join(', ') || 'nem ismert'}</Fact>}
      {f && <Fact label="Lemez"><Disk x={x} /></Fact>}
      {f && <Fact label="Telepítve">{f.tools.join(', ')}</Fact>}
    </dl>
    {x.access && <section aria-labelledby="mc-access"><h2 id="mc-access">Hozzáférés</h2><Copy label="Belépő parancs" text={x.access} /></section>}
    <section>{f ? <AgentRows machine={id} /> : <p className="home-muted home-lead">Amíg nem válaszol, nem tudjuk, mi fut rajta.</p>}</section>
  </Page>;
}
