// The bar at the top. At every width from 320 to 1920 pixels nothing in it overlaps, nothing is cut off, every target is 44 pixels or more, its words stand on one line, its edges are those of the page, there is air between the two eyes of the switch and around the logo, and each word in an eye stands on one plain colour, also in a reader's own font.
// Each thing looks different at rest, pointed at, pressed, reached with the keyboard and when you are there: also without colour, and in high contrast mode on black and on white. The answer starts at once, is over within a quarter of a second, and moves nothing. A finger that rests on a thing selects no words.
// The bar shows the right part all the way down the page and back up. Each link, and each address that someone shares, leads to the moment when the words of that part are whole and still, and Back leads back.
import fs from 'node:fs';
import { SPACING, few, go, guard, hold, live, ownClock, settled } from './browser.mjs';
const PARTS = { open: '', who: 'Which apps', ask: 'How it works', lead: 'How it works', boxes: 'How it works', question: 'How it works', check: 'How it works', stop: 'What you do', first: 'What you do', report: 'What you do', end: 'Get Stampede', start: 'Get Stampede', star: 'Get Stampede' };
const LINKS = { 'Which apps': 'who', 'How it works': 'ask', 'What you do': 'stop', 'Get Stampede': 'start', logo: 'top' }, MARK = /<path[^>]* d="([^"]+)"/.exec(fs.readFileSync(new URL('../src/assets/github/mark-github-24.svg', import.meta.url), 'utf8'))[1];

// Runs in the page: what is in the bar, where the words stand, and which part it shows
export const tools = () => {
  const win = window, flat = (s) => s.replace(/\s+/g, ' ').trim(), seen = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden', box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const letters = (e) => { const a = [1e9, 1e9, -1e9, -1e9]; let lines = 0; for (const w = document.createTreeWalker(e, 4); w.nextNode();) { const p = w.currentNode.parentElement; if (!w.currentNode.data.trim() || !seen(p) || getComputedStyle(p).clipPath === 'inset(50%)') continue; const r = document.createRange(); r.selectNodeContents(w.currentNode); for (const q of r.getClientRects()) { lines++; a[0] = Math.min(a[0], q.left); a[1] = Math.min(a[1], q.top); a[2] = Math.max(a[2], q.right); a[3] = Math.max(a[3], q.bottom); } } return lines ? a : null; };
  const name = (e) => (e.matches('.logo') ? 'logo' : flat(e.matches('.more') ? [...e.querySelectorAll('.says b')].find(seen)?.textContent || '' : e.textContent));
  win.bar = () => {
    const top = document.querySelector('.top'), menu = seen(top.querySelector('.more')), all = (s) => [...top.querySelectorAll(s)].filter((e) => seen(e) && !(menu && e.closest('.links'))), label = all('.switch > span')[0];
    return {
      W: document.documentElement.clientWidth, high: top.getBoundingClientRect().height, menu, narrow: document.documentElement.classList.contains('narrow'), wide: document.documentElement.scrollWidth, page: letters(document.querySelector('#ask h2'))?.[0],
      things: all('.logo,.links a,.more,.switch a,.switch div,.get').map((e) => ({ is: name(e), press: e.tagName !== 'DIV', box: box(e) })), logo: all('.logo picture:not(.lit) img').map(box)[0], star: all('.hub .shape').map(box)[0], cat: all('.cat').map(box)[0], eye: all('.switch .eye').map(box)[0], label: label && letters(label),
      words: all('.links b,.says b,.switch > span,.switch b,.get b').map((e) => ({ is: flat(e.textContent), box: letters(e), px: getComputedStyle(e).fontSize, cut: e === label && (e.scrollHeight > e.clientHeight + 3 || e.scrollWidth > e.clientWidth + 1) })),
    };
  };
  // the part that the bar shows as "you are here": in its look, and for a screen reader
  win.here = () => {
    for (const a of document.getAnimations()) try { a.finish(); } catch { /* one that never ends */ }
    const now = [...document.querySelectorAll('.top [aria-current="true"]')].map((e) => flat(e.textContent)), menu = seen(document.querySelector('.more')), up = (e) => getComputedStyle(e, '::after').transform, on = (e) => ['none', 'matrix(1, 0, 0, 1, 0, 0)'].includes(up(e));
    const eyes = menu ? [...document.querySelectorAll('.spots i')].flatMap((e, i) => (getComputedStyle(e).backgroundImage !== 'none' ? [flat(document.querySelectorAll('.links a')[i].textContent)] : [])) : [...document.querySelectorAll('.links a')].filter(on).map((e) => flat(e.textContent));
    return { now: now.join(' + '), look: [...eyes, ...(on(document.querySelector('.get')) ? ['Get Stampede'] : [])].join(' + ') };
  };
  // the heading of one part, when all of it can be read: every word shows, and nothing covers or cuts it
  const cuts = (n, clip, [x0, y0, x1, y1]) => {
    if (clip === 'none') return false; const m = /^inset\(([^)]+)\)$/.exec(clip), r = n.getBoundingClientRect(); if (!m) return true; const v = m[1].split(' '), px = (i, long) => { const s = v[i] ?? v[i - 2] ?? v[0]; return s.endsWith('%') ? parseFloat(s) / 100 * long : parseFloat(s); };
    return y0 < r.top + px(0, r.height) - 6 || x1 > r.right - px(1, r.width) + 2 || y1 > r.bottom - px(2, r.height) + 6 || x0 < r.left + px(3, r.width) - 2;
  };
  const whole = (e, a) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n); if (+s.opacity < .99 || s.visibility === 'hidden' || (s.maskImage || s.webkitMaskImage || 'none') !== 'none' || cuts(n, s.clipPath, a)) return false; } return true; };
  win.head = (id) => {
    const e = id === 'end' ? document.querySelector('.pupil') : document.getElementById(id === 'top' ? 'open' : id).querySelector('h1,h2'), a = letters(e); if (!a || a[1] < 54 || a[3] > innerHeight + 8 || a[0] < 0 || a[2] > innerWidth) return null;
    for (const w = document.createTreeWalker(e, 4); w.nextNode();) if (w.currentNode.data.trim() && !whole(w.currentNode.parentElement, a)) return null; return a.map((v) => Math.round(v));
  };
  win.heads = () => Object.keys(win.PARTS).filter((id) => id !== 'end' && win.head(id));
};
const equip = async (page) => { await page.evaluate(tools); await page.evaluate((p) => { window.PARTS = p; }, PARTS); };

