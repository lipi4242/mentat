// A Home témája: a feladatok semleges palettája (plugins/todo) világosban, antd dark algoritmus sötétben.
// A `cssVar.key` osztály adja a home.css változóit, ezért a gyökérelem ugyanezt az osztályt viseli.
import { ConfigProvider, theme } from 'antd';
import type { ReactNode } from 'react';

const KEY = 'mentat-home';
export function HomeTheme({ dark = false, children }: { dark?: boolean; children: ReactNode }) {
  return <ConfigProvider theme={{
    cssVar: { key: KEY }, algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
    token: { colorPrimary: dark ? '#5aa39b' : '#3d7a73', colorLink: dark ? '#7fbdb6' : '#3d7a73', colorSuccess: dark ? '#7fbdb6' : '#3d7a73', colorPrimaryBg: dark ? '#1f3735' : '#e3eeec', colorPrimaryBorder: dark ? '#35625d' : '#9cc4bf', colorPrimaryBorderHover: dark ? '#4a837c' : '#7fb0aa', borderRadius: 6, fontSize: 15,
      ...(dark ? {} : { colorText: '#2b3338', colorTextSecondary: '#5b666d', colorBgLayout: '#f7f8f8' }) },
    components: { Menu: { itemSelectedBg: dark ? '#1f3735' : '#e3eeec', itemSelectedColor: dark ? '#9fd3cc' : '#2d5f59' } },
  }}><div className={`${KEY} home-root`}>{children}</div></ConfigProvider>;
}
