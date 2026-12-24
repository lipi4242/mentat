// AZ agent-jelvény: a felületen mindenhol ez jelöl egy agentet. Kép, állapotjel, fajta és gép, harness, szolgáltató, utolsó jelentkezés.
import { Tooltip } from 'antd';
import { Brand, Crown, STATE_ICON } from './icons';
import type { Agent } from './model';
import { MachineTag, RepoTag } from './RepoTag';
import { to, useShared } from './shared';
import { agentName, ago, harnessName, monogram, providerName, STATE } from './words';

export function Avatar({ a, big }: { a: Agent; big?: boolean }) {
  return <span className={`ab-face ab-${a.kind} ab-is-${a.state}${big ? ' ab-big' : ''}`} aria-hidden>
    {a.avatar ? <img src={a.avatar} alt="" /> : a.name ? monogram(a.name) : <Brand of={a.harness} />}
    <span className="ab-state">{STATE_ICON[a.state]}</span></span>;
}

/** `repo`: ott kell, ahol a környezet nem mondja meg; `short`: a munka címe már kint áll a munkacsomagon. */
export function AgentBadge({ a, lead, repo, short }: { a: Agent; lead?: boolean; repo?: boolean; short?: boolean }) {
  const m = useShared();
  const name = short && !a.name ? harnessName(a.harness) : agentName(a), below = a.name ? a.doing ?? a.role : a.folder;
  const about = [STATE[a.state], a.kind === 'local' ? 'Megnyitott munka' : 'Állandó agent', harnessName(a.harness), a.provider && providerName(a.provider),
    a.model ?? 'A modell nem ismert', `Utoljára ${ago(a.seen, m.now)}`].filter(Boolean) as string[];
  return <Tooltip title={<><strong>{name}</strong>{about.map(x => <div key={x}>{x}</div>)}</>} mouseEnterDelay={0.35}>
    <article className={a.manager ? 'ab ab-manager' : 'ab'} data-state={a.state}>
      <Avatar a={a} />
      <div className="ab-text">
        <a className="ab-name stretch" href={to('agent', a.id)} aria-label={`${lead ? 'Vezető: ' : ''}${name}. ${about.join(', ')}`}>{lead && <span className="ab-crown"><Crown /></span>}{name}</a>
        {below && <span className="ab-doing">{below}</span>}
        <span className="ab-meta"><MachineTag id={a.machine} />{(a.name || a.avatar) && <Brand of={a.harness} />}{a.provider && <Brand of={a.provider} />}
          {repo && a.repo && <RepoTag id={a.repo} />}<time>{ago(a.seen, m.now, true)}</time></span>
      </div>
    </article></Tooltip>;
}
