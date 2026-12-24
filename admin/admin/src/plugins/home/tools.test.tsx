// A többi program állapota: mit ír ki, és hogy rossz válaszból nem lesz „nincs belépve”.
import { afterEach, expect, it, vi } from 'vitest';
import { act, render, tick } from '../../test-render';
import { parseTools, type Tool } from './tools';
import { ToolsSection } from './ToolsSection';

const row = (x: Partial<Tool> = {}): Tool => ({ tool: 'codex', installed: true, state: 'ok', providers: ['ChatGPT'], ...x });
let done = () => {};
afterEach(() => { done(); document.body.innerHTML = ''; vi.restoreAllMocks(); });
async function open(read: () => Promise<unknown>, install: (t: string) => Promise<unknown> = async () => null) {
  const r = await render(<ToolsSection source={{ read, install }} />); done = r.unmount; await tick(20); return r.container.textContent!;
}
const answer = (...tools: Tool[]) => async () => ({ schema: 1, tools });

it('belépve a szolgáltatóval, kilépve, ismeretlen, és egy halk sor a hiányzókról', async () => {
  const text = await open(answer(row(), row({ tool: 'pi', state: 'out', providers: [] }), row({ tool: 'opencode', installed: false, state: 'unknown', providers: [] })));
  expect(text).toContain('CodexBelépve · ChatGPT');
  expect(text).toContain('A gyakori szolgáltatóknál nincs belépve');
  expect(text).toContain('Nincs telepítve ezen a gépen: OpenCode');
});
it('a csak kulccsal működő program nem „belépve”, hanem külön fizetős', async () => {
  const text = await open(answer(row({ tool: 'opencode', providers: ['OpenAI (kulcs a környezetből)'] }), row({ tool: 'pi', providers: ['OpenAI (kulccsal)', 'Anthropic (fiókkal)'] })));
  expect(text).toContain('OpenCodeNincs fiók, API-kulccsal működik, a használat külön fizetős · OpenAI');
  expect(text).toContain('PiBelépve · OpenAI (kulccsal), Anthropic (fiókkal)');
  done(); expect(await open(answer(row({ tool: 'pi', providers: ['OpenAI (kulccsal)'] }), row({ providers: ['API-kulcs'] })))).toMatch(/PiNincs fiók, API-kulccsal.*CodexNincs fiók, API-kulccsal/);
});
it('az olvashatatlan válasz „Nem ismert”', async () => {
  const text = await open(answer(row({ state: 'unknown', providers: [] })));
  expect(text).toContain('Nem ismert'); expect(text).not.toContain('incs belépve');
});
it('hibás szolgáltatásválasznál figyelmeztet, állapotot nem állít', async () => {
  const text = await open(async () => { throw new Error('x'); });
  expect(text).toContain('most nem olvasható'); expect(text).not.toContain('Belépve');
});
it('ismeretlen alakból nem lesz állapot', () => {
  for (const bad of [null, {}, { schema: 2, tools: [] }, { schema: 1, tools: [null] }, { schema: 1, tools: [{ ...row(), state: 'igen' }] }, { schema: 1, tools: [{ ...row(), tool: 'masik' }] }, { schema: 1, tools: [{ ...row(), providers: [1] }] }]) expect(parseTools(bad)).toBeNull();
});
it('csak akkor szól a védelemről, ha nincs vagy régi; a gomb telepít, és a hibát kiírja', async () => {
  expect(await open(answer(row({ tool: 'pi', mentat: 'fresh' }), row({ mentat: null })))).not.toContain('védelme');
  done(); let state: Tool['mentat'] = 'old', fail = true; const asked: string[] = [];
  expect(await open(async () => ({ schema: 1, tools: [row({ tool: 'pi', mentat: state })] }), async t => { asked.push(t); if (fail) throw new Error('x'); state = 'fresh'; })).toContain('régebbi');
  const press = async () => { await act(async () => { document.querySelector<HTMLElement>('[aria-label="Pi: a védelem frissítése"]')!.click(); }); await tick(20); };
  await press(); expect(document.body.textContent).toContain('Most nem sikerült');
  fail = false; await press(); expect(asked).toEqual(['pi', 'pi']); expect(document.body.textContent).toContain('Kész.'); expect(document.body.textContent).not.toContain('régebbi');
});
