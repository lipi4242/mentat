// Az agent adatlapja: ki ő, hol fut, mivel, hogyan érhető el, min dolgozik és mit fejezett be.
import { SendOutlined } from '@ant-design/icons';
import { Typography } from 'antd';
import { Avatar } from './AgentBadge';
import { Brand } from './icons';
import { PackageCard } from './PackageCard';
import { Copy, Fact, Page } from './Page';
import { MachineTag, RepoTag } from './RepoTag';
import { to, useShared } from './shared';
import { agentName, ago, harnessName, providerName, STATE } from './words';

export function AgentPage({ id }: { id: string }) {
  const m = useShared(), a = m.agents.find(x => x.id === id);
  if (!a) return <Page title="Ez az agent már nem látszik" back={['agentek', 'Agentek']}><p className="home-lead">Régen jelentkezett utoljára, vagy lekerült a listáról.</p></Page>;
  const now = m.packages.filter(p => p.agents.includes(id)), done = m.done.filter(d => d.agents.includes(id));
  const doctor = a.kind === 'always' ? m.machines.find(x => x.id === a.machine)?.doctor : null;
  return <Page title={agentName(a)} back={['agentek', 'Agentek']} head={<div className="ap-head"><Avatar a={a} big /><div><Typography.Title level={1}>{agentName(a)}</Typography.Title>
    <p>{a.role ?? (a.kind === 'local' ? 'Megnyitott munka' : 'Állandó agent')}</p></div></div>}>
    <section aria-labelledby="ap-facts"><h2 id="ap-facts">Alapadatok</h2><dl className="home-facts ap-facts">
      <Fact label="Állapot">{STATE[a.state]}{a.since !== null && <span className="home-muted"> · {ago(a.since, m.now)}</span>}</Fact>
      <Fact label="Utoljára jelentkezett">{ago(a.seen, m.now)}</Fact>
      <Fact label="Fajta">{a.kind === 'always' ? 'Állandó agent' : 'Megnyitott munka'}</Fact>
      <Fact label="Hol fut"><MachineTag id={a.machine} /></Fact>
      <Fact label="Repozitórium"><RepoTag id={a.repo} />{a.folder && <span className="home-muted"> · {a.folder}</span>}</Fact>
      <Fact label="Program"><Brand of={a.harness} /> {harnessName(a.harness)}</Fact>
      <Fact label="Modell">{a.provider && <><Brand of={a.provider} /> {providerName(a.provider)} · </>}{a.model ?? 'nem ismert'}</Fact>
      {a.kind === 'always' && <Fact label="Telegram">{a.telegram ? <a href={`https://t.me/${a.telegram}`} target="_blank" rel="noreferrer"><SendOutlined aria-hidden /> @{a.telegram}</a> : 'Nincs bekötve'}</Fact>}
      {a.doing && a.name && <Fact label="Legutóbbi munkája">{a.doing}</Fact>}
    </dl></section>
    <section aria-labelledby="ap-now"><h2 id="ap-now">Folyamatban</h2>{now.length ? <div className="pc-grid">{now.map(p => <PackageCard key={p.id} p={p} />)}</div> : <p className="home-muted">Most nincs munkacsomagja.</p>}</section>
    {done.length > 0 && <section aria-labelledby="ap-done"><h2 id="ap-done">Befejezett</h2><ul className="home-rows">{done.map(d => <li key={d.id}><a className="home-row" href={to('csomag', d.id)}>
      <span className="home-row-title"><span className="pc-key">{d.key}</span>{d.title}</span><time className="home-muted">{ago(d.at, m.now)}</time></a></li>)}</ul></section>}
    {doctor && <section aria-labelledby="ap-doctor"><h2 id="ap-doctor">Ha baj van vele</h2><p className="home-muted">Ez a parancs megmutatja, mi nem működik. Terminálba másold.</p><Copy label="Hibakereső parancs" text={doctor[0] + a.id + doctor[1]} /></section>}
  </Page>;
}
