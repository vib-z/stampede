// axe at the top, in the middle and at the end, with motion on and with reduced motion, on a wide screen, on a phone and in a low window. Then our own rules on headings, focus and touch.
// The links of a menu that is shut cannot be reached, so they do not count. Where there is a menu, axe and the Tab key go through it once more while it is open.
// Touch is measured at ten more sizes, because a thing that is big enough at 390 wide can be too small at 320.
import fs from 'node:fs'; import { createRequire } from 'node:module'; import { go, live, ownClock, settled } from './browser.mjs';
const axe = fs.readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8');
// Every stop of the Tab key is on screen, and its ring can really be seen, at phone width too, for people who zoom in. Two pictures, with the ring and without it:
// they differ by 3 to 1 on as many pixels as a line of 2 pixels around the thing, and going outward from its edge there is a line that was not there before.
async function tabs(browser, url, width, height, reducedMotion, name, menu) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion }), page = await context.newPage(), problems = []; await ownClock(page); await go(page, url); await settled(page); let stops = 0; if (menu) { await page.focus('.more'); await page.keyboard.press('Space'); await page.waitForTimeout(600); }
  for (; stops < 30; stops++) {
    await page.keyboard.press('Tab'); await page.evaluate(() => window.tick(200, 40));
    const f = await page.evaluate(async (menu) => {
      const e = document.activeElement; if (e === document.body) return null; await Promise.all([...document.images].filter((i) => i.getClientRects().length && Math.abs(i.getBoundingClientRect().top) < innerHeight).map((i) => i.decode().catch(() => 0)));
      const r = (menu && e.closest('.links') ? e.querySelector('b') : e).getBoundingClientRect(), mid = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2), x = Math.max(0, r.left - 16), y = Math.max(0, r.top - 16);
      return { edge: [r.left - x, r.top - y, r.width, r.height], text: (e.getAttribute('aria-label') || e.textContent.trim() || e.className).trim().slice(0, 40), on: r.top >= 0 && r.bottom <= innerHeight + 1, seen: !!mid && (e.contains(mid) || mid.contains(e)), round: 2 * (r.width + r.height), clip: { x, y, width: Math.min(innerWidth, r.right + 16) - x, height: Math.min(innerHeight, r.bottom + 16) - y } };
    }, menu);
    if (!f) break; const { clip, round, edge, ...who } = f; if (!f.on || !f.seen) { problems.push({ in: name, rule: 'focus is hidden', ...who }); continue; }
    const shot = async () => (await page.screenshot({ clip, animations: 'allow' })).toString('base64'), a = await shot();
    await page.evaluate(() => { const s = document.createElement('style'); s.id = 'no-ring'; s.textContent = '*{outline-color:transparent!important;box-shadow:none!important}'; document.head.append(s); }); const b = await shot(); await page.evaluate(() => document.querySelector('#no-ring').remove());
    const [pixels, lines] = await page.evaluate(async ([two, [ex, ey, ew, eh]]) => {
      let W, H;
      const [A, B] = await Promise.all(two.map(async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(W = b.width, H = b.height).getContext('2d'); g.drawImage(b, 0, 0); return g.getImageData(0, 0, W, H).data; }));
      const f = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }, lum = (d, i) => .2126 * f(d[i]) + .7152 * f(d[i + 1]) + .0722 * f(d[i + 2]); let n = 0;
      const apart = (p, q) => (Math.max(p, q) + .05) / (Math.min(p, q) + .05); for (let i = 0; i < A.length; i += 4) if (apart(lum(A, i), lum(B, i)) >= 3) n++;
      const turns = (d, way) => { let was = way[0], k = 0; for (let i = 1; i < way.length - 1; i++) { const p = lum(d, way[i]); if (apart(p, lum(d, was)) >= 1.5 && apart(p, lum(d, way[i + 1])) < 1.15) { k++; was = way[i]; } } return k; };
      let all = 0, more = 0; for (let t = .2; t < .81; t += .05) for (const [x, y, i, j] of [[ex + ew * t, ey, 0, -1], [ex + ew * t, ey + eh, 0, 1], [ex, ey + eh * t, -1, 0], [ex + ew, ey + eh * t, 1, 0]]) {
        const way = []; for (let k = -3; k < 15; k++) { const X = Math.floor(x + i * k), Y = Math.floor(y + j * k); if (X >= 0 && Y >= 0 && X < W && Y < H) way.push((Y * W + X) * 4); } if (way.length < 14) continue; all++; if (turns(A, way) > turns(B, way)) more++;
      }
      return [n, more / all];
    }, [[a, b], edge]);
    if (process.env.RINGS) console.log(name, who.text, pixels, 'of', Math.round(2 * round), '| a line on', Math.round(lines * 100) + '%'); if (pixels < 1.6 * round || lines < .4) problems.push({ in: name, rule: 'the focus ring cannot be seen', text: who.text, pixels, needed: Math.round(2 * round), lineSeenOn: Math.round(lines * 100) + '%' });
  }
  const all = await page.evaluate(() => [...document.querySelectorAll('a[href],button')].filter((e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').length) - (menu ? 2 : 0); if (stops !== all) problems.push({ in: name, rule: 'the Tab key should stop at every link and button', stops, all });   // before the menu come the logo and its button
  await context.close(); return { stops, problems };
}
// 44 pixels for a finger: the box itself, or what a touch really hits around a link in a line of text
const fingers = () => {
  const out = [], hits = (e) => { e.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; return [[0, -21.5], [0, 21.5], [-21.5, 0], [21.5, 0]].every(([i, j]) => e.contains(document.elementFromPoint(x + i, y + j))); };
  for (const e of document.querySelectorAll('a:not(.skip),button')) { if (getComputedStyle(e).display === 'none' || getComputedStyle(e).visibility === 'hidden') continue; const r = e.getBoundingClientRect(); if ((r.height < 43.5 || r.width < 43.5) && !hits(e)) out.push({ rule: 'touch target under 44px', text: (e.textContent.trim() || e.className), size: [r.width, r.height].map((v) => +v.toFixed(1)) }); }
  return out;
};
const HANDS = [[320, 640], [320, 568], [340, 700], [360, 740], [375, 667], [430, 932], [600, 960], [700, 900], [768, 1024], [1024, 768]];
export async function checkAccess(browser, url) {
  const problems = [], stops = {}; let runs = 0;
  await Promise.all([[1440, 900], [390, 844], [640, 400]].flatMap(([width, height]) => ['no-preference', 'reduce'].map(async (reducedMotion) => {
    const phone = width < 400, context = await browser.newContext({ viewport: { width, height }, reducedMotion, isMobile: phone, hasTouch: phone }), page = await context.newPage(); await go(page, url); await settled(page); await page.evaluate(axe);
    const name = `${width} wide, ${reducedMotion === 'reduce' ? 'reduced motion' : 'motion on'}`, tab = tabs(browser, url, width, height, reducedMotion, name);
    for (const [spot, k] of [['top', 0], ['a quarter', .25], ['middle', .5], ['three quarters', .75], ['end', 1]]) {
      await page.evaluate((k) => scrollTo({ top: k * (document.documentElement.scrollHeight - innerHeight), behavior: 'instant' }), k); await page.waitForTimeout(700);
      const found = await page.evaluate(() => window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] })); runs++;
      for (const v of found.violations) problems.push({ in: name, at: spot, rule: v.id, help: v.help, nodes: v.nodes.slice(0, 3).map((n) => n.target.join(' ')) });
    }
    const own = await page.evaluate((phone) => {
      const out = [], heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map((h) => +h.tagName[1]); if (heads.filter((h) => h === 1).length !== 1) out.push({ rule: 'one h1' }); heads.forEach((h, i) => { if (i && h > heads[i - 1] + 1) out.push({ rule: 'headings out of order', at: i }); });
      for (const e of document.querySelectorAll('body *')) { const own = [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()); if (!own || e.closest('.told,script,style')) continue; const px = parseFloat(getComputedStyle(e).fontSize), least = e.matches('small') || e.closest('code') ? 14 : 17; if (px < least - .01) out.push({ rule: `text under ${least}px`, text: e.textContent.trim().slice(0, 40), px }); }
      return out;
    }, phone); own.concat(await page.evaluate(fingers)).forEach((p) => problems.push({ in: name, ...p }));
    const t = await tab; stops[name] = t.stops; problems.push(...t.problems);
    if (await page.locator('.more').isVisible()) {
      await page.evaluate(() => { scrollTo({ top: 0, behavior: 'instant' }); document.querySelector('.more').click(); }); await page.waitForTimeout(700); const found = await page.evaluate(() => window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'], rules: { 'landmark-one-main': { enabled: false }, 'page-has-heading-one': { enabled: false } } })); runs++;   // the page and its first heading are out of reach on purpose here
      for (const v of found.violations) problems.push({ in: name, at: 'the open menu', rule: v.id, help: v.help, nodes: v.nodes.slice(0, 3).map((n) => n.target.join(' ')) });
      const open = await tabs(browser, url, width, height, reducedMotion, name + ', the open menu', true); stops[name + ', the open menu'] = open.stops; problems.push(...open.problems);
    }
    await context.close();
  })));
  await Promise.all(HANDS.flatMap(([width, height]) => ['no-preference', 'reduce'].map(async (reducedMotion) => {
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion, isMobile: true, hasTouch: true }), page = await context.newPage(); await go(page, url); await settled(page); const name = `${width}x${height} ${await live(page) ? 'moving' : 'still'}`;
    (await page.evaluate(fingers)).forEach((p) => problems.push({ in: name, ...p })); await context.close();
  })));
  return { name: 'Access', pass: !problems.length, axeRuns: runs, tabStops: stops, touchedAt: HANDS.map((s) => s.join('x')), problems };
}
