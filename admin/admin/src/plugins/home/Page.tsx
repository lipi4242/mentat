// Minden oldal fejléce és szélessége; az adatlapoké visszalépéssel.
import { ArrowLeftOutlined } from '@ant-design/icons';
import { Typography } from 'antd';
import type { ReactNode } from 'react';

export function Page({ title, wide, back, head, children }: { title: string; wide?: boolean; back?: [string, string]; head?: ReactNode; children: ReactNode }) {
  return <main className={wide ? 'home home-wide' : 'home'}>
    {back && <a className="home-back" href={`#${back[0]}`}><ArrowLeftOutlined aria-hidden /> {back[1]}</a>}
    <header className="home-head">{head ?? <Typography.Title level={1}>{title}</Typography.Title>}</header>{children}</main>;
}

export const Fact = ({ label, children }: { label: string; children: ReactNode }) => <div className="home-fact"><dt>{label}</dt><dd>{children}</dd></div>;
export const Copy = ({ text, label }: { text: string; label: string }) =>
  <Typography.Paragraph className="home-command" copyable={{ text, tooltips: ['Másolás', 'Másolva'] }} aria-label={label}><code>{text}</code></Typography.Paragraph>;
