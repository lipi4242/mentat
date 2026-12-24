// A Fiókok lap második listája. Belépés gomb még nincs: az állapot és a Mentat védelme látszik.
import { Alert, Button, Skeleton } from 'antd';
import { useState } from 'react';
import { TOOL_NAMES, useTools, type Tool, type ToolsSource } from './tools';

function status(t: Tool): string {
  if (t.state === 'checking') return 'Ellenőrzöm';
  if (t.state === 'unknown') return 'Nem ismert';
  // a Pi csak megnevezett szolgáltatóra felel, ezért a „nincs” is csak a megkérdezettekre igaz
  if (t.state === 'out') return t.tool === 'pi' ? 'A gyakori szolgáltatóknál nincs belépve' : 'Nincs belépve';
  // csak kulcs van, fiók nincs: ilyenkor a program előfizetés helyett használat szerint fizet
  if (t.providers.length > 0 && t.providers.every(p => / \((kulcs|kulccsal)/i.test(p) || p === 'API-kulcs')) return `Nincs fiók, API-kulccsal működik, a használat külön fizetős · ${t.providers.map(p => p.replace(/ \(.*\)$/, '')).join(', ')}`;
  return ['Belépve', t.providers.join(', ')].filter(Boolean).join(' · ');
}

/** A Mentat védelme ebben a programban; csak akkor szól, ha tenni kell vele. */
function Guarding({ t, install }: { t: Tool; install: (tool: string) => Promise<string | null> }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState<string | null>(null), [done, setDone] = useState(false);
  const run = async () => { setBusy(true); const e = await install(t.tool); setError(e); setDone(!e); setBusy(false); };
  if (done && t.mentat !== 'none' && t.mentat !== 'old') return <p role="status">Kész. A már nyitott ablakokban a következő indítástól él.</p>;
  if (t.mentat !== 'none' && t.mentat !== 'old') return null;
  return <div className="home-login-panel">
    <p>{t.mentat === 'none' ? 'A Mentat védelme nincs bekapcsolva: ez a program a titkos fájlokat is elolvashatja, és a munkája itt nem látszik.' : 'A Mentat védelme ebben a programban régebbi, mint a gépen lévő Mentat.'}</p>
    {error && <Alert type="error" showIcon message={error} />}
    <p><Button loading={busy} onClick={() => void run()} aria-label={`${TOOL_NAMES[t.tool]}: a védelem ${t.mentat === 'none' ? 'bekapcsolása' : 'frissítése'}`}>{t.mentat === 'none' ? 'Bekapcsolás' : 'Frissítés'}</Button></p>
  </div>;
}

export function ToolsSection({ source }: { source: ToolsSource }) {
  const { tools, failed, install } = useTools(source);
  const here = tools?.filter(t => t.installed) ?? [], gone = tools?.filter(t => !t.installed) ?? [];
  return <section aria-label="Más programok">
    <h2>Más programok</h2>
    {failed && <Alert type="warning" showIcon message="Ezeknek a programoknak az állapota most nem olvasható." />}
    {!tools && !failed && <Skeleton active paragraph={{ rows: 1 }} aria-label="Betöltés" />}
    {here.length > 0 && <ul className="home-rows" role="status">{here.map(t => <li className="home-login" key={t.tool}>
      <div className="home-login-head"><span className="home-row-main"><span className="home-row-title">{TOOL_NAMES[t.tool]}</span>
        <span className="home-muted">{status(t)}</span></span></div>
      <Guarding t={t} install={install} />
    </li>)}</ul>}
    {gone.length > 0 && <p className="home-muted home-asleep">Nincs telepítve ezen a gépen: {gone.map(t => TOOL_NAMES[t.tool]).join(', ')}</p>}
  </section>;
}
