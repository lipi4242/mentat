// Munkaszervezés: bal oldalt a munkacsomagok, jobb oldalt akik dolgoznak rajtuk; a közös keret köti össze őket.
import { Button } from 'antd';
import { useState } from 'react';
import { AgentBadge } from './AgentBadge';
import { arrange, type Group } from './arrange';
import { Page } from './Page';
import { PackageCard } from './PackageCard';
import { RepoTag } from './RepoTag';
import { useShared } from './shared';

function Row({ g }: { g: Group }) {
  return <li className={g.lone ? 'wk wk-lone' : 'wk'}>
    <div className="wk-left">{g.packages.map(p => <PackageCard key={p.id} p={p} />)}
      {g.lone && <div className="pc pc-lone"><span className="pc-title">{g.lone.doing ?? 'Még nem mondta meg, min dolgozik'}</span>
        <span className="pc-meta"><RepoTag id={g.lone.repo} /></span></div>}</div>
    <div className="wk-right">{g.agents.map(a => <AgentBadge key={a.id} a={a} short lead={g.packages[0]?.lead === a.id} />)}</div>
  </li>;
}

export function WorkView() {
  const m = useShared(), [old, setOld] = useState(false), { groups, nobody, ready, hidden, stale } = arrange(m, old);
  const more = [stale && `${stale} munkacsomag egy hete nem mozdult`, hidden && `${hidden} megnyitott munka egy napja csendben`].filter(Boolean).join(', ');
  return <Page title="Munkaszervezés" wide>
    {m.backlog === 'loading' && <p className="home-muted home-lead" role="status">A közös feladatlista még töltődik.</p>}
    {groups.length > 0 ? <><div className="wk-heads" aria-hidden><span>Munkacsomag</span><span>Agent</span></div>
      <ul className="wk-list" aria-label="Munkacsomagok és agentek">{groups.map(g => <Row key={g.key} g={g} />)}</ul></>
      : <p className="home-muted home-lead">Most nem fut munka.</p>}
    {(more || old) && <Button type="link" className="home-all" aria-expanded={old} onClick={() => setOld(!old)}>{old ? 'Régebbiek elrejtése' : `Régebbiek: ${more}`}</Button>}
    {ready.length > 0 && <section aria-labelledby="wk-ready"><h2 id="wk-ready">Munkacsomag nélkül</h2><div className="ab-grid">{ready.map(a => <AgentBadge key={a.id} a={a} />)}</div></section>}
    {nobody.length > 0 && <section aria-labelledby="wk-nobody"><h2 id="wk-nobody">Nincs rajta agent</h2><div className="pc-grid">{nobody.map(p => <PackageCard key={p.id} p={p} />)}</div></section>}
  </Page>;
}
