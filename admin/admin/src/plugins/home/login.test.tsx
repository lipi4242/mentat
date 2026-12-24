// Belépés a Home-ból: állapotok, a kód útja, és hogy csak valódi teendő kér figyelmet.
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { ApiError } from '../../lib/api';
import { act, render, tick } from '../../test-render';
import { LocalShell } from './LocalShell';
import { parseLogin, type Account, type LoginAction, type LoginSource } from './login';
import { raw } from './SampleData';

const NOW = Date.parse('2026-12-22T09:00:05Z');
const row = (x: Partial<Account> = {}): Account => ({ account: 'munka', state: 'ok', email: 'proba@example.com', expires_at: '2027-01-20T03:44:45Z', login: null, ...x });
const store = new Map<string, string>(); // a Node saját localStorage-a a jsdomé helyett csonka
let done = () => {}, sent: LoginAction[] = [], rows: Account[] = [], fail: unknown = null;
const source: LoginSource = { now: () => NOW, read: async () => ({ schema: 1, installed: true, accounts: rows }),
  send: async a => { sent.push(a); if (fail) throw fail; if (a.action === 'start') rows = [row({ state: 'out', login: 'browser' })]; } };
beforeEach(() => { sent = []; fail = null; rows = [row()]; store.clear(); vi.stubGlobal('localStorage', { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); } }); vi.spyOn(console, 'error').mockImplementation(() => {}); });
afterEach(() => { done(); document.body.innerHTML = ''; window.location.hash = ''; vi.restoreAllMocks(); vi.unstubAllGlobals(); });
async function open(hash = '#fiokok') {
  window.location.hash = hash;
  const r = await render(<LocalShell model={async () => raw} login={source} />); done = r.unmount; await tick(20); return r.container;
}
const button = (c: ParentNode, t: string) => [...c.querySelectorAll<HTMLElement>('button, a')].find(b => b.textContent === t)!;
const click = async (b: HTMLElement) => { await act(async () => { b.click(); }); await tick(20); };

it('belépve: látszik a fiók és a hátralévő idő, a kezdőlap nem szól', async () => {
  const c = await open(); expect(c.textContent).toContain('proba@example.com · Belépve, még 29 napig');
  done(); expect((await open('#home')).textContent).not.toContain('Lépj be újra');
});
it('gomb → böngésző → a kód egyszer megy el, és a mező kiürül', async () => {
  rows = [row({ state: 'out' })]; const c = await open();
  await click(button(c, 'Belépés')); expect(c.textContent).toContain('Megnyílt a Claude oldala');
  const input = c.querySelector<HTMLInputElement>('.home-login-code input')!;
  await act(async () => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, ' proba-kod-0123456789 '); input.dispatchEvent(new Event('input', { bubbles: true })); });
  await click(button(c, 'Beküldés'));
  expect(sent).toEqual([{ action: 'start', account: 'munka' }, { action: 'code', account: 'munka', code: 'proba-kod-0123456789' }]);
  expect(input.value).toBe(''); expect(JSON.stringify([...store]) + window.location.href).not.toContain('proba-kod');
});
it('a helyi szolgáltatás emberi hibaszövege látszik', async () => {
  fail = new ApiError(409, 'x', { error: 'Ehhez a fiókhoz már folyamatban van egy belépés.' });
  const c = await open(); await click(button(c, 'Belépés újra')); expect(c.textContent).toContain('már folyamatban van egy belépés');
});
it('kezdőlap: a kiesett és a hamarosan lejáró fiók szól, a sosem használt nem', async () => {
  rows = [row({ state: 'out', email: null, expires_at: null })];
  expect((await open('#home')).textContent).not.toContain('Lépj be újra'); done();
  localStorage.setItem('mentat-home-belepve', '["munka"]');
  expect((await open('#home')).textContent).toContain('Lépj be újra: munka'); done();
  rows = [row({ expires_at: '2026-12-24T09:00:00Z' })];
  expect((await open('#home')).textContent).toContain('Hamarosan lejár a belépésed: munka');
});
it('ismeretlen alakból sosem lesz „belépve”', () => {
  for (const bad of [null, [], {}, { schema: 2, installed: true, accounts: [] }, { schema: 1, installed: true, accounts: [{ ...row(), state: 'igen' }] }, { schema: 1, installed: true, accounts: [null] }]) expect(parseLogin(bad)).toBeNull();
});
