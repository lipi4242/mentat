// Backlog: a teljes nyitott lista a te sorrendedben. Bármelyik szűrésben átrendezhető, a sorrend mindenhol ugyanaz.
import { ArrowDownOutlined, ArrowUpOutlined, HolderOutlined, VerticalAlignTopOutlined } from '@ant-design/icons';
import { Alert, Button, Input, Segmented, Select, Skeleton } from 'antd';
import { useMemo, useState } from 'react';
import { useBacklog, type BacklogSource, type Item } from './backlog';
import { Due, Progress } from './PackageCard';
import { Page } from './Page';
import { to, useShared } from './shared';
import { STAGE } from './words';

const STEP = 50, plain = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
type Which = 'mind' | 'fut' | 'nyitott';

export function BacklogView({ source }: { source: BacklogSource }) {
  const m = useShared(), { data, error, move } = useBacklog(source);
  const [which, setWhich] = useState<Which>('mind'), [project, setProject] = useState(''), [text, setText] = useState(''), [count, setCount] = useState(STEP), [drag, setDrag] = useState<string | null>(null), [over, setOver] = useState<string | null>(null);
  const items = useMemo(() => data?.items ?? [], [data]), rank = useMemo(() => new Map(items.map((i, n) => [i.id, n + 1])), [items]);
  const q = plain(text.trim());
  const rows = items.filter(i => (which === 'mind' || (i.stage === 'draft') === (which === 'nyitott')) && (!project || i.project === project) && (!q || plain(`${i.key} ${i.title}`).includes(q)));
  const projects = [...new Set(items.map(i => i.project).filter((p): p is string => !!p))].sort((a, b) => a.localeCompare(b, 'hu'));
  const drop = (at: Item) => {
    const from = rows.findIndex(r => r.id === drag), dest = rows.indexOf(at);
    if (drag && from >= 0 && from !== dest) void move(from > dest ? { item: drag, before: at.id } : { item: drag, after: at.id });
    setDrag(null); setOver(null);
  };
  const row = (i: Item, n: number) => <li key={i.id} className={`bl${over === i.id && drag !== i.id ? ' bl-over' : ''}${drag === i.id ? ' bl-drag' : ''}`} draggable
    onDragStart={e => { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', i.key); setDrag(i.id); }} onDragEnd={() => { setDrag(null); setOver(null); }}
    onDragOver={e => { if (drag) { e.preventDefault(); setOver(i.id); } }} onDrop={e => { e.preventDefault(); drop(i); }}>
    <HolderOutlined className="bl-grip" aria-hidden /><span className="bl-rank">{rank.get(i.id)}</span>
    <span className="bl-main"><a className="stretch" href={to('csomag', i.id)} draggable={false}><span className="pc-key">{i.key}</span>{i.title}</a>
      <span className="pc-meta">{i.project && !project && <span>{i.project}</span>}{i.stage !== 'draft' && <span className="pc-stage">{STAGE[i.stage]}</span>}{i.due && <Due day={i.due} now={m.now} />}{i.checks && <Progress checks={i.checks} />}</span></span>
    <span className="bl-move">
      <Button type="text" icon={<VerticalAlignTopOutlined />} disabled={n === 0} aria-label={`${i.key} a lista elejére`} onClick={() => void move({ item: i.id, before: rows[0].id })} />
      <Button type="text" icon={<ArrowUpOutlined />} disabled={n === 0} aria-label={`${i.key} feljebb`} onClick={() => void move({ item: i.id, before: rows[n - 1].id })} />
      <Button type="text" icon={<ArrowDownOutlined />} disabled={n === rows.length - 1} aria-label={`${i.key} lejjebb`} onClick={() => void move({ item: i.id, after: rows[n + 1].id })} /></span></li>;

  return <Page title="Backlog" wide>
    {error && <Alert type="warning" showIcon message={error} />}
    {data?.state === 'silent' && <Alert type="warning" showIcon message={items.length ? 'A közös lista most nem válaszol. Az utolsó ismert állapotot látod.' : 'A közös lista most nem válaszol.'} />}
    {data?.state === 'off' ? <p className="home-muted home-lead">Még nincs bekötve közös feladatlista.</p> : (!data && !error) || data?.state === 'loading' ? <Skeleton active aria-label="Betöltés" /> : items.length > 0 && <>
      <div className="bl-tools"><Segmented<Which> value={which} onChange={v => { setWhich(v); setCount(STEP); }} options={[{ value: 'mind', label: 'Mind' }, { value: 'fut', label: 'Folyamatban' }, { value: 'nyitott', label: 'Nyitott' }]} />
        <Select aria-label="Projekt" value={project} onChange={v => { setProject(v); setCount(STEP); }} options={[{ value: '', label: 'Minden projekt' }, ...projects.map(p => ({ value: p, label: p }))]} popupMatchSelectWidth={false} />
        <Input.Search aria-label="Keresés" placeholder="Keresés" allowClear value={text} onChange={e => { setText(e.target.value); setCount(STEP); }} /></div>
      <p className="home-muted" role="status">{rows.length} tétel</p>
      <ol className="bl-list">{rows.slice(0, count).map(row)}</ol>
      {rows.length > count && <Button className="home-all" onClick={() => setCount(count + STEP)}>Még {Math.min(STEP, rows.length - count)}</Button>}
    </>}
    {data?.state === 'ready' && !items.length && <p className="home-muted home-lead">Nincs nyitott tétel.</p>}
  </Page>;
}
