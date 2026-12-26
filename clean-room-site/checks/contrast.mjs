// Text contrast against the pixels that are really behind each letter, all along the scroll. Live and still, wide and on a phone,
// with the page at rest at each place, and again while it is being scrolled past that place.
// Where the words stand still, a third picture without any wipes shows whether a letter is cut. No text may be under 14px, not even on the move.
// Two pictures of the same moment: one with the letters gone, one where each piece of text has a pink of its own. So we know what is behind each letter.
import { MOMENTS, PLACES, SPACING, go, live, ownClock, settled, toMoment, toPlace } from './browser.mjs';
const look = () => {
  const bar = document.querySelector('.top').getBoundingClientRect().bottom;   // words of the page that lie under the bar cannot be seen, so nobody looks for them there: soft edges of the bar's own words could be taken for them
  const look = (window.inkCount ||= {}), out = [], shown = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .5) return false; } return true; }, walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const t = walk.currentNode, e = t.parentElement; if (!t.data.trim() || e.closest('script,style,.told,.skip') || !shown(e) || getComputedStyle(e).clipPath === 'inset(50%)') continue; const r = document.createRange(); r.selectNodeContents(t); let size = parseFloat(getComputedStyle(e).fontSize); for (let n = e; n && !e.closest('.bars'); n = n.parentElement) { const s = getComputedStyle(n), m = new DOMMatrix(s.transform); size *= Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) * (parseFloat(s.scale) || 1); }
    const color = getComputedStyle(e).color.match(/[\d.]+/g).slice(0, 3).map(Number); if (!e.dataset.ink) e.dataset.ink = String((look.n = (look.n || 0) + 1)); for (const q of r.getClientRects()) { const top = e.closest('.top') ? q.top : Math.max(q.top, bar); if (q.width > 1 && q.bottom > Math.max(0, top) && top < innerHeight) out.push({ text: t.data.trim().slice(0, 36), size, color, ink: +e.dataset.ink, x: q.left, y: top, w: q.width, h: q.bottom - top }); } }
  return out;
};
const weigh = async ({ gone, pink, full, lines }) => {
  const load = async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), c = new OffscreenCanvas(b.width, b.height), g = c.getContext('2d'); g.drawImage(b, 0, 0); return g.getImageData(0, 0, b.width, b.height); };
  const [A, B, F] = await Promise.all([load(gone), load(pink), full && load(full)]), f = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }, lum = (r, g, b) => .2126 * f(r) + .7152 * f(g) + .0722 * f(b), out = [];
  for (const l of lines) {
    const ink = lum(...l.color), mine = (d, i) => d[i] > 252 && Math.abs(d[i + 1] - (l.ink % 40) * 4) <= 1 && Math.abs(d[i + 2] - 255 + Math.floor(l.ink / 40) * 20) <= 1; let n = 0, low = 0, worst = 99, whole = 0;   // mine: the solid middle of one of its own letters
    for (let y = Math.max(0, Math.floor(l.y)); y < Math.min(A.height, l.y + l.h); y++) for (let x = Math.max(0, Math.floor(l.x)); x < Math.min(A.width, l.x + l.w); x++) {
      const i = (y * A.width + x) * 4; if (F && mine(F.data, i)) whole++; if (!mine(B.data, i)) continue;
      const back = lum(A.data[i], A.data[i + 1], A.data[i + 2]), c = (Math.max(ink, back) + .05) / (Math.min(ink, back) + .05); n++; if (c < 4.5) low++; if (c < worst) worst = c;
    }
    if (n || whole) out.push({ text: l.text, n, low, worst, whole });
  }
  return out;
};
const EDGES = [.63, .77, 1.03, 1.55, 2.07, 2.79, 2.97, 3.79, 3.97, 4.85, 5.03, 5.61, 5.79, 6.61, 6.79, 7.29, 8.19, 8.35, 8.45, 8.59, 8.66, 9.27, 9.45, 10.04, 10.49];   // where words come and go
export async function checkContrast(browser, url, { step = .15, only, moments } = {}) {
  const problems = []; let looked = 0, letters = 0, lowest = 99, lowestAt = '';
  const lab = await (await browser.newContext()).newPage(); await go(lab, url + 'licences.txt').catch(() => {});
  const shoot = async (page, name, at, still) => {
    const css = (c) => page.evaluate((c) => { let s = document.querySelector('#test-ink'); if (!s) { s = document.createElement('style'); s.id = 'test-ink'; document.head.append(s); } s.textContent = c ? `body :not(svg,svg *){color:${c}!important;text-decoration-color:transparent!important}` : ''; }, c);   // a drawing behind the words stays
    const lines = await page.evaluate(look); for (const l of lines) if (l.size < 13.95) problems.push({ in: name, at, text: l.text, rule: 'text under 14px', size: +l.size.toFixed(1) }); await css('transparent'); const gone = (await page.screenshot({ animations: 'allow' })).toString('base64'); await page.evaluate(() => { document.querySelector('#test-ink').textContent = [...document.querySelectorAll('[data-ink]')].map((e) => `[data-ink="${e.dataset.ink}"]{color:rgb(255,${(e.dataset.ink % 40) * 4},${255 - Math.floor(e.dataset.ink / 40) * 20})!important}`).join('') + 'body *{text-decoration-color:transparent!important}'; }); const pink = (await page.screenshot({ animations: 'allow' })).toString('base64'); let full;
    if (still) { await page.evaluate(() => { document.querySelector('#test-ink').textContent += '.stage *{clip-path:none!important;-webkit-mask-image:none!important;mask-image:none!important}'; }); full = (await page.screenshot({ animations: 'allow' })).toString('base64'); } await css('');
    for (const r of await lab.evaluate(weigh, { gone, pink, full, lines })) { letters += r.n; if (r.n > 40 && r.worst < lowest) { lowest = r.worst; lowestAt = `${name}, ${at}, ${r.low} of ${r.n} pixels: ${r.text}`; } if (r.low > Math.max(6, r.n * .004)) problems.push({ in: name, at, text: r.text, pixels: `${r.low} of ${r.n} under 4.5`, worst: +r.worst.toFixed(2) }); if (still && r.n < r.whole * .995) problems.push({ in: name, at, text: r.text, rule: 'letters are cut', pixels: `${r.n} of ${r.whole}` }); } looked++;
  };
  const open = async (width, height) => {
    const phone = width < 700, page = await (await browser.newContext({ viewport: { width, height }, isMobile: phone, hasTouch: phone, deviceScaleFactor: 1 })).newPage(); await ownClock(page); await go(page, url); await settled(page);
    if (await live(page)) return page; problems.push({ in: `${width}x${height}`, rule: 'the live version did not start' });
  };
  // steps of 200 ms: the page moves on by 50 ms in each one, and does not count them as a slow computer
  const rest = async (page, T) => { await toMoment(page, T); await page.evaluate(() => window.tick(200, 56)); };
  // the end of the page, below the story: the two ways to set it up, and the star behind them
  const ends = async (page, name) => { for (const place of PLACES) { await toPlace(page, place); await page.evaluate(() => window.tick(200, 40)); await page.waitForTimeout(900); await shoot(page, name, place, true); } };   // the leg stamps in real time, so wait for it
  // two sizes in small steps, then eight more at the moments when the words stand still
  const more = [[375, 553], [390, 664], [320, 640], [430, 932], [820, 1180], [1024, 768], [1280, 640], [1920, 1080]];
  const sizes = [[1440, 900], [390, 844]].filter((s) => !only || s.join('x') === only);
  await Promise.all(sizes.flatMap(([width, height]) => {
    const all = moments || MOMENTS.concat(EDGES, Array.from({ length: Math.floor(10.85 / step) + 1 }, (_, i) => +(i * step).toFixed(2))); const lanes = 6, phone = width < 700;
    return [...Array.from({ length: lanes }, (_, k) => async () => {
      const page = await open(width, height), mine = all.filter((_, i) => i % lanes === k), order = [...all].sort((a, b) => a - b), from = Math.ceil(order.length * k / lanes), run = order.slice(from, Math.ceil(order.length * (k + 1) / lanes)); if (!page) return;
      for (const T of mine) { await rest(page, T); await shoot(page, `${width} live`, 'moment ' + T, T === .45 || MOMENTS.includes(T)); }
      // the same places again, this time in one steady scroll through them
      let y = await page.evaluate((T) => Math.max(0, window.stage.at(T) - 400), run[0]); await page.evaluate(async (y) => { scrollTo({ top: y, behavior: 'instant' }); await window.tick(200, 56); }, y);
      for (const T of run) { y = await page.evaluate(async ([y, T]) => { const to = window.stage.at(T); await window.tickWhile(y, to, 14); return to; }, [y, T]); await shoot(page, `${width} moving`, 'moment ' + T); }
      if (!k && !moments) await ends(page, `${width} live`);
      await page.context().close();
    }), ...['still', 'still, wide spacing'].map((kind) => async () => {
      if (moments) return;
      const context = await browser.newContext({ viewport: { width, height }, isMobile: phone, reducedMotion: 'reduce', deviceScaleFactor: 1 }), page = await context.newPage(); await go(page, url); await settled(page); if (kind !== 'still') { await page.addStyleTag({ content: SPACING }); await page.waitForTimeout(400); } const end = await page.evaluate(() => document.documentElement.scrollHeight);
      for (let y = 0; y < end; y += height - 80) { await page.evaluate((y) => scrollTo({ top: y, behavior: 'instant' }), y); await page.waitForTimeout(120); await page.evaluate(() => Promise.all([...document.images].filter((i) => i.getClientRects().length && i.getBoundingClientRect().top < innerHeight * 1.5).map((i) => i.decode().catch(() => 0)))); await shoot(page, `${width} ${kind}`, 'y ' + y); }
      await context.close();
    })].map((f) => f());
  }));
  // the menu, open, and the bar above it: moving, still, and with the reader's own spacing
  if (!moments && (!only || only === 'the menu')) await Promise.all([[390, 844, 'moving'], [320, 640, 'still'], [640, 400, 'still'], [1000, 700, 'still'], [390, 844, 'still, wide spacing']].map(async ([width, height, kind]) => {
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion: kind === 'moving' ? 'no-preference' : 'reduce', deviceScaleFactor: 1 }), page = await context.newPage(); await go(page, url); await settled(page); if (/spacing/.test(kind)) { await page.addStyleTag({ content: SPACING }); await page.waitForTimeout(400); }
    for (const part of ['top', 'ask']) { await page.evaluate((id) => { location.hash = id; }, part); await page.waitForTimeout(500); await page.evaluate(() => document.querySelector('.more').click()); await page.waitForTimeout(900); await shoot(page, `${width}x${height} ${kind}`, `the menu, from #${part}`, true); await page.evaluate(() => document.querySelector('.more').click()); await page.waitForTimeout(500); }
    await context.close();
  }));
  // the still version in low windows and on a phone with Safari's bars showing
  if (!moments && !only) await Promise.all([[640, 400], [667, 375], [844, 390], [512, 320], [390, 664]].map(async ([width, height]) => {
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', deviceScaleFactor: 1 }), page = await context.newPage(); await go(page, url); await settled(page); const end = await page.evaluate(() => document.documentElement.scrollHeight);
    for (let y = 0; y < end; y += height - 80) { await page.evaluate((y) => scrollTo({ top: y, behavior: 'instant' }), y); await page.waitForTimeout(120); await page.evaluate(() => Promise.all([...document.images].filter((i) => i.getClientRects().length && Math.abs(i.getBoundingClientRect().top) < innerHeight * 2).map((i) => i.decode().catch(() => 0)))); await shoot(page, `${width}x${height} still`, 'y ' + y); }
    await context.close();
  }));
  // the answer to a yes, while the herd runs past below it
  if (!moments && !only) await Promise.all([[1440, 900], [390, 844], [320, 640], [1280, 640], [375, 553]].map(async ([width, height]) => {
    const page = await open(width, height); if (!page) return; await rest(page, 7.85); await page.evaluate(() => document.querySelector('.yes').click()); let t = 0;
    for (const ms of [320, 480, 800, 1300, 2000, 2700, 4200]) { while (t < ms) { await page.evaluate(() => window.tick(16)); t += 16; } await shoot(page, `${width}x${height} after a yes`, ms + ' ms'); }
    await page.context().close();
  }));
  if (!moments) await Promise.all(more.filter((s) => !only || s.join('x') === only || only === 'more').map(async ([width, height]) => {
    const page = await open(width, height); if (!page) return;
    for (const T of MOMENTS) { await rest(page, T); await shoot(page, `${width}x${height} live`, 'moment ' + T, true); }
    await ends(page, `${width}x${height} live`); await page.context().close();
  }));
  await lab.context().close();
  return { name: 'Contrast', pass: !problems.length, looked, letterPixels: letters, lowest: +lowest.toFixed(2), lowestAt, problems };
}