// ---- every width ----
async function widths(browser, url, say) {
  const context = await browser.newContext({ viewport: { width: 1920, height: 900 }, reducedMotion: 'reduce' }), page = await context.newPage(); await guard(context, url); await go(page, url + 'licences.txt');
  const found = await page.evaluate(async ({ url, tools }) => {
    document.body.innerHTML = ''; const all = [], lanes = 4;
    await Promise.all(Array.from({ length: lanes }, async (_, k) => {
      const f = document.createElement('iframe'); f.style.cssText = `position:absolute;top:0;left:0;height:800px;border:0;width:${320 + k}px`; f.src = url; document.body.append(f); await new Promise((done) => { f.onload = done; });
      const win = f.contentWindow, s = win.document.createElement('script'); s.textContent = `(${tools})()`; win.document.head.append(s); await win.document.fonts.ready; const frame = () => new Promise((done) => win.requestAnimationFrame(done));
      for (let w = 320 + k; w <= 1920; w += lanes) { f.style.width = w + 'px'; await frame(); await frame(); all.push({ at: w, ...win.bar() }); }
    })); return all.sort((a, b) => a.at - b.at);
  }, { url, tools: String(tools) }); await context.close();
  const faults = new Map(), no = (rule, at, more) => { const f = faults.get(rule); if (f) f.widths.push(at); else faults.set(rule, { rule, widths: [at], ...more }); }, gap = (a, b) => b[0] - a[2], meet = (a, b) => Math.min(a[2], b[2]) - Math.max(a[0], b[0]) > .6 && Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > .6;
  for (const { at, W, high, menu, narrow, wide, page: margin, things, words, logo, star, cat, eye, label } of found) {
    const names = things.map((t) => t.is), want = ['logo', ...(menu ? ['Menu'] : ['Which apps', 'How it works', 'What you do', 'GitHub Star']), ...(names.includes('v2') ? ['v1', 'v2'] : []), 'Get Stampede']; if (names.join() !== want.join()) no('something is missing in the bar, or there is too much', at, { found: names });
    if (narrow) no('the links do not fit, and only the script helps', at); if (wide > W) no('the page can be moved sideways', at, { by: wide - W }); if (high !== 60) no('the bar has another height', at, { high });
    things.forEach((t, i) => {
      const [x0, y0, x1, y1] = t.box, next = things[i + 1]; if (x1 - x0 < 43.9 || y1 - y0 < 43.9) no('a target is smaller than 44 pixels', at, { is: t.is, size: [x1 - x0, y1 - y0].map(Math.round) }); if (x0 < -.5 || x1 > W + .5 || y0 < 0 || y1 > 60) no('something in the bar is cut off', at, { is: t.is });
      for (const o of things.slice(i + 1)) if (meet(t.box, o.box)) no('two things in the bar lie over each other', at, { one: t.is, two: o.is }); if (menu && next?.press && t.press && gap(t.box, next.box) < 7.9) no('there is no air between two targets', at, { one: t.is, two: next.is });
    });
    const parts = [{ is: 'the logo', box: logo }, ...words, ...(star ? [{ is: 'the star', box: star }, { is: 'GitHub’s mark', box: cat }] : [])];
    parts.forEach((p, i) => { if (!p.box || p.cut) return no('a word in the bar is cut off', at, { is: p.is }); if (p.box[0] < 0 || p.box[2] > W) no('something in the bar is cut off', at, { is: p.is }); for (const o of parts.slice(i + 1)) if (o.box && meet([p.box[0], p.box[1], p.box[2] + 4, p.box[3]], o.box)) no('two things in the bar lie over each other', at, { one: p.is, two: o.is }); });
    if (label && meet(label, eye)) no('two things in the bar lie over each other', at, { one: 'the name of the switch', two: 'the eye of v1' });
    if (Math.max(...words.map((w) => w.box?.[3] ?? 0)) - Math.min(...words.map((w) => w.box?.[3] ?? 99)) > 1 || new Set(words.map((w) => w.px)).size > 1) no('the words in the bar do not stand on one line, in one size', at, { found: words.map((w) => [w.is, w.box?.[3], w.px]) });
    if (Math.abs(logo[0] - margin) > 2 || Math.abs(W - words.at(-1).box[2] - margin) > 2) no('the bar does not begin and end where the words of the page do', at, { page: margin, left: logo[0], right: W - words.at(-1).box[2] });
    if (!menu) { const row = [logo, ...words.slice(0, 3).map((w) => w.box), cat], gaps = row.slice(1).map((b, i) => gap(row[i], b)); if (Math.max(...gaps) - Math.min(...gaps) > 1.5) no('the gaps between the links are not the same', at, { gaps: gaps.map(Math.round) }); }
  }
  for (const { widths: w, ...f } of faults.values()) say(f.rule, { ...f, from: w[0], to: w.at(-1), widths: w.length }); const first = found.find((f) => !f.menu)?.at; if (found.some((f) => f.menu && f.at > first)) say('the links come and go as the window gets wider'); return { widths: found.length, linksFrom: first };
}

