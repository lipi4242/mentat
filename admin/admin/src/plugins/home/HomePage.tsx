// Home: néhány szám egy pillantásra, alattuk akik rád várnak. Amit nem tudunk, az „–”, sosem nulla.
import { AgentBadge } from './AgentBadge';
import { running, warnings } from './arrange';
import { Page } from './Page';
import { to, useShared } from './shared';

function Tile({ label, value, note, href, bad }: { label: string; value: number | null; note?: string; href?: string; bad?: boolean }) {
  const body = <><span className="home-muted">{label}</span><strong className={bad ? 'home-block' : undefined}>{value ?? '–'}</strong>{note && <span className="home-muted">{note}</span>}</>;
  return <li>{href ? <a className="home-tile" href={href}>{body}</a> : <div className="home-tile">{body}</div>}</li>;
}

export function HomeView() {
  const m = useShared(), on = m.agents.filter(running), always = on.filter(a => a.kind === 'always').length, wait = m.agents.filter(a => a.state === 'needs_you'), bad = warnings(m);
  const t = m.tasks, why = t ? undefined : m.backlog === 'loading' ? 'lekérdezés…' : 'nincs adat';
  return <Page title="Home">
    <section aria-labelledby="home-now"><h2 id="home-now">Most</h2><ul className="home-tiles">
      <Tile label="Futó agent" value={on.length} note={`${always} állandó, ${on.length - always} megnyitott`} href="#agentek" />
      <Tile label="Dolgozik" value={on.filter(a => a.state === 'working' || a.state === 'background').length} href="#munka" />
      <Tile label="Figyelmeztetés" value={bad.length} bad={bad.length > 0} />
    </ul>
    {bad.length > 0 && <ul className="home-warnings">{bad.map(w => { const href = w.machine ? to('gep', w.machine) : w.agent && to('agent', w.agent);
      return <li key={w.text + (w.agent ?? '')}>{href ? <a href={href}>{w.text}</a> : w.text}</li>; })}</ul>}</section>
    {wait.length > 0 && <section aria-labelledby="home-wait"><h2 id="home-wait">Rád vár</h2><div className="ab-grid">{wait.map(a => <AgentBadge key={a.id} a={a} repo />)}</div></section>}
    <section aria-labelledby="home-day"><h2 id="home-day">Feladatok az elmúlt 24 órában</h2><ul className="home-tiles">
      <Tile label="Elkezdett" value={t?.started ?? null} note={why} />
      <Tile label="Korábban kezdett, még fut" value={t?.ongoing ?? null} note={why} />
      <Tile label="Befejezett" value={t?.finished ?? null} note={why} />
    </ul></section>
  </Page>;
}
