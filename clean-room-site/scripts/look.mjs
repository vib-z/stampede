// Look at the live page: node scripts/look.mjs <out folder> <sizes 1440x900,390x844> <moments 0,1.2,go:7.0,star> [dpr]. "go:" keeps scrolling into the moment.
// Below the story there are the places "setup", "curtain", "star" and "foot".
import { chromium } from 'playwright'; import fs from 'node:fs'; import path from 'node:path'; import { serve } from './preview.mjs'; import { PLACES, toPlace } from '../checks/browser.mjs';
const [, , out, sizes, moments, dpr = 1] = process.argv, WHERE = { setup: 'the setup', curtain: 'half way up to the star', star: 'the star', foot: 'the footer' }; fs.mkdirSync(out, { recursive: true });
const site = await serve(), said = new Set(), browser = await chromium.launch({ channel: 'chrome' });
await Promise.all(sizes.split(',').flatMap((size) => {
  const [width, height] = size.split('x').map(Number), all = moments.split(','), lanes = [[], [], [], []]; all.forEach((m, i) => lanes[i % 4].push(m));
  return lanes.filter((l) => l.length).map(async (lane) => {
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: +dpr, hasTouch: width < 700, isMobile: width < 700 });
    page.on('console', (m) => said.add(m.text().slice(0, 600))); page.on('pageerror', (e) => said.add('ERROR ' + (e.stack || e).slice(0, 900)));
    await page.goto(site.url); await page.waitForTimeout(700); said.add('class: ' + await page.evaluate(() => document.documentElement.className));
    for (const m of lane) {
      if (WHERE[m]) { await toPlace(page, PLACES.find((p) => p === WHERE[m])); await page.waitForTimeout(1700); await page.screenshot({ path: path.join(out, `${size}-${m}.png`) }); continue; }
      const go = m.startsWith('go:'), T = +(go ? m.slice(3) : m);
      await page.evaluate(([T, go]) => new Promise((done) => {
        const y = (t) => scrollTo(0, window.stage.at(t)); if (!go) { y(T); return setTimeout(done, 1700); }
        const t0 = performance.now(); (function step(n) { const k = Math.min(1, (n - t0) / 900); y(T - .55 * (1 - k)); if (k < 1) requestAnimationFrame(step); else done(); })(t0);
      }), [T, go]);
      await page.screenshot({ path: path.join(out, `${size}-T${T.toFixed(2).padStart(5, '0')}${go ? '-go' : ''}.png`) });
    }
    await page.close();
  });
}));
said.forEach((x) => console.log(x)); await browser.close(); await site.close();
