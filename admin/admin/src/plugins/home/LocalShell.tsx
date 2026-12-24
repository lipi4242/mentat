// A helyi Home kerete: összecsukható navigáció; mobilon fent öt nézet, a fiókok és a beállítások a fejlécben.
import { ClusterOutlined, HomeOutlined, MenuFoldOutlined, MenuUnfoldOutlined, OrderedListOutlined, PartitionOutlined, SettingOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Alert, Button, ConfigProvider, Grid, Layout, Menu, Skeleton } from 'antd';
import huHU from 'antd/locale/hu_HU';
import { Component, useEffect, useState, type ReactNode } from 'react';
import { AgentPage } from './AgentPage';
import { AgentsView } from './AgentsPage';
import { localBacklog, type BacklogSource } from './backlog';
import { BacklogView } from './BacklogPage';
import './home.css';
import './parts.css';
import { HomeView } from './HomePage';
import { SettingsView } from './LocalViews';
import { localLogin, useLogins, type LoginSource } from './login';
import { AccountsView, LoginNotice } from './LoginSection';
import { MachinePage, MachinesView } from './MachinesPage';
import { loadMode, saveMode, useDark, type Mode } from './mode';
import { localModel, useModel, type ModelSource } from './model';
import { PackagePage } from './PackagePage';
import { RepoPage } from './RepoPage';
import { SharedContext } from './shared';
import { HomeTheme } from './theme';
import { localTools, type ToolsSource } from './tools';
import { ToolsSection } from './ToolsSection';
import { outside } from './words';
import { WorkView } from './WorkPage';

const MAIN = [
  { key: 'home', icon: <HomeOutlined />, label: 'Home' }, { key: 'agentek', icon: <TeamOutlined />, label: 'Agentek' },
  { key: 'munka', icon: <PartitionOutlined />, label: 'Munkaszervezés', brief: 'Munka' }, { key: 'gepek', icon: <ClusterOutlined />, label: 'Gépek' }, { key: 'backlog', icon: <OrderedListOutlined />, label: 'Backlog' },
];
const EVERY_SIDE = [{ key: 'fiokok', icon: <UserOutlined />, label: 'Fiókok' }, { key: 'beallitasok', icon: <SettingOutlined />, label: 'Beállítások' }];
// az adatlap ahhoz a menüponthoz tartozik, ahonnan jellemzően nyílik
const PARENT: Record<string, string> = { agent: 'agentek', repo: 'agentek', csomag: 'munka', gep: 'gepek' };

/** Egy hibás adat egy oldalt vihet el, a menüt nem. */
class Guard extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  render() { return this.state.broken ? <main className="home"><Alert type="warning" showIcon message="Ez az oldal most nem jeleníthető meg." description="A többi menüpont működik." /></main> : this.props.children; }
}

const SIDE = outside() ? EVERY_SIDE.filter(i => i.key !== 'fiokok') : EVERY_SIDE;

const Shown = ({ page }: { page: () => ReactNode }) => <>{page()}</>;
type Route = { view: string; id: string };
function fromHash(): Route {
  const [view, ...rest] = window.location.hash.slice(1).split('/');
  let id = ''; try { id = decodeURIComponent(rest.join('/')); } catch { /* sérült cím: a kezdőlap */ }
  return (Object.keys(PARENT).includes(view) && id) || [...MAIN, ...SIDE].some(i => i.key === view) ? { view, id } : { view: 'home', id: '' };
}

export function LocalShell({ model = localModel, backlog = localBacklog, login = localLogin, tools = localTools }: { model?: ModelSource; backlog?: BacklogSource; login?: LoginSource; tools?: ToolsSource }) {
  const [{ view, id }, setRoute] = useState(fromHash), [folded, setFolded] = useState(false), [mode, setMode] = useState<Mode>(loadMode);
  const dark = useDark(mode), wide = Grid.useBreakpoint().md;
  const live = useModel(model), logins = useLogins(login);
  useEffect(() => {
    const go = () => { setRoute(fromHash()); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', go);
    return () => window.removeEventListener('hashchange', go);
  }, []);
  useEffect(() => { document.documentElement.style.colorScheme = dark ? 'dark' : 'light'; }, [dark]);
  const menu = (items: typeof MAIN) => <Menu mode={wide ? 'inline' : 'horizontal'} selectedKeys={[PARENT[view] ?? view]} disabledOverflow
    items={items.map(({ brief, ...i }) => ({ ...i, label: wide ? i.label : brief ?? i.label }))} onClick={({ key }) => { window.location.hash = key; }} />;
  const pages: Record<string, () => ReactNode> = {
    home: () => <HomeView />, agentek: () => <AgentsView />, munka: () => <WorkView />, gepek: () => <MachinesView />, backlog: () => <BacklogView source={backlog} />,
    agent: () => <AgentPage id={id} />, repo: () => <RepoPage id={id} />, csomag: () => <PackagePage id={id} item={backlog.item} />, gep: () => <MachinePage id={id} />,
  };

  return <ConfigProvider locale={huHU}><HomeTheme dark={dark}>
    <Layout className="home-shell" hasSider={wide}>
      {wide ? <Layout.Sider width={224} collapsedWidth={64} collapsed={folded} theme={dark ? 'dark' : 'light'} className="home-nav">
        <div className="home-brand">{!folded && <strong>Mentat</strong>}
          <Button type="text" icon={folded ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />} aria-label={folded ? 'Menü kinyitása' : 'Menü összecsukása'} aria-expanded={!folded} onClick={() => setFolded(!folded)} /></div>
        <nav aria-label="Fő menü">{menu([...MAIN, ...SIDE])}</nav>
      </Layout.Sider> : <div className="home-topnav"><div className="home-brand"><strong>Mentat</strong><span>{SIDE.map(i => <Button key={i.key} type="text" icon={i.icon} aria-label={i.label} href={`#${i.key}`} aria-current={view === i.key ? 'page' : undefined} />)}</span></div>
        <nav aria-label="Fő menü">{menu(MAIN)}</nav></div>}
      <Layout.Content>
        {view !== 'fiokok' && !outside() && <LoginNotice logins={logins} />}
        {view === 'fiokok' ? <AccountsView logins={logins}><ToolsSection source={tools} /></AccountsView>
          : view === 'beallitasok' ? <SettingsView mode={mode} onMode={m => { saveMode(m); setMode(m); }} />
          : <>
            {live.failed && <div className="home home-notice"><Alert type="warning" showIcon message={live.model ? 'Nem frissült. Az utolsó ismert állapotot látod.' : 'Most nem látom, mi fut.'} action={<Button size="small" onClick={live.reload}>Újra</Button>} /></div>}
            {!live.failed && live.model?.machines.some(m => m.state === 'loading') && <p className="home home-notice home-muted" role="status">Még nem minden szerver válaszolt, az állandó agentek listája hiányos.</p>}
            {live.model ? <SharedContext.Provider value={live.model}><Guard key={`${view}/${id}`}><Shown page={pages[view]} /></Guard></SharedContext.Provider> : !live.failed && <main className="home"><Skeleton active aria-label="Betöltés" /></main>}
          </>}
      </Layout.Content>
    </Layout>
  </HomeTheme></ConfigProvider>;
}
