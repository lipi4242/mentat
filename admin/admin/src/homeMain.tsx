// A helyi, önálló Home belépője: nincs bejelentkezés, nincs Cloudflare, csak az azonos originű olvasó.
import '@refinedev/antd/dist/reset.css';
import React from 'react';
import ReactDOM from 'react-dom/client';
import { LocalShell } from './plugins/home/LocalShell';

async function start() {
  // ?minta — csak a fejlesztői szerveren; a kiadott csomag nem mutathat fiktív adatot
  const sample = import.meta.env.DEV && new URLSearchParams(window.location.search).has('minta') ? (await import('./plugins/home/SampleData')).sampleSources : {};
  ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><LocalShell {...sample} /></React.StrictMode>);
}
void start();
