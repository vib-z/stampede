// npm run stills: draws the still pictures, the share picture and the places of the sheets, with the page's own scenes.
// Only needed after a change to the scenes. The results live in src/stills, so a build needs no browser.
import { execFile } from 'node:child_process'; import { promisify } from 'node:util'; import os from 'node:os'; import { build as bundle } from 'esbuild'; import { chromium } from 'playwright'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { build, SHAPES } from './build.mjs'; import { serve } from './preview.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url)), SRC = path.join(HERE, '../src'), OUT = path.join(SRC, 'stills');
// cwebp packs flat drawings four times smaller than the browser does. Without it the browser's own file is used.
const run = promisify(execFile), TEMP = fs.mkdtempSync(path.join(os.tmpdir(), 'stills-')), jobs = [];
const pack = async (file, png, webp) => {
  const from = path.join(TEMP, path.basename(file) + '.png'); fs.writeFileSync(from, png);
  try { await run('cwebp', ['-quiet', '-near_lossless', '40', '-z', '9', from, '-o', file]); } catch { fs.writeFileSync(file, webp); }
};
const MOMENTS = { open: 0, who: 1.3, ask: [2.5, 0], lead: 3.66, boxes: 4.3, question: 5.3, check: [6.25, 0], stop: [7.9, 0], first: 8.8, report: [9.95, 0], end: 10.7, star: 'star' };
const SIZES = { wide: { w: 1440, h: 900, dpr: 1.5 }, tall: { w: 390, h: 780, dpr: 3, at: { lead: 3.5 } }, short: { w: 390, h: 575, dpr: 3, only: 'open' }, low: { w: 844, h: 390, dpr: 2160 / 844, u: 390 / 860 } };
// at: a better moment for this shape. only: the one picture that has this shape. u: the pixels in one --u, when it is not one

fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(path.join(OUT, 'places.css'), ''); await build({ v1: '' });
const code = (await bundle({ entryPoints: [path.join(SRC, 'js/still.js')], bundle: true, write: false, format: 'iife' })).outputFiles[0].text;
const site = await serve(), browser = await chromium.launch({ channel: 'chrome' }), places = {};
await Promise.all(Object.entries(SIZES).map(async ([name, size]) => {
  // where the words really are on the still page, in parts of its own size
  const page = await browser.newPage({ viewport: { width: size.w, height: size.h }, reducedMotion: 'reduce' }); await page.goto(site.url); await page.evaluate(() => document.fonts.ready);
  const words = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('.beat')].map((b) => {
    const id = b.id || b.parentNode.id, say = b.querySelector('.say'); if (!say) return [id, null]; const at = b.getBoundingClientRect(), r = document.createRange(); r.selectNodeContents(say); const o = [1e9, 1e9, -1e9, -1e9];
    for (const q of r.getClientRects()) if (q.width > 2) { o[0] = Math.min(o[0], q.left - at.left); o[1] = Math.min(o[1], q.top - at.top); o[2] = Math.max(o[2], q.right - at.left); o[3] = Math.max(o[3], q.bottom - at.top); }
    return [id, o];
  })));
  const one = size.u || 1, upright = size.w < size.h, px = (upright ? 22 : 52) * one, py = (upright ? 26 : 44) * one, rects = {}, low = {};
  for (const [id, k] of [['open', 1], ['star', 0]]) { const [a, b, c, d] = words[id]; const more = id === 'star' && name === 'tall' ? 20 : 0; rects[id] = [(a + c) / 2, (b + d) / 2 - more, (c - a) / 2 + px * k, (d - b) / 2 + py * k + more]; }   // the smallest phones need more room for the words
  for (const id in words) if (words[id]) low[id] = words[id][3];
  places[name] = [];
  await page.goto('about:blank'); await page.addScriptTag({ content: code });
  for (const [id, m] of Object.entries(MOMENTS)) if (!size.only || size.only === id) {
    const [T, going] = [].concat(size.at?.[id] ?? m), got = await page.evaluate(async (o) => {
      const r = window.still(o), c = document.querySelector('canvas');
      const file = async (type) => { const b = new Uint8Array(await (await new Promise((f) => c.toBlob(f, type, 1))).arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s); };
      return { png: await file('image/png'), webp: await file('image/webp'), sheets: r.sheets, tags: r.tags, grid: r.grid, big: r.big };
    }, { ...size, T: +T || 0, star: T === 'star', run: going ?? 1, rects, low, words: false });
    jobs.push(pack(path.join(OUT, `${id}-${name}.webp`), Buffer.from(got.png, 'base64'), Buffer.from(got.webp, 'base64')));
    const s = got.sheets[id], u = (v) => `calc(${+(v / one).toFixed(2)} * var(--u))`, spot = (sel, x, y, w, h, more = '') => places[name].push(`html:not(.live) .${id} ${sel} { left: ${u(x)}; top: ${u(y)}; width: ${u(w)}; height: ${u(h)}; ${more}}`);
    if (id === 'who') spot('.apps', got.grid.x, got.grid.y, got.grid.w, got.grid.h); if (id === 'star') spot('.big', got.big.x - got.big.r, got.big.y - got.big.r, 2 * got.big.r, 2 * got.big.r, `left: calc(50% - ${+(got.big.r / one).toFixed(2)} * var(--u)); `);
    for (const [k, t] of Object.entries(got.tags)) if (k === id || k === 'made') { if (t.a === undefined) spot(`[data-tag="${k}"]`, t.x, t.y, t.w, t.h); else spot(`[data-tag="${k}"]`, t.x - t.w / 2, t.y - t.h, t.w, t.h, `rotate: ${+t.a.toFixed(4)}rad; `); }
    if (s?.show) places[name].push(`html:not(.live) .${id} .sheet { left: ${u(s.x - s.w / 2)}; top: ${u(s.y)}; width: ${u(s.w)}; height: ${u(s.h)}; rotate: ${+s.a.toFixed(4)}rad; }`,
      // a plain white sheet behind the picture, so the words on it can be read before the picture is there
      `html:not(.live) .${id} .pic { background: linear-gradient(var(--paper) 0 0) ${u(s.x - s.w / 2)} ${u(s.y)} / ${u(s.w)} ${u(s.h)} no-repeat; }`);
  }
  await page.close();
}));
fs.writeFileSync(path.join(OUT, 'places.css'), `/* Written by scripts/stills.mjs */\n${places.wide.join('\n')}\n@media (--tall) {\n${places.tall.join('\n')}\n}\n@media (--low) {\n${places.low.join('\n')}\n}\n`);
await Promise.all(jobs);
// the share picture is the opening of the live page itself, without anything to press
await build({ v1: '' }); const card = await browser.newPage({ viewport: { width: 1200, height: 630 } }); await card.goto(site.url); await card.addStyleTag({ content: '.top :is(.links, .more, .switch, .get) { visibility: hidden; }' });
await card.waitForTimeout(6000); await card.screenshot({ path: path.join(SRC, 'share.png') }); await card.close();
await browser.close(); await site.close(); await build({ v1: '' });
for (const f of fs.readdirSync(OUT)) console.log(f, Math.round(fs.statSync(path.join(OUT, f)).size / 1024) + ' KB');
