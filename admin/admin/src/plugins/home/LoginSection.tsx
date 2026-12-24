// Claude-fiókok: ki van belépve, meddig, és egy gomb az újbóli belépéshez.
import { Alert, Button, Input, Skeleton, Typography } from 'antd';
import { useId, useState, type ReactNode } from 'react';
import { accountName, daysLeft, isOpen, needsLogin, type Account, type Logins, type Phase } from './login';

const ENDED: Partial<Record<Phase, string>> = {
  failed: 'A belépés nem sikerült. Próbáld újra.', expired: 'Lejárt a 15 perc. Kezdd újra, ha belépnél.',
};

function status(a: Account, now: number): string {
  if (a.state === 'unknown') return 'Nem tudom megállapítani, hogy be vagy-e lépve';
  if (a.state === 'out') return 'Nincs belépve';
  const d = daysLeft(a, now);
  return d === null ? 'Belépve' : d === 0 ? 'Belépve, ma lejár' : `Belépve, még ${d} napig`;
}

function Row({ a, logins }: { a: Account; logins: Logins }) {
  const [code, setCode] = useState(''), [error, setError] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const field = useId(), name = accountName(a), act = logins.act;
  const run = async (x: Parameters<typeof act>[0]) => { setBusy(true); setError(await act(x)); setBusy(false); };
  const send = () => { const c = code.trim(); setCode(''); void run({ action: 'code', account: a.account, code: c }); };
  const urgent = a.state === 'out' || needsLogin({ installed: true, accounts: [a] }, logins.now).length > 0;
  return <li className="home-login">
    <div className="home-login-head">
      <span className="home-row-main"><span className="home-row-title">{name}</span>
        <span className="home-muted">{a.email ? `${a.email} · ` : ''}{status(a, logins.now)}</span></span>
      {isOpen(a) ? <Button disabled={busy} onClick={() => void run({ action: 'cancel', account: a.account })}>Mégse</Button>
        : <Button type={urgent ? 'primary' : 'default'} loading={busy} aria-label={`Belépés: ${name}`} onClick={() => void run({ action: 'start', account: a.account })}>{a.state === 'ok' ? 'Belépés újra' : 'Belépés'}</Button>}
    </div>
    <div role="status">
      {a.login === 'checking' && <p>Ellenőrzöm a kódot.</p>}
      {a.login === 'done' && a.state === 'ok' && <p>Sikerült, be vagy lépve.</p>}
    </div>
    {a.login === 'browser' && <div className="home-login-panel">
      <h3>Folytasd a böngészőben</h3>
      <p>Megnyílt a Claude oldala. Engedélyezd ott a belépést, és ez az oldal magától frissül.</p>
      <form className="home-login-code" onSubmit={e => { e.preventDefault(); send(); }}>
        <label htmlFor={field}>Ha kódot kaptál, illeszd be ide</label>
        <span><Input id={field} value={code} onChange={e => setCode(e.target.value)} autoComplete="off" autoCapitalize="off" spellCheck={false} />
          <Button htmlType="submit" disabled={busy || !code.trim()}>Beküldés</Button></span>
      </form>
      <p className="home-muted">Ha a Claude előfizetést kér, ezzel a fiókkal nem tudsz belépni. Válts ott másik fiókra, vagy itt nyomd meg a Mégse gombot.</p>
    </div>}
    {(error || (a.login && ENDED[a.login])) && (!error && a.state === 'ok' ? <Alert type="info" showIcon message="Az újbóli belépés nem fejeződött be. A mostani belépésed él." />
      : <Alert type="error" showIcon message={error ?? ENDED[a.login!]} />)}
  </li>;
}

export function AccountsView({ logins, children }: { logins: Logins; children?: ReactNode }) {
  const { view, error } = logins;
  return <main className="home">
    <header className="home-head"><div><Typography.Title level={1}>Fiókok</Typography.Title>
      <span className="home-muted">Ezekkel a Claude-fiókokkal dolgoznak a munkameneteid ezen a gépen.</span></div></header>
    <section aria-label="Claude-fiókok">
    {error && <Alert type="warning" showIcon message={error} />}
    {!view && !error && <Skeleton active paragraph={{ rows: 1 }} aria-label="Betöltés" />}
    {view && !view.installed && <p className="home-muted">A Claude Code nincs telepítve ezen a gépen.</p>}
    {view?.installed && (view.accounts.length ? <ul className="home-rows">{view.accounts.map(a => <Row key={a.account} a={a} logins={logins} />)}</ul>
      : <p className="home-muted">Ezen a gépen még nem használtál Claude-fiókot.</p>)}
  </section>{children}</main>;
}

/** A kezdőlap jelzése: csak akkor jelenik meg, ha tényleg be kell lépni. */
export function LoginNotice({ logins }: { logins: Logins }) {
  const need = needsLogin(logins.view, logins.now);
  if (!need.length) return null;
  const out = need.filter(a => a.state === 'out'), rows = out.length ? out : need, names = rows.map(accountName).join(', ');
  return <div className="home home-notice"><Alert type="warning" showIcon
    message={out.length ? `Lépj be újra: ${names}` : `Hamarosan lejár a belépésed: ${names}`}
    description={out.length ? 'Belépés nélkül ennek a fióknak a munkamenetei állnak.' : 'Ha most belépsz, nem áll meg a munka.'}
    action={<Button type="primary" href="#fiokok">Belépés</Button>} /></div>;
}
