// A nézetek a közös modellből: mi látszik, mi köt össze, és hogy a hiány sosem néz ki csendnek vagy nullának.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, tick } from '../../test-render';
import { arrange, byRepo, warnings } from './arrange';
import { moved, parseBacklog, useBacklog, type BacklogSource, type Item } from './backlog';
import { LocalShell } from './LocalShell';
import type { LoginSource } from './login';
import { parseModel } from './model';
import { agent, model, NOW, pack, raw, sampleBacklog } from './SampleData';
import { ago, monogram } from './words';

const login: LoginSource = { now: () => 0, read: async () => ({ schema: 1, installed: true, accounts: [] }), send: async () => null };
let done = () => {};
beforeEach(() => { vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {} }); vi.stubGlobal('scrollTo', () => {}); vi.spyOn(console, 'error').mockImplementation(() => {}); });
afterEach(() => { done(); done = () => {}; document.body.innerHTML = ''; vi.restoreAllMocks(); vi.unstubAllGlobals(); });
async function open(hash: string, data: unknown = raw, backlog: BacklogSource = sampleBacklog()) {
  done(); window.location.hash = `#${hash}`;
  const r = await render(<LocalShell model={async () => { if (data instanceof Error) throw data; return data; }} login={login} backlog={backlog} tools={{ read: async () => ({ schema: 1, tools: [] }), install: async () => null }} />);
  done = r.unmount; await tick(20); return r.container.querySelector('.ant-layout-content')!;
}
const click = async (e: Element | null | undefined) => { await act(async () => { (e as HTMLElement).click(); }); await tick(20); };
const byLabel = (c: ParentNode, l: string) => c.querySelector(`[aria-label="${l}"]`);

describe('Munkaszervezés', () => {
  it('a csomag bal oldalt, akik együtt dolgoznak rajta, mellette; a vezető koronás és első', async () => {
    const c = await open('munka'), rows = [...c.querySelectorAll('.wk')];
    const shared = rows.find(r => r.textContent!.includes('Új honlap'))!;
    expect(shared.querySelector('.wk-left')!.textContent).toContain('bolt'); expect(shared.textContent).toContain('1/3'); expect(shared.textContent).toContain('Lejárt: 2026-12-20');
    const names = [...shared.querySelectorAll('.wk-right .ab-name')].map(a => a.getAttribute('aria-label')!);
    expect(names).toHaveLength(2); expect(names[0]).toContain('Vezető: Codex'); expect(names[0]).toContain('Rád vár'); expect(names[1]).not.toContain('Vezető');
    expect(rows.map(r => r.textContent).join()).toContain('Jegyzetek rendezése'); expect(c.textContent).not.toContain('Régi próba');
  });
  it('a gazda nélküli csomag és a munka nélküli agent is látszik; a régi kérésre', async () => {
    const c = await open('munka');
    for (const x of ['Nincs rajta agent', 'Számlázás', 'Feltételei nem ismertek', 'Munkacsomag nélkül', 'Zénó']) expect(c.textContent).toContain(x);
    await click([...c.querySelectorAll('button')].find(b => b.textContent!.includes('1 megnyitott munka egy napja csendben'))); expect(c.textContent).toContain('Régi próba');
  });
  it('ugyanaz a csapat több csomaggal egy csoport; a baj előre kerül', () => {
    const m = { ...model, agents: [agent({ id: 'a' }), agent({ id: 'b', state: 'stopped' })], packages: [pack({ id: '1', agents: ['a'] }), pack({ id: '2', agents: ['a'] }), pack({ id: '3', agents: ['b', 'eltunt'] }), pack({ id: '4', agents: ['a'], lead: 'a' }), pack({ id: '5', agents: ['a'], updated: NOW - 8 * 86_400 })] };
    expect(arrange(m, false).groups.map(g => g.packages.map(p => p.id))).toEqual([['3'], ['1', '2'], ['4']]);
    expect(arrange(m, false).stale).toBe(1); expect(arrange(m, true).groups[1].packages).toHaveLength(3);
  });
});

