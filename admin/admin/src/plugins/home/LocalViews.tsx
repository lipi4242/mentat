// Beállítások: megjelenés és elérés.
import { Radio, Typography } from 'antd';
import type { Mode } from './mode';
import { outside } from './words';

export function SettingsView({ mode, onMode }: { mode: Mode; onMode: (m: Mode) => void }) {
  return <main className="home"><header className="home-head"><Typography.Title level={1}>Beállítások</Typography.Title></header>
    <section><h2 id="home-theme">Megjelenés</h2>
      <Radio.Group aria-labelledby="home-theme" value={mode} onChange={e => onMode(e.target.value as Mode)}
        options={[{ value: 'rendszer', label: 'Mint a gépen' }, { value: 'vilagos', label: 'Világos' }, { value: 'sotet', label: 'Sötét' }]} /></section>
    <section><h2>Hol fut ez a felület</h2>{outside() ? <p>Távoli címről nyitottad meg. A fiókok és a belépés csak azon a gépen érhetők el, amelyiken fut.</p>
      : <p>Ezen a gépen. Telefonról vagy másik gépről is elérhetővé teheted, saját hálózaton vagy Cloudflare-en át: a lépéseket a fleet/docs/workflows/home-elerese.md írja le.</p>}</section>
  </main>;
}
