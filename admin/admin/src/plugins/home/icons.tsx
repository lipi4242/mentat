// A rajzok egy helyen: állapot, fajta, repozitórium, harness, szolgáltató.
import { CheckOutlined, CloseOutlined, CloudServerOutlined, CodeOutlined, ExclamationOutlined, FolderOutlined, LaptopOutlined, PoweroffOutlined, QuestionOutlined, RobotOutlined } from '@ant-design/icons';
import type { ReactNode } from 'react';
import { BRANDS } from './brands';
import type { AgentState, Repo } from './model';

const Svg = ({ children, box = 24 }: { children: ReactNode; box?: number }) =>
  <svg className="hi" viewBox={`0 0 ${box} ${box}`} width="1em" height="1em" fill="currentColor" fillRule="evenodd" aria-hidden>{children}</svg>;

const ALIAS: Record<string, string> = { claude: 'claudecode', google: 'gemini', 'openai-codex': 'openai' };
/** Ismeretlen márkának nincs rajza: a neve áll ott, nem egy hasonló jel. */
export function Brand({ of }: { of: string }) {
  const name = ALIAS[of] ?? of;
  return Object.hasOwn(BRANDS, name) ? <Svg>{BRANDS[name].map(d => <path key={d} d={d} />)}</Svg> : <span className="hi-word">{of}</span>;
}

const Brain = () => <svg className="hi" viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
  <path d="M12 5a3 3 0 0 0-5.8-1A3.5 3.5 0 0 0 4 9.5a3.6 3.6 0 0 0 .6 5.7A3.6 3.6 0 0 0 9 20a3 3 0 0 0 3-2.6zM12 5a3 3 0 0 1 5.8-1A3.5 3.5 0 0 1 20 9.5a3.6 3.6 0 0 1-.6 5.7A3.6 3.6 0 0 1 15 20a3 3 0 0 1-3-2.6M8 9.5c1.2 0 2 .8 2 2M16 9.500c-1.200 0-2 .8-2 2" /></svg>;
export const Crown = () => <Svg><path d="M3 7l4.500 3.500L12 4l4.500 6.500L21 7l-1.800 11H4.800z" /></Svg>;

export const REPO_ICON: Record<Repo['kind'], ReactNode> = { plain: <CodeOutlined />, mentat: <Brain />, agent: <RobotOutlined />, folder: <FolderOutlined /> };
export const MachineIcon = ({ own }: { own: boolean }) => (own ? <LaptopOutlined /> : <CloudServerOutlined />);
const Dots = () => <span className="ab-dots"><i /><i /><i /></span>;
export const STATE_ICON: Record<AgentState, ReactNode> = {
  needs_you: <ExclamationOutlined />, stopped: <ExclamationOutlined />, down: <CloseOutlined />, working: <Dots />, background: <Dots />,
  idle: <CheckOutlined />, unknown: <QuestionOutlined />, off: <PoweroffOutlined />,
};