describe('Agentek és adatlapok', () => {
  it('repónként egy sor: állandók és megnyitottak külön, elöl a flottamenedzser, színes panellel', async () => {
    const c = await open('agentek'), rows = [...c.querySelectorAll('.ag')];
    expect(rows[0].textContent).toContain('Zénó'); expect(rows[0].querySelector('.ab-manager')).not.toBeNull();
    const bolt = rows.find(r => r.querySelector('h2')!.textContent!.includes('bolt'))!;
    expect(bolt.querySelector('.ag-always')!.textContent).toContain('Anna'); expect(bolt.querySelector('.ag-local')!.textContent).toContain('Fejléc'); expect(bolt.querySelector('.ag-local')!.textContent).not.toContain('Anna');
    expect(c.textContent).not.toContain('Dani'); expect(c.textContent).toContain('régóta csendben: 2');
  });
  it('agent: hol fut, modell, Telegram, folyamatban és befejezett', async () => {
    let c = await open('agent/zeno');
    for (const x of ['Zénó', 'flottamenedzser', 'Szerver', 'claude-opus-5-6', '@zeno_bot', 'Tervek', 'Most nincs munkacsomagja', "ssh a@egy 'fleet doctor zeno'"]) expect(c.textContent).toContain(x);
    c = await open('agent/s1'); expect(c.textContent).toContain('Új honlap'); expect(c.textContent).not.toContain('Telegram');
    c = await open('agent/s3'); expect(c.textContent).toContain('nem ismert');
    c = await open('agent/nincs'); expect(c.textContent).toContain('már nem látszik');
  });
  it('munkacsomag: feltételre kattintva a teljes szöveg és a bizonyíték', async () => {
    let c = await open('csomag/k1'); expect(c.textContent).not.toContain('Képernyőkép csatolva');
    await click(c.querySelector('.ck .ant-collapse-header')); expect(c.textContent).toContain('Képernyőkép csatolva'); expect(c.textContent).toContain('A teljes leírás.');
    c = await open('csomag/i2'); expect(c.textContent).toContain('Részletek'); expect(c.textContent).toContain('0/1');
    c = await open('csomag/x', raw, { ...sampleBacklog(), item: async () => { throw new Error('x'); } }); expect(c.textContent).toContain('most nem olvasható');
  });
  it('gép: csak az ottani agentek, másolható belépés; repó: fajta', async () => {
    let c = await open(`gep/${encodeURIComponent('a@egy')}`); expect(c.textContent).toContain('ssh a@egy'); expect(c.textContent).toContain('Anna'); expect(c.textContent).not.toContain('Fejléc');
    c = await open('gepek'); expect(c.textContent).toContain('4 futó agent'.replace('4', '3')); expect(c.textContent).toContain('1 futó agent');
    c = await open(`repo/${encodeURIComponent('ceg/bolt')}`); expect(c.textContent).toContain('Mentat-aggyal'); expect(c.textContent).toContain('Számlázás');
  });
  it('sérült vagy ismeretlen cím a kezdőlap', async () => { for (const h of ['%E0%A4%A', 'nincsilyen', 'agent/', 'agent/%E0%A4%A']) expect((await open(h)).textContent).toContain('Futó agent'); });
});