// ---- every look ----
// Two pictures of the bar: on how many pixels is one dark where the other is light? White that only turns amber does not count, because then the shape is the same.
// And which words cannot be seen in a picture? Then there is hardly any dark, or hardly any light, where the word stands
export const apart = (page, pictures, words = []) => page.evaluate(async ([list, words]) => {
  const all = await Promise.all(list.map(async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(b.width, b.height).getContext('2d'); g.drawImage(b, 0, 0); const d = g.getImageData(0, 0, b.width, b.height).data, tone = new Int8Array(d.length / 4); for (let i = 0; i < tone.length; i++) { const v = .299 * d[4 * i] + .587 * d[4 * i + 1] + .114 * d[4 * i + 2]; tone[i] = v < 60 ? -1 : v > 120 ? 1 : 0; } return { W: b.width, tone }; }));
  const share = ({ W, tone }, [x0, y0, x1, y1]) => { let dark = 0, light = 0, n = 0; for (let y = Math.max(0, Math.round(y0)); y < y1 && y * W < tone.length; y++) for (let x = Math.max(0, Math.round(x0)); x < Math.min(W, x1); x++) { n++; if (tone[y * W + x] < 0) dark++; else if (tone[y * W + x]) light++; } return Math.min(dark, light) / n; };
  return { pixels: all.map((a) => all.map((b) => { let n = 0; for (let i = 0; i < a.tone.length; i++) if (a.tone[i] * b.tone[i] < 0) n++; return n; })), gone: all.map((p) => words.filter((w) => share(p, w.box) < .1).map((w) => w.is)) };
}, [pictures, words]);
async function looks(browser, url, say, [width, height, how]) {
  const touch = how === 'touch', at = { size: `${width}x${height}${how ? ', ' + how : ''}` }, context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', hasTouch: touch, isMobile: touch, ...(/contrast/.test(how) ? { forcedColors: 'active', colorScheme: /black/.test(how) ? 'dark' : 'light' } : {}) }), page = await context.newPage(); await guard(context, url); await go(page, url); await settled(page); await equip(page); const cdp = await context.newCDPSession(page); let count = 0;
  // the bar alone, on a plain ground, and a press leads nowhere
  await page.evaluate(() => { for (const e of document.querySelectorAll('main,.foot')) e.style.visibility = 'hidden'; addEventListener('click', (e) => { e.preventDefault(); e.stopImmediatePropagation(); }, true); });
  const rest = await page.evaluate(() => window.bar()), shot = async () => (await page.screenshot({ clip: { x: 0, y: 0, width, height: 90 } })).toString('base64'), plain = await shot(), of = { logo: '.logo', Menu: '.more', 'GitHub Star': '.hub', v1: '.switch a', 'Get Stampede': '.get', 'Which apps': '[href="#who"]', 'How it works': '[href="#ask"]', 'What you do': '[href="#stop"]' };
  const same = async (is, look) => {
    const now = await page.evaluate(() => window.bar()), moved = [...rest.things, ...rest.words].filter((t, i) => { const o = [...now.things, ...now.words][i]; return !o || o.is !== t.is || t.box.some((v, k) => Math.abs(v - o.box[k]) > .5); }); if (moved.length || now.high !== rest.high) say('something in the bar changes its place or its width when a look changes', { ...at, thing: is, look, moved: moved.map((t) => t.is) });
    if (now.cat) { const c = await page.evaluate(() => { const e = document.querySelector('.cat'); return { d: e.querySelector('path').getAttribute('d'), fill: getComputedStyle(e.querySelector('path')).fill, box: (({ width, height }) => [width, height])(e.getBoundingClientRect()), more: [...e.querySelectorAll('*')].length, look: ['stroke', 'filter', 'opacity', 'rotate', 'scale', 'transform'].map((k) => getComputedStyle(e)[k]).join() }; }); if (c.d !== MARK || c.more !== 1 || Math.abs(c.box[0] - c.box[1]) > .1 || c.look !== 'none,none,1,none,none,none') say('GitHub’s mark does not keep its shape', { ...at, look, ...c, d: undefined }); if (!['rgb(255, 255, 255)', 'rgb(10, 10, 10)', 'rgb(0, 0, 0)'].includes(c.fill)) say('GitHub’s mark is not white or black', { ...at, look, fill: c.fill }); }
  };
  for (const t of rest.things.filter((t) => t.press)) {
    const sel = `.top ${of[t.is]}`, pictures = { 'at rest': plain }, x = (t.box[0] + t.box[2]) / 2, y = (t.box[1] + t.box[3]) / 2, look = async (name) => { await page.waitForTimeout(60); pictures[name] = await shot(); count++; await same(t.is, name); };
    if (touch) { await hold(page, cdp, sel, x, y, () => look('pressed')); await page.waitForTimeout(100); const picked = await page.evaluate(() => { const s = String(getSelection()); getSelection().removeAllRanges(); return s; }); if (picked) say('a finger that rests on a thing in the bar selects its words', { ...at, thing: t.is, picked }); }
    else {
      await page.mouse.move(x, y); await look('pointed at'); await page.mouse.down(); await look('pressed'); await page.mouse.up(); await page.mouse.move(5, height - 5); await page.evaluate(() => document.activeElement.blur());
      for (let n = 0; n < 10 && !(await page.evaluate((s) => document.activeElement === document.querySelector(s), sel)); n++) await page.keyboard.press('Tab'); await look('reached with the keyboard'); await page.evaluate(() => { document.activeElement.blur(); getSelection().removeAllRanges(); });
      const id = LINKS[t.is]; if (id && t.is !== 'logo') { await page.evaluate((id) => document.getElementById(id).scrollIntoView({ behavior: 'instant' }), id); await look('you are here'); await page.mouse.move(x, y); await look('you are here, pointed at'); await page.mouse.move(5, height - 5); await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' })); await page.waitForTimeout(60); }
    }
    const names = Object.keys(pictures), { pixels: d, gone } = await apart(page, Object.values(pictures), rest.words); names.forEach((a, i) => { if (gone[i].length) say('a word in the bar cannot be seen', { ...at, thing: t.is, look: a, words: gone[i] }); names.slice(i + 1).forEach((b, j) => { if (d[i][i + 1 + j] < 40) say('two looks of one thing are the same without colour', { ...at, thing: t.is, one: a, two: b, pixels: d[i][i + 1 + j] }); }); });
  }
  if (rest.menu && !touch) { const pictures = [plain]; for (const id of ['who', 'ask', 'stop', 'start']) { await page.evaluate((id) => document.getElementById(id).scrollIntoView({ behavior: 'instant' }), id); await page.waitForTimeout(80); pictures.push(await shot()); await same('the bar', 'at ' + id); } const { pixels: d } = await apart(page, pictures); if (d.some((r, i) => r.some((n, j) => i !== j && n < 12))) say('two parts of the page look the same in the bar', { ...at, pixels: d }); }
  await context.close(); return count;
}
// How long an answer takes, and whether anything moves by itself
async function times(browser, url, say, [width, height]) {
  const context = await browser.newContext({ viewport: { width, height } }), page = await context.newPage(); await guard(context, url); await go(page, url); await settled(page); let slowest = 0;
  for (const over of [null, '.logo', '.links a', '.hub', '.more', '.switch a', '.get']) {
    if (over && !(await page.locator('.top ' + over).first().isVisible().catch(() => false))) continue; if (over) await page.hover('.top ' + over);
    const found = await page.evaluate(() => [...document.querySelectorAll('.top,.top *')].flatMap((e) => [null, '::before', '::after'].map((p) => { const s = getComputedStyle(e, p), n = (v) => v.split(', ').map(parseFloat), late = n(s.transitionDelay), long = n(s.transitionDuration); return { is: (e.getAttribute('class') || e.tagName) + (p || ''), menu: e.matches('.links') && !p, all: Math.max(...long.map((v, i) => v + late[i % late.length])), wait: Math.min(...late), own: s.animationName }; })));
    for (const f of found) { if (!f.menu) slowest = Math.max(slowest, f.all); if (f.all > (f.menu ? .3 : .25) + 1e-6) say('an answer takes too long', { size: width, over, is: f.is, seconds: f.all }); if (f.wait > .05 && !f.menu) say('an answer does not start at once', { size: width, over, is: f.is, after: f.wait }); if (f.own !== 'none') say('something in the bar moves by itself', { size: width, is: f.is }); }
  }
  await context.close(); return slowest;
}

// ---- you are here ----
async function here(browser, url, say, [width, height, reducedMotion]) {
  const phone = width < 700, context = await browser.newContext({ viewport: { width, height }, reducedMotion, isMobile: phone, hasTouch: phone }), page = await context.newPage(); await guard(context, url); await ownClock(page); await go(page, url); await settled(page); await equip(page); const moving = await live(page), at = { size: `${width}x${height} ${moving ? 'moving' : 'still'}` }; let places = 0;
  for (const way of ['down', 'up']) {
    const seen = []; for (let k = 0; k <= 84; k++) {
      const f = await page.evaluate(async (k) => {
        const long = document.documentElement.scrollHeight - innerHeight; scrollTo({ top: k * long, behavior: 'instant' }); await window.tick(50, 14); const mid = innerHeight * .4, live = document.documentElement.classList.contains('live');
        const across = Object.keys(window.PARTS).filter((id) => { const r = document.getElementById(id).getBoundingClientRect(); return r.top <= mid && r.bottom > mid; }), heads = window.heads(); return { ...window.here(), part: live ? (heads.length === 1 ? heads[0] : null) : across.at(-1) };
      }, way === 'down' ? k / 84 : 1 - k / 84);
      if (f.now !== f.look) say('the bar looks as if you are at another part than it says', { ...at, way, says: f.now, looks: f.look }); if (f.part) { places++; if (f.now !== PARTS[f.part]) say('the bar shows the wrong part', { ...at, way, part: f.part, shows: f.now }); } if (seen.at(-1) !== f.now) seen.push(f.now);
    }
    const want = ['', 'Which apps', 'How it works', 'What you do', 'Get Stampede']; if (way === 'up') want.reverse(); if (seen.join('>') !== want.join('>')) say('the bar does not show one part after the other', { ...at, way, shows: seen });
  }
  await context.close(); return places;
}

// ---- the links, Back and Forward, and shared addresses ----
async function jumps(browser, url, say, [width, height, kind]) {
  const phone = width < 700, script = kind !== 'no JavaScript', at = { size: `${width}x${height} ${kind}` }, options = { viewport: { width, height }, reducedMotion: kind === 'still' ? 'reduce' : 'no-preference', isMobile: phone, hasTouch: phone, javaScriptEnabled: script };
  const context = await browser.newContext(options), page = await context.newPage(); await guard(context, url); const ready = async (p) => { if (script) await settled(p); else await p.waitForLoadState('networkidle'); await equip(p); await p.waitForTimeout(script ? 900 : 300); }; await go(page, url); await ready(page); if (script && (await live(page)) !== (kind === 'moving')) say('not the version that this check wants', at);
  // where the page is once it stands still. A busy computer needs a little longer for that
  const spot = async (p, id) => { const one = () => p.evaluate((id) => ({ y: Math.round(scrollY), hash: location.hash, head: id && window.head(id) }), id); let a = await one(), b; for (let n = 0; n < 12; n++) { await p.waitForTimeout(300); b = await one(); if (JSON.stringify(a) === JSON.stringify(b) && (!id || b.head)) return { ...b, still: true }; a = b; } return { ...b, still: JSON.stringify(await one()) === JSON.stringify(b) }; }, near = (a, b) => Math.abs(a.y - b.y) <= 2 && a.hash === b.hash; let pressed = 0;
  let was = await spot(page), i = 0; const names = ['What you do', 'Which apps', 'Get Stampede', 'How it works', 'logo'];   // there and back, not in the order of the page
  for (const is of names) {
    const id = LINKS[is], sel = is === 'logo' ? '.logo' : is === 'Get Stampede' ? '.top .get' : `.links [href="#${id}"]`, more = { ...at, link: is }; if (sel.startsWith('.links') && await page.locator('.more').isVisible()) { await (phone ? page.tap('.more') : page.click('.more')); await page.waitForTimeout(450); }
    if (script) await page.evaluate(() => { window.film = []; const end = performance.now() + 1200, step = () => { window.film.push([Math.round(scrollY), window.heads().join()]); if (performance.now() < end) requestAnimationFrame(step); }; step(); });
    await (phone ? page.tap(sel) : page.click(sel)); pressed++; await page.waitForTimeout(1300); if (!phone) await page.mouse.move(5, height - 5); const now = await spot(page, id);
    if (now.hash !== '#' + id) say('the address does not change with the press', { ...more, address: now.hash }); if (!now.head) say('the words of that part are not whole', { ...more, y: now.y }); if (!now.still) say('the page still moves after the press', more);
    if (script) { const film = await page.evaluate(() => window.film), stops = [...new Set(film.map((f) => f[0]))], between = [...new Set(film.map((f) => f[1]).filter(Boolean))]; if (stops.length > 2 || between.length > 2) say('on the way the page races through other parts', { ...more, places: stops.length, seen: between }); }
    const tab = await context.newPage(); await go(tab, url + '#' + id); await ready(tab); const shared = await spot(tab, id); await tab.close(); if (!near(shared, now) || !shared.head) say('the shared address leads to another moment than the link', { ...more, shared, link: now });
    await page.bringToFront(); await page.goBack(); await page.waitForTimeout(700); const back = await spot(page); if (!near(back, was)) say('Back does not lead back', { ...more, from: was, to: back }); await page.goForward(); await page.waitForTimeout(700); const again = await spot(page, id); if (!near(again, now) || !again.head) say('Forward does not lead there again', { ...more, there: now, now: again });
    was = now; i++;
  }
  // every part can be shared, not only those in the bar
  const others = Object.keys(PARTS).filter((p) => p !== 'open'); if (script) await Promise.all([0, 1, 2].map(async (k) => { for (const id of others.filter((_, i) => i % 3 === k)) { const own = await browser.newContext(options), p = await own.newPage(); await guard(own, url); await go(p, url + '#' + id); await ready(p); const s = await spot(p, id), h = await p.evaluate(() => window.here()); if (!s.head || !s.still) say('a shared address does not lead to the words of its part', { ...at, address: '#' + id, y: s.y }); if (h.now !== PARTS[id] || h.look !== h.now) say('the bar shows the wrong part', { ...at, address: '#' + id, shows: h }); await own.close(); } }));
  await context.close(); return pressed;
}

// Air, measured on the picture: how many columns between two things show nothing but the black of the bar. Between the two eyes, and while the menu is open also beside the white stripe that comes up behind its button
const AIR = [320, 340, 359, 360, 375, 389, 390, 414, 480, 599, 600, 768, 1024, 1064, 1280, 1440, 1920];
async function air(browser, url, say) {
  const context = await browser.newContext({ viewport: { width: 320, height: 500 }, deviceScaleFactor: 4, reducedMotion: 'reduce' }), page = await context.newPage(), all = []; await guard(context, url); await go(page, url); await settled(page);
  const look = async (rule, width, clip) => {
    if (!clip) return; const [x, y, end, low] = clip, picture = (await page.screenshot({ clip: { x, y, width: end - x, height: low - y } })).toString('base64');
    const free = await page.evaluate(async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(b.width, b.height).getContext('2d'); g.drawImage(b, 0, 0); const d = g.getImageData(0, 0, b.width, b.height).data; let most = 0, run = 0; for (let x = 0; x < b.width; x++) { let empty = true; for (let y = 0; y < b.height && empty; y++) empty = d[4 * (y * b.width + x)] < 40; run = empty ? run + 1 : 0; most = Math.max(most, run); } return most / 4; }, picture);
    all.push(free); if (free < 2.5) say(rule, { width, air: free });
  };
  for (const width of AIR) {
    await page.setViewportSize({ width, height: 500 }); await page.waitForTimeout(100);
    const at = await page.evaluate(() => { const box = (e) => e.getBoundingClientRect(), seen = (e) => e.getClientRects().length > 0, all = (sel) => [...document.querySelectorAll(sel)].filter(seen).map(box), [a, b] = all('.switch b'), [logo] = all('.logo picture:not(.lit) img'), [word] = all('.says b + b'), [label] = all('.switch i'); return { eyes: a && [a.right, 0, b.left, 56], logo: word && [logo.right, logo.top, word.left, logo.bottom], label: word && label && [word.right, label.top + 4, label.left, label.bottom - 4] }; });
    await look('the two eyes of the switch touch, or nearly', width, at.eyes); if (!at.logo) continue;
    await page.click('.more'); await page.waitForTimeout(250); await look('with the menu open, the white stripe touches the logo', width, at.logo); await look('with the menu open, the white stripe touches the name of the switch', width, at.label); await page.click('.more'); await page.waitForTimeout(150);
  }
  // each word in an eye stands on one plain colour, also in a reader's own font: black on the lid, or white in the pupil. What is behind it: the same picture without its letters
  await page.addStyleTag({ content: SPACING + '*{font-family:Verdana,sans-serif!important}.switch b{color:transparent!important}' });
  for (const width of [320, 360, 390, 768, 1440]) { await page.setViewportSize({ width, height: 500 }); await page.mouse.move(2, 400); await page.waitForTimeout(150);
    for (const side of ['v1', 'v2', 'v1, pointed at']) { const word = page.locator(side === 'v2' ? '.switch div b' : '.switch a b'); if (!(await word.count())) continue; if (/pointed/.test(side)) { await page.hover('.switch a'); await page.waitForTimeout(250); }
      const clip = await word.evaluate((b) => { const r = document.createRange(); r.selectNodeContents(b); const q = r.getBoundingClientRect(), s = getComputedStyle(b), em = parseFloat(s.fontSize); return { x: q.left, y: (q.top + q.bottom) / 2 - .34 * em, width: q.width - parseFloat(s.letterSpacing), height: .68 * em }; }), picture = (await page.screenshot({ clip })).toString('base64');
      const other = await page.evaluate(async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(b.width, b.height).getContext('2d'); g.drawImage(b, 0, 0); const d = g.getImageData(0, 0, b.width, b.height).data, m = 4 * ((b.height >> 1) * b.width + (b.width >> 1)); let n = 0; for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - d[m]) + Math.abs(d[i + 1] - d[m + 1]) + Math.abs(d[i + 2] - d[m + 2]) > 60) n++; return 4 * n / d.length; }, picture);
      if (other > .004) say("a word in the switch sticks out of its eye in a reader's own font", { width, side, part: +other.toFixed(3) }); } }
  await context.close(); return Math.min(...all) + ' px';
}

