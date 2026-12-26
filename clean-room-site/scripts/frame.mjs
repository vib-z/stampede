// Look at single moments: node scripts/frame.mjs <out folder> <sizes 1440x900,390x844> <moments 0,1.2,5@run=0> [dpr]
import { build } from 'esbuild'; import { chromium } from 'playwright'; import path from 'node:path'; import fs from 'node:fs'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), [, , out, sizes, moments, dpr = 1] = process.argv;
const js = await build({ entryPoints: [path.join(HERE, '../src/js/still.js')], bundle: true, write: false, format: 'iife' });
const font = fs.readFileSync(path.join(HERE, '../src/fonts/geist.woff2')).toString('base64');
fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch({ channel: 'chrome' }), said = new Set();
await Promise.all(sizes.split(',').flatMap((s) => moments.split(',').map(async (m) => {
  const [w, h] = s.split('x').map(Number), [T, ...rest] = m.split('@'), o = Object.fromEntries(rest.join('@').split('&').filter(Boolean).map((k) => { const [a, v] = k.split('='); return [a, +v]; }));
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: +dpr });
  p.on('console', (c) => said.add(c.text().slice(0, 900))); p.on('pageerror', (e) => said.add('ERROR ' + String(e).slice(0, 1800)));
  await p.setContent(`<style>@font-face{font-family:Geist;src:url(data:font/woff2;base64,${font});font-weight:100 900}body{margin:0;overflow:hidden}</style><body><script>${js.outputFiles[0].text}</script>`);
  await p.evaluate(() => document.fonts.load('800 20px Geist'));
  const r = await p.evaluate((q) => { try { return window.still(q); } catch (e) { return { error: String(e).slice(0, 1800) }; } }, { w, h, dpr: +dpr, T: +T, ...o });
  if (r.error) said.add(r.error); else said.add('drawn by ' + r.renderer);
  await p.screenshot({ path: path.join(out, `${s}-T${m.replace(/[^\w.=-]/g, '_')}.png`) }); await p.close();
})));
said.forEach((x) => console.log(x)); await b.close();