describe('Home és hibák', () => {
  it('számok, a figyelmeztetések oka, és aki rád vár', async () => {
    const c = await open('home'); for (const x of ['Futó agent4', '1 állandó, 3 megnyitott'.slice(0, 9), 'Anna leállt.', 'Szerver lemeze majdnem tele: 1 GB szabad.', 'Rád vár', 'Elkezdett4']) expect(c.textContent).toContain(x);
    expect((await open('home', { ...raw, tasks: null, backlog: 'silent' })).textContent).toContain('Befejezett–nincs adat');
  });
  it('olvasási hiba vagy ismeretlen alak nem „nincs munka”', async () => {
    for (const bad of [new Error('x'), {}, { ...raw, readable: false }, { ...raw, schema: 2 }, { ...raw, agents: null }, { ...raw, agents: [{ id: 5 }] }]) for (const tab of ['home', 'agentek', 'munka', 'agent/zeno']) {
      const c = await open(tab, bad); expect(c.textContent).toContain('Most nem látom, mi fut'); expect(c.textContent).not.toContain('Most nem fut');
    }
  });
  it('amíg egy szerver nem válaszolt, látszik, hogy a lista hiányos', async () => {
    const wait = { ...raw, machines: model.machines.map((x, i) => (i ? { ...x, state: 'loading' } : x)) };
    expect((await open('home', wait)).textContent).toContain('Még nem minden szerver válaszolt'); expect((await open('home')).textContent).not.toContain('Még nem minden');
  });
  it('a sosem válaszolt gépnél nem nulla agent áll, hanem hogy nem tudjuk', async () => {
    const mute = { ...raw, machines: [{ ...model.machines[1], id: 'x', state: 'silent', facts: null, seen: null }] };
    expect((await open('gepek', mute)).textContent).not.toContain('0 futó'); expect((await open('gep/x', mute)).textContent).toContain('nem tudjuk, mi fut rajta');
  });
  it('üres gép: egy mondat; ismeretlen állapotszóból nem lesz „dolgozik”', async () => {
    const empty = { ...raw, agents: [], repos: [], packages: [], done: [] };
    expect((await open('munka', empty)).textContent).toContain('Most nem fut munka'); expect((await open('agentek', empty)).textContent).toContain('Itt most nem fut agent');
    expect(parseModel({ ...raw, agents: [{ ...agent({ id: 'a' }), state: 'uj' }] })!.agents[0].state).toBe('unknown');
    expect(warnings({ ...model, agents: [], machines: [{ ...model.machines[1], state: 'silent', facts: null }], unreadable_boards: 1 }).map(w => w.text)).toEqual(['Szerver nem válaszol.', '1 közös munkatábla nem olvasható.']);
    expect(warnings({ ...model, agents: [], machines: [], ignored_boxes: 1 }).map(w => w.text)).toEqual([expect.stringContaining('home.json hibás')]);
    expect(byRepo(model, true, 'helyi').rows.flatMap(r => r.always)).toEqual([]);
  });
  it('idő és monogram', () => { expect([10, 600, 9000, 900000, null].map(d => ago(d && NOW - d, NOW))).toEqual(['most', '10 perce', '2 órája', '10 napja', 'nem ismert']); expect(['Önökért – Kata', '🎬', 'Zénó'].map(monogram)).toEqual(['ÖK', '?', 'Z']); });
});