const LOOKS = [[1440, 900], [390, 844], [320, 640], [390, 844, 'touch'], ...['high contrast, black', 'high contrast, white'].flatMap((k) => [[1440, 900, k], [390, 844, k]])], HERE = [[1440, 900, 'no-preference'], [390, 844, 'no-preference'], [1440, 900, 'reduce'], [390, 844, 'reduce'], [844, 390, 'reduce']], JUMPS = [[1440, 900, 'moving'], [390, 844, 'moving'], [1440, 900, 'still'], [390, 844, 'still'], [640, 400, 'still'], [1440, 900, 'no JavaScript'], [390, 844, 'no JavaScript']];
export async function checkBar(browser, url, dist, { only } = {}) {
  const problems = [], say = (rule, more) => problems.push({ rule, ...more }), on = (name) => !only || only.test(name), out = {};
  const sum = (l) => l.reduce((a, b) => a + (b || 0), 0), got = { looks: [], times: [], here: [], jumps: [] }, jobs = []; if (on('widths')) jobs.push(['widths', async () => Object.assign(out, await widths(browser, url, say))]); if (on('air')) jobs.push(['air', async () => { out.leastAir = await air(browser, url, say); }]);
  for (const [kind, list, check] of [['jumps', JUMPS, jumps], ['here', HERE, here], ['looks', LOOKS, looks], ['times', [[1440, 900], [390, 844]], times]]) for (const s of list) if (on(`${kind} ${s.join(' ')}`)) jobs.push([`${kind} ${s.join(' ')}`, async () => got[kind].push(await check(browser, url, say, s))]);
  await few(jobs.map(([of, job]) => () => job().catch((e) => say('this part of the check could not go on', { of, why: String(e.message || e).split('\n')[0] }))), 5);   // what was found before still counts
  Object.assign(out, { looks: sum(got.looks), placesLookedAt: sum(got.here), jumps: sum(got.jumps), slowestAnswer: Math.max(0, ...got.times) + ' s' });
  return { name: 'The bar', pass: !problems.length, ...out, problems };
}
