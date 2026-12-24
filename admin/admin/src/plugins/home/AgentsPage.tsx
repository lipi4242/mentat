// Agentek: soronként egy repozitórium; balra az állandó agentek, jobbra a benne megnyitott munkák.
import { CloudServerOutlined, LaptopOutlined } from '@ant-design/icons';
import { Button } from 'antd';
import { useState } from 'react';
import { AgentBadge } from './AgentBadge';
import { byRepo } from './arrange';
import { Page } from './Page';
import { RepoTag } from './RepoTag';
import { useShared } from './shared';

export function AgentRows({ machine }: { machine?: string }) {
  const m = useShared(), [old, setOld] = useState(false), { rows, hidden } = byRepo(m, old, machine);
  return <>
    {rows.length > 0 ? <><div className="ag-heads" aria-hidden><span>Repozitórium</span><span><CloudServerOutlined /> Állandó</span><span><LaptopOutlined /> Megnyitott munka</span></div>
      <ul className="ag-list" aria-label="Agentek repozitóriumonként">{rows.map(r => <li key={r.id ?? ''} className="ag"><h2>{r.id ? <RepoTag id={r.id} /> : <span className="home-muted">Nem látszik, hol fut</span>}</h2>
        <div className="ag-always">{r.always.map(a => <AgentBadge key={a.id} a={a} />)}</div>
        <div className="ag-local">{r.local.map(a => <AgentBadge key={a.id} a={a} />)}</div></li>)}</ul></>
      : <p className="home-muted home-lead">Itt most nem fut agent.</p>}
    {(hidden > 0 || old) && <Button type="link" className="home-all" aria-expanded={old} onClick={() => setOld(!old)}>{old ? 'Régebbiek elrejtése' : `Kikapcsolva vagy régóta csendben: ${hidden}`}</Button>}
  </>;
}
export const AgentsView = () => <Page title="Agentek" wide><AgentRows /></Page>;