describe('Backlog', () => {
  it('szűrésben mozgatva a szomszédhoz képest kerül arrébb, és a teljes sorszám látszik', async () => {
    const b = sampleBacklog(), c = await open('backlog', raw, b);
    const box = c.querySelector('.ant-input-search input') as HTMLInputElement;
    const type = async (v: string) => { await act(async () => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(box, v); box.dispatchEvent(new Event('input', { bubbles: true })); }); await tick(20); };
    await type('husegkartya'); expect(c.textContent).toContain('1 tétel'); expect(c.querySelector('.bl-rank')!.textContent).toBe('3');
    await type(''); await click([...c.querySelectorAll('.ant-segmented-item')].find(x => x.textContent === 'Nyitott')?.querySelector('input'));
    expect(c.querySelectorAll('.bl')).toHaveLength(3); await click(byLabel(c, 'BOLT-4 a lista elejére'));
    expect(b.moves).toEqual([{ item: 'i4', before: 'i2' }]); expect([...c.querySelectorAll('.bl-rank')].map(x => x.textContent)).toEqual(['2', '3', '4']); expect(c.querySelector('.bl .pc-key')!.textContent).toBe('BOLT-4');
  });
  it('egy régi olvasás nem írja vissza a sorrendet, és a mozgatások sorban mennek ki', async () => {
    const all = parseBacklog(await sampleBacklog().read())!.items.slice(0, 3), sent: string[] = [];
    let server = all, slow: (() => void) | null = null, hold = false;
    const src: BacklogSource = { ...sampleBacklog(),
      read: async () => { const seen = { schema: 1, state: 'ready', items: server }; if (hold) { hold = false; await new Promise<void>(r => { slow = r; }); } return seen; },
      move: async m => { sent.push('be'); await tick(5); server = moved(server, m); sent.push('ki'); } };
    let api!: ReturnType<typeof useBacklog>;
    const Probe = () => { api = useBacklog(src); return null; }, r = await render(<Probe />); done = r.unmount; await tick(10);
    hold = true; Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
    const late = act(async () => { await api.reload(); }); await tick(5);
    await act(async () => { await Promise.all([api.move({ item: all[2].id, before: all[0].id }), api.move({ item: all[1].id, before: all[0].id })]); });
    slow!(); await late; expect(sent).toEqual(['be', 'ki', 'be', 'ki']);
    expect(api.data!.items.map(x => x.id)).toEqual([all[2].id, all[1].id, all[0].id]);
    expect(server.map(x => x.id)).toEqual(api.data!.items.map(x => x.id));
  });
  it('egy hibás adat egy oldalt visz el, a menü és a többi oldal marad; idegen cím a kezdőlapra visz', async () => {
    const bad = { ...raw, agents: raw.agents.map(a => ({ ...a, doing: { x: 1 } })) };
    expect((await open('agentek', bad)).textContent).toContain('most nem jeleníthető meg'); expect(document.querySelector('nav')!.textContent).toContain('Gépek');
    expect((await open('constructor/x')).textContent).toContain('Futó agent');
  });
  it('ahol a szerver listája nem olvasható, ott nem nulla agent áll, hanem figyelmeztetés', async () => {
    const half = { ...raw, machines: [{ ...model.machines[1], state: 'up', listed: false }] };
    expect((await open('gepek', half)).textContent).not.toContain('0 futó'); expect((await open('home', half)).textContent).toContain('listája most nem olvasható');
  });
  it('sikertelen mentésnél a régi sorrend áll vissza, és megmondja', async () => {
    const b = { ...sampleBacklog(), move: async () => { throw new Error('x'); } }, c = await open('backlog', raw, b);
    await click(byLabel(c, 'BOLT-2 feljebb')); expect(c.textContent).toContain('Az áthelyezés nem sikerült'); expect(c.querySelector('.bl .pc-key')!.textContent).toBe('BOLT-1');
  });
  it('be nem kötött, néma és üres lista három külön mondat', async () => {
    const of = (state: string) => ({ ...sampleBacklog(), read: async () => ({ schema: 1, state, items: [] }) });
    for (const [s, t] of [['off', 'Még nincs bekötve'], ['silent', 'nem válaszol'], ['ready', 'Nincs nyitott tétel']]) expect((await open('backlog', raw, of(s))).textContent).toContain(t);
    expect(parseBacklog({ schema: 1, state: 'ready' })).toBeNull();
  });
  it('áthelyezés elé és mögé', () => {
    const l = 'abcd'.split('').map(id => ({ id }) as Item), ids = (x: Item[]) => x.map(i => i.id).join('');
    expect([moved(l, { item: 'd', before: 'b' }), moved(l, { item: 'a', after: 'c' }), moved(l, { item: 'x', before: 'b' }), moved(l, { item: 'a', before: 'x' })].map(ids)).toEqual(['adbc', 'bcad', 'abcd', 'abcd']);
  });
});
