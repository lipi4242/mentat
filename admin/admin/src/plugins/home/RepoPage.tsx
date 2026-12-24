// A repozitórium adatlapja: mire való, ki él benne, milyen munka folyik rajta.
import { AgentBadge } from './AgentBadge';
import { byUrgency } from './arrange';
import { PackageCard } from './PackageCard';
import { Fact, Page } from './Page';
import { useShared } from './shared';
import { REPO } from './words';

export function RepoPage({ id }: { id: string }) {
  const m = useShared(), r = m.repos.find(x => x.id === id);
  if (!r) return <Page title="Ez a repozitórium most nem látszik" back={['agentek', 'Agentek']}><p className="home-lead">Se agent, se munkacsomag nem tartozik hozzá.</p></Page>;
  const agents = m.agents.filter(a => a.repo === id).sort(byUrgency), work = m.packages.filter(p => p.repo === id);
  return <Page title={r.name} back={['agentek', 'Agentek']}>
    <dl className="home-facts ap-facts"><Fact label="Fajta">{REPO[r.kind]}</Fact>
      {r.slug && <Fact label="GitHub"><a href={`https://github.com/${r.slug}`} target="_blank" rel="noreferrer">{r.slug}</a></Fact>}</dl>
    <section aria-labelledby="rp-work"><h2 id="rp-work">Munkacsomagok</h2>{work.length ? <div className="pc-grid">{work.map(p => <PackageCard key={p.id} p={p} />)}</div> : <p className="home-muted">Most nincs ismert munkacsomagja.</p>}</section>
    <section aria-labelledby="rp-agents"><h2 id="rp-agents">Agentek</h2>{agents.length ? <div className="ab-grid">{agents.map(a => <AgentBadge key={a.id} a={a} />)}</div> : <p className="home-muted">Most nem fut benne agent.</p>}</section>
  </Page>;
}
