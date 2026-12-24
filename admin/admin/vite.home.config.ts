import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';

/** A csomagba került könyvtárak licencszövege: a minifikált kód mellé ezt is adni kell. */
function licenses(): Plugin {
  return {
    name: 'home-licenses',
    generateBundle(_options, bundle) {
      const found = new Map<string, string>();
      for (const chunk of Object.values(bundle)) for (const id of chunk.type === 'chunk' ? Object.keys(chunk.modules) : []) {
        const dir = /^.*\/node_modules\/(?:@[^/]+\/)?[^/]+/.exec(id.replace(/^\0/, ''))?.[0];
        if (!dir || !existsSync(`${dir}/package.json`)) continue;
        const pkg = JSON.parse(readFileSync(`${dir}/package.json`, 'utf8'));
        const file = readdirSync(dir).find(f => /^licen[cs]e/i.test(f));
        // A kiadási szűrő e-mail-címet nem enged ki; a szerző neve és a licenc szövege marad.
        const text = file ? readFileSync(`${dir}/${file}`, 'utf8').replace(/\s*<?[\w.+-]+@[\w-]+\.[\w.]+>?/g, '').replace(/\r/g, '').replace(/[ \t]+$/gm, '').trim() : 'No license file in the package.';
        found.set(`${pkg.name} ${pkg.version}`, `License: ${pkg.license ?? 'not stated'}\n\n${text}`);
      }
      found.set('@lobehub/icons-static-svg 1.107.0', `License: MIT\n\n${readFileSync(['src', 'plugins', 'home', 'brands.LICENSE'].join('/'), 'utf8').trim()}`);
      this.emitFile({ type: 'asset', fileName: 'LICENSES.txt', source: [...found].sort(([a], [b]) => (a < b ? -1 : 1)).map(([n, t]) => `${n}\n${t}\n`).join(`\n${'-'.repeat(72)}\n\n`) });
    },
  };
}

// A helyi, önálló Mentat Home (home.html). Külön csomag: az Admin Cloudflare-csomagjába nem kerül
// bejelentkezés nélküli oldal. A home-ui/ verziókezelt és így megy ki, a felhasználónak nem kell
// Node; a homeUi.test.ts méri, hogy a forrásból épül. Állandó fájlnevek: a bump.py a lefordított
// fájlban is átírja a kiadás címét, és a név ettől nem változhat.
export default defineConfig({
  base: './',
  publicDir: false,
  plugins: [react(), licenses()],
  build: {
    outDir: 'home-ui', emptyOutDir: true, chunkSizeWarningLimit: 1000,
    rollupOptions: { input: 'home.html', output: { entryFileNames: 'home.js', chunkFileNames: '[name].js', assetFileNames: '[name][extname]' } },
  },
});
