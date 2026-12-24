// A munkacsomag adatlapja: vezető, résztvevők, elfogadási feltételek. Amit a közös modell nem tartalmaz (nyitott vagy lezárt tétel), azt megnyitáskor kérjük le.
import { Alert, Collapse, Skeleton } from 'antd';
import { useEffect, useState } from 'react';
import { ApiError } from '../../lib/api';
import { AgentBadge } from './AgentBadge';
import type { ItemSource } from './backlog';
import type { Check, Package } from './model';
import { Due, Progress } from './PackageCard';
import { Fact, Page } from './Page';
import { RepoTag } from './RepoTag';
import { useShared } from './shared';
import { ago, CHECK, STAGE } from './words';

type Sheet = Omit<Package, 'id' | 'source' | 'agents' | 'lead' | 'repo'> & { project?: string | null };

/** Minden feltétel „Kész, ha” kezdetű: a listában ez csak elvenné a helyet. */
export const short = (t: string) => { const s = t.replace(/^kész, ha\s+(az?\s+)?/i, (_, n) => n ?? ''); return s.charAt(0).toUpperCase() + s.slice(1); };

function Checks({ checks }: { checks: Check[] | null }) {
  if (!checks?.length) return <Progress checks={checks} />;
  // a feltétel rövidítve látszik; kattintásra a teljes szövege és a bizonyítéka
  return <><Progress checks={checks} /><Collapse ghost className="ck" items={checks.map(c => ({ key: c.id, label: <span className="ck-label"><i className={`ck-dot pc-${c.state}`} aria-hidden /><span className="ck-text">{short(c.text)}</span><span className="home-muted">{CHECK[c.state]}</span></span>,
    children: <><p>{c.text}</p>{c.note && <p className="home-muted">{c.note}</p>}</> }))} /></>;
}

export function PackagePage({ id, item }: { id: string; item: ItemSource }) {
  const m = useShared(), known = m.packages.find(p => p.id === id) ?? null, needs = !known;
  const [sheet, setSheet] = useState<Sheet | null>(null), [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!needs) return;
    let on = true; setSheet(null); setError(null);
    item(id).then(s => { if (on) setSheet(s as Sheet); }, e => { const own = e instanceof ApiError && (e.body as { error?: unknown } | null)?.error; if (on) setError(typeof own === 'string' ? own : 'Ez a munkacsomag most nem olvasható.'); });
    return () => { on = false; };
  }, [id, needs, item]);
  const p: Sheet | null = known ?? sheet, back: [string, string] = known ? ['munka', 'Munkaszervezés'] : ['backlog', 'Backlog'];
  if (!p) return <Page title="Munkacsomag" back={back}>{error ? <Alert type="warning" showIcon message={error} /> : <Skeleton active aria-label="Betöltés" />}</Page>;
  const team = known ? [...new Set([known.lead, ...known.agents])].flatMap(a => m.agents.find(x => x.id === a) ?? []) : [];
  return <Page title={p.title} back={back}>
    <dl className="home-facts ap-facts">
      {p.key && <Fact label="Azonosító">{p.key}</Fact>}
      <Fact label="Állapot">{STAGE[p.stage]}</Fact>
      {known && <Fact label="Repozitórium"><RepoTag id={known.repo} /></Fact>}
      {p.project && <Fact label="Projekt">{p.project}</Fact>}
      <Fact label="Frissült">{ago(p.updated, m.now)}</Fact>
      {p.due && <Fact label="Határidő"><Due day={p.due} now={m.now} /></Fact>}
      {p.links.length > 0 && <Fact label="Hivatkozás">{p.links.map(u => <a key={u} href={u} target="_blank" rel="noreferrer">{u.replace(/^https:\/\/(github\.com\/)?/, '')} </a>)}</Fact>}
    </dl>
    {known && <section aria-labelledby="pp-team"><h2 id="pp-team">Akik dolgoznak rajta</h2>{team.length ? <div className="ab-grid">{team.map(a => <AgentBadge key={a.id} a={a} lead={a.id === known.lead} />)}</div> : <p className="home-muted">Most nincs rajta agent.</p>}</section>}
    <section aria-labelledby="pp-checks"><h2 id="pp-checks">{known?.source === 'board' ? 'Részfeladatok' : 'Elfogadási feltételek'}</h2><Checks checks={p.checks} /></section>
    {p.text && <section aria-labelledby="pp-text"><h2 id="pp-text">Leírás</h2><p className="pp-text">{p.text}</p></section>}
  </Page>;
}
