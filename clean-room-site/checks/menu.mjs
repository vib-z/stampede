// The menu of the bar, at the widths where the links do not fit. One press opens it, within 0.3 seconds, with everything that the bar has no room for. It closes with the same button, with Escape and when the reader picks something:
// with a finger, a mouse and the keyboard, moving, still and without JavaScript. Pressed again half way, it turns round at once. While it is open the page behind it does not scroll, and neither the keyboard nor a screen reader gets there.
// After closing, the keyboard is on the button again. Each stripe looks different at rest, pointed at, pressed, reached with the keyboard and when you are there, also without colour. It fits on a small phone and on one held sideways, with the reader's own font and spacing and in high contrast mode. When the window gets wide while it is open, nothing is left hanging.
import { SPACING, few, go, guard, hold, settled } from './browser.mjs';
import { apart, tools } from './bar.mjs';
const ALL = ['Which apps', 'How it works', 'What you do', 'GitHub Star'], PICKS = [...ALL, 'Get Stampede', 'logo'], SEL = { 'Which apps': '.links [href="#who"]', 'How it works': '.links [href="#ask"]', 'What you do': '.links [href="#stop"]', 'GitHub Star': '.hub', 'Get Stampede': '.top .get', logo: '.logo' };
const WAYS = [[390, 844, 'moving', 'finger'], [390, 844, 'still', 'finger'], [390, 844, 'no JavaScript', 'finger'], [320, 640, 'moving', 'keyboard'], [320, 640, 'no JavaScript', 'keyboard'], [640, 400, 'still', 'mouse'], [1000, 760, 'moving', 'mouse'], [1000, 760, 'no JavaScript', 'mouse'], [1000, 760, 'still', 'keyboard']];

// Runs in the page: is the menu open, and what does the reader see of it?
const look = () => {
  const flat = (s) => s.replace(/\s+/g, ' ').trim(), seen = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden', H = innerHeight, W = document.documentElement.clientWidth, list = document.querySelector('.links'), a = document.activeElement;
  const stripes = [...list.querySelectorAll('a')].filter(seen).map((e) => { const r = e.getBoundingClientRect(); return { is: flat(e.textContent), top: r.top, bottom: r.bottom, still: ['none', 'matrix(1, 0, 0, 1, 0, 0)'].includes(getComputedStyle(e).transform) }; }), word = [...document.querySelectorAll('.says b')].find(seen);
  return { open: stripes.length > 0, stripes, says: word ? flat(word.textContent) : '', page: [...document.querySelectorAll('main h1,main h2,.foot')].filter(seen).length, y: Math.round(scrollY), hash: location.hash, on: a === document.body || !a ? '' : a.matches('.more') ? 'the button' : a.closest('.top') ? 'the bar: ' + (a.matches('.logo') ? 'logo' : flat(a.textContent)) : 'the page: ' + (a.id || a.className || a.tagName), left: document.documentElement.classList.contains('open') || !!document.querySelector('#menu').matches(':popover-open'), W, H };
};
// Everything in the bar that is on the move has come to its end. How long that takes is looked at further down
const calm = async (page) => { for (let n = 0; n < 60 && await page.evaluate(() => document.querySelector('.top').getAnimations({ subtree: true }).some((a) => ['running', 'pending'].includes(a.playState))); n++) await page.waitForTimeout(40); };
async function open(browser, url, [width, height, kind, hand], more = {}) {
  const touch = hand === 'finger', script = kind !== 'no JavaScript', context = await browser.newContext({ viewport: { width, height }, hasTouch: touch, isMobile: touch, reducedMotion: kind === 'still' ? 'reduce' : 'no-preference', javaScriptEnabled: script, ...more }), page = await context.newPage(); context.setDefaultTimeout(20000); await guard(context, url); await go(page, url); if (script) await settled(page); else await page.waitForLoadState('networkidle'); await page.waitForTimeout(400);
  const press = async (sel, key = sel === '.more' ? 'Space' : 'Enter') => { if (hand === 'finger') await page.tap(sel); else if (hand === 'mouse') await page.click(sel, { delay: 40 }); else { let n = 0; while (n++ < 45 && !(await page.evaluate((s) => document.activeElement === document.querySelector(s), sel))) await page.keyboard.press('Tab'); if (n > 45) throw new Error(`the Tab key does not reach ${sel}`); await page.keyboard.press(key); } };
  return { context, page, script, touch, press, at: { size: `${width}x${height} ${kind}, ${hand}` }, now: (wait = 320) => page.waitForTimeout(wait).then(() => calm(page)).then(() => page.evaluate(look)) };
}

// ---- all ways to open and to close it ----
async function ways(browser, url, say, how) {
  const { context, page, script, press, at, now } = await open(browser, url, how); let n = 0;
  // Without JavaScript a key press on a link moves the reader into the page, but the browser's empty box stays open behind it until Escape. So there only what shows counts, and not after a pick that leads to a new tab
  const quiet = !script && how[3] === 'keyboard';
  const shut = (s, by) => { if (s.open || (s.left && !quiet)) say('the menu does not close', { ...at, by }); if (!s.page) say('after closing, the page is not there again', { ...at, by }); if (s.says !== 'Menu') say('the button does not say what it is', { ...at, by, says: s.says }); }, back = (s, by) => { if (s.on !== 'the button') say('after closing, the keyboard is not on the button', { ...at, by, on: s.on || 'nothing' }); };
  const opens = async (by) => { await press('.more'); const s = await now(); n++; if (!s.open || !s.left) say('one press does not open the menu', { ...at, by }); if (s.open && s.stripes.map((t) => t.is).join() !== ALL.join()) say('something is missing in the menu', { ...at, found: s.stripes.map((t) => t.is) }); if (s.stripes.some((t) => !t.still)) say('the menu does not open all the way', at); if (s.open && s.says !== 'Close') say('the button does not say what it is', { ...at, says: s.says }); if (s.page) say('the page behind the menu still shows', at); return s; };
  await opens('the button'); await press('.more'); let s = await now(); shut(s, 'the button'); back(s, 'the button');
  await opens('the button'); await page.keyboard.press('Escape'); s = await now(); shut(s, 'Escape'); back(s, 'Escape');
  for (const is of PICKS) {
    await opens('the button'); const tab = is === 'GitHub Star' ? context.waitForEvent('page', { timeout: 20000 }).catch(() => null) : null; await press(SEL[is]); if (tab) { const t = await tab; if (!t) say('GitHub does not open from the menu', at); else await t.close(); await page.bringToFront(); } s = await now(); n++; if (quiet) await page.keyboard.press('Escape'); if (quiet && is === 'GitHub Star') continue; shut(s, is);
    const want = { 'Which apps': '#who', 'How it works': '#ask', 'What you do': '#stop', 'Get Stampede': '#start', logo: '#top' }[is]; if (want && s.hash !== want) say('a pick in the menu leads nowhere', { ...at, by: is, address: s.hash }); if (script && ALL.includes(is)) back(s, is);
  }
  await context.close(); return n;
}
// ---- from the menu down to the foot of the page, with the Tab key only ----
// Without JavaScript a pick with a key does not close the browser's empty box. Nothing of that may show further down, and the reader has to reach both links in the foot, and see them there. For less motion too, because then the page behind the menu goes away without a delay
async function walk(browser, url, say, how, less) {
  const { context, page, press, at, now } = await open(browser, url, [...how, 'keyboard'], less && { reducedMotion: 'reduce' }), got = [], want = await page.evaluate(() => [...document.querySelectorAll('.foot a')].map((a) => a.textContent)); if (less) at.motion = 'less'; if (!want.length) say('there is no link in the foot', at);
  await press('.more', 'Enter'); if (!(await now()).open) say('one press does not open the menu', at); await press(SEL['Which apps']);
  for (let key = 0; key < 20 && got.length < want.length; key++) {
    if (key) await page.keyboard.press('Tab'); const s = await now(); if (s.open || !s.page) { say('the menu comes back while the keyboard goes down the page', { ...at, key, on: s.on || 'nothing' }); break; }   // now() waits until the menu has finished moving
    const link = await page.evaluate(() => { const a = document.activeElement, [r] = a.getClientRects(); return a.closest('.foot') && { is: a.textContent, seen: r.top >= 60 && r.bottom <= innerHeight && a.contains(document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2)) }; });
    if (link) { got.push(link.is); if (!link.seen) say('the keyboard is on a link in the foot, but the reader cannot see it', { ...at, link: link.is }); }
  }
  for (const link of want) if (!got.includes(link)) say('the keyboard does not reach a link in the foot', { ...at, link }); await context.close(); return got.length;
}
// ---- every look of a stripe ----
async function looks(browser, url, say, how, reader = 'as it is') {
  const { context, page, touch, at } = await open(browser, url, how, READERS[reader]), cdp = await context.newCDPSession(page), [width, height] = how; at.reader = reader; let count = 0;
  await page.evaluate(() => addEventListener('click', (e) => { if (e.target.closest('.links a')) { e.preventDefault(); e.stopImmediatePropagation(); } }, true));   // a press leads nowhere
  const shut = () => page.evaluate(() => { if (document.querySelector('#menu').matches(':popover-open')) document.querySelector('.more').click(); }), start = async (id) => { await shut(); await page.waitForTimeout(150); await page.evaluate((id) => (id ? document.getElementById(id).scrollIntoView({ behavior: 'instant' }) : scrollTo({ top: 0, behavior: 'instant' })), id); await page.waitForTimeout(80); if (!touch) await page.mouse.move(1, 1); await page.evaluate(() => { document.activeElement.blur(); document.querySelector('.more').click(); }); await page.waitForTimeout(200); await calm(page); };
  const places = () => page.evaluate(() => [...document.querySelectorAll('.links a > b, .links a')].map((e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }));
  for (const is of ALL) {
    await start(); const rest = await places(), pictures = {}, look = async (name) => { await page.waitForTimeout(60); await calm(page); pictures[name] = (await page.screenshot({ clip: { x: 0, y: 60, width, height: height - 60 } })).toString('base64'); count++; if ((await places()).some((b, i) => b.some((v, k) => Math.abs(v - rest[i][k]) > .5))) say('something in the menu changes its place or its size when a look changes', { ...at, stripe: is, look: name }); }; await look('at rest');
    const words = await page.evaluate(() => [...document.querySelectorAll('.links b')].map((e) => { const r = e.getBoundingClientRect(); return { is: e.textContent, box: [r.left, r.top - 60, r.right, r.bottom - 60] }; })), [x, y] = await page.evaluate((s) => { const r = document.querySelector(s + ' > b').getBoundingClientRect(); return [(r.left + r.right) / 2, (r.top + r.bottom) / 2]; }, SEL[is]);
    if (touch) await hold(page, cdp, SEL[is], x, y, () => look('pressed'));
    else { await page.mouse.move(x, y); await look('pointed at'); await page.mouse.down(); await look('pressed'); await page.mouse.up(); }
    await start(); await page.focus('.more'); for (let n = 0; n < 8 && !(await page.evaluate((s) => document.activeElement === document.querySelector(s), SEL[is])); n++) await page.keyboard.press('Tab'); await look('reached with the keyboard');
    const id = /#(\w+)/.exec(SEL[is])?.[1]; if (id) { await start(id); await look('you are here'); if (!touch) { await page.mouse.move(x, y); await look('you are here, pointed at'); } }
    const names = Object.keys(pictures), { pixels, gone } = await apart(page, Object.values(pictures), words); names.forEach((a, i) => { if (gone[i].length) say('a word in the menu cannot be seen', { ...at, stripe: is, look: a, words: gone[i] }); names.slice(i + 1).forEach((b, j) => { const same = a === 'you are here' && b === 'you are here, pointed at'; if (!same && pixels[i][i + 1 + j] < 60) say('two looks of a stripe are the same without colour', { ...at, stripe: is, one: a, two: b, pixels: pixels[i][i + 1 + j] }); }); });
  }
  await context.close(); return count;
}
// ---- the page behind it ----
async function behind(browser, url, say, how) {
  const { context, page, press, touch, at, now } = await open(browser, url, how), cdp = await context.newCDPSession(page), [width, height] = how; await cdp.send('Accessibility.enable');
  const hears = async () => { const { nodes } = await cdp.send('Accessibility.getFullAXTree'), all = nodes.filter((n) => !n.ignored && n.role?.value !== 'none').map((n) => ({ role: n.role.value, name: n.name?.value || '', open: n.properties?.find((p) => p.name === 'expanded')?.value.value })); return { heads: all.filter((n) => n.role === 'heading').map((n) => n.name), links: all.filter((n) => n.role === 'link').map((n) => n.name), button: all.find((n) => n.role === 'button' && /^(Menu|Close)$/.test(n.name)) }; };
  // a page that is a little way down, so that it can go up and down
  await page.evaluate(() => scrollTo({ top: 500, behavior: 'instant' })); const before = await hears(); if (!before.heads.length || before.button?.open !== false) say('a screen reader does not hear that there is a menu, and that it is shut', { ...at, hears: before.button }); if (before.links.some((l) => ALL.slice(0, 3).includes(l))) say('a screen reader hears the links of a menu that is shut', { ...at, links: before.links });
  await press('.more'); const y = (await now()).y, stays = async (by) => { const s = await now(250); if (s.y !== y) say('the page behind the menu scrolls', { ...at, by, from: y, to: s.y }); };
  const inside = await hears(); if (inside.heads.length || inside.links.some((l) => /Stompy|Skip|Herdr|MIT/.test(l))) say('a screen reader gets to the page behind the menu', { ...at, hears: [...inside.heads, ...inside.links].slice(0, 4) }); if (inside.button?.open !== true || ALL.some((a) => !inside.links.some((l) => l.includes(a) || (a === 'GitHub Star' && /GitHub/.test(l))))) say('a screen reader does not hear that the menu is open, or what is in it', { ...at, button: inside.button, links: inside.links });
  if (touch) for (const [by, yDistance] of [['a finger, up', -260], ['a finger, down', 200]]) { await cdp.send('Input.synthesizeScrollGesture', { x: width / 2, y: height / 2, yDistance, speed: 1600, gestureSourceType: 'touch' }); await stays(by); if (!(await page.evaluate(look)).open) say('the menu closes when a finger only slides over it', { ...at, by }); }
  if (touch) { await cdp.send('Input.synthesizeScrollGesture', { x: width * .5, y: 30, yDistance: -25, speed: 800, gestureSourceType: 'touch' }); await stays('a finger on the bar'); }
  if (!touch) { await page.mouse.move(width / 2, height / 2); await page.mouse.wheel(0, 700); await stays('the wheel'); await page.mouse.move(width / 2, 30); await page.mouse.wheel(0, 700); await stays('the wheel over the bar'); }
  const reached = []; for (const key of [...Array(9).fill('Tab'), ...Array(9).fill('Shift+Tab')]) { await page.keyboard.press(key); reached.push((await page.evaluate(look)).on); } const out = reached.find((r) => r.startsWith('the page')); if (out) say('the keyboard gets to the page behind the menu', { ...at, on: out }); for (const a of ALL) if (!reached.includes('the bar: ' + a)) say('the keyboard does not reach a link in the menu', { ...at, link: a });
  await page.focus('.more'); for (const key of ['PageDown', 'End', 'ArrowDown', 'Home']) { await page.keyboard.press(key); await stays('the key ' + key); }
  await page.keyboard.press('Escape'); const after = await now(); if (after.open || after.y !== y) say('after closing, the page is not where it was', { ...at, from: y, to: after.y }); await page.mouse.move(width / 2, height / 2); if (touch) await cdp.send('Input.synthesizeScrollGesture', { x: width / 2, y: height / 2, yDistance: -200, speed: 1600, gestureSourceType: 'touch' }); else await page.mouse.wheel(0, 300); if ((await now()).y === y) say('after closing, the page does not scroll', at);
  await context.close(); return 1;
}
// ---- how fast, and pressed again half way ----
async function half(browser, url, say, how) {
  const { context, page, at } = await open(browser, url, how);
  const film = (gap) => page.evaluate(async (gap) => {   // --out goes from 0, shut, to 1, open
    const b = document.querySelector('.more'), l = document.querySelector('.links'), out = () => +getComputedStyle(l).getPropertyValue('--out'), wait = (ms) => new Promise((done) => setTimeout(done, ms)), seen = []; let on = true; const t0 = performance.now(); (function step() { seen.push([performance.now() - t0, out()]); if (on) requestAnimationFrame(step); })();
    b.click(); if (gap) { await wait(gap); const at = out(), t = performance.now() - t0; b.click(); await wait(520); on = false; return { at, t, after: seen.filter((s) => s[0] > t).map((s) => +s[1].toFixed(3)), end: out() }; }
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))); const long = Math.max(0, ...l.getAnimations({ subtree: true }).map((a) => a.effect.getComputedTiming().endTime)); await wait(450); on = false; return { long, start: seen[0][1], ms: (seen.find((s) => s[1] === 1) || [9999])[0], between: seen.filter((s) => s[1] > 0 && s[1] < 1).length, end: out() };
  }, gap);
  const whole = await film(0); if (whole.end !== 1 || whole.long > 300) say('the menu needs more than 0.3 seconds to open', { ...at, ms: whole.long }); const closing = await film(0); if (closing.end !== 0 || closing.long > 300) say('the menu needs more than 0.3 seconds to close', { ...at, ms: closing.long });
  for (const [way, up] of [['while it opens', true], ['while it closes', false]]) {
    let f, fine = false, s; for (let n = 0; n < 6 && !fine; n++) {   // a busy computer can be too late for half way, but it cannot make a page better than it is
    if (!up) await film(0); f = await film(110); const turned = f.after.slice(3).every((v, i, l) => !i || (up ? v <= l[i - 1] + .002 : v >= l[i - 1] - .002)), far = up ? Math.max(...f.after) - f.at : f.at - Math.min(...f.after); f.ok = f.at > .02 && f.at < .98 && f.end === (up ? 0 : 1) && turned && far <= .35; s = await page.evaluate(look); fine = f.ok && s.open === !up && s.left === !up; if (s.open) { await page.evaluate(() => document.querySelector('.more').click()); await page.waitForTimeout(450); }
    }
    if (!f.ok) say('pressed again half way, the menu does not turn round at once', { ...at, when: way, at: +f.at.toFixed(2), then: f.after.slice(0, 12), end: f.end }); else if (!fine) say('pressed again half way, the menu does not end where it should', { ...at, when: way });
  }
  await context.close(); return whole.long;
}
// ---- the window gets wide while it is open ----
async function wider(browser, url, say, kind) {
  const { context, page, script, at, now } = await open(browser, url, [1000, 760, kind, 'mouse']); await page.focus('.more'); await page.keyboard.press('Enter'); if (!(await now()).open) say('one press does not open the menu', at);
  await page.setViewportSize({ width: 1440, height: 900 }); const s = await now(700); await page.evaluate(tools); const bar = await page.evaluate(() => window.bar()), y = s.y; await page.mouse.move(700, 600); await page.mouse.wheel(0, 400); const moved = (await now()).y !== y, high = await page.evaluate(() => document.querySelector('.links').getBoundingClientRect().height);
  if ((script && s.left) || !s.page || !moved || bar.menu || high > 60 || !ALL.every((a) => bar.things.some((t) => t.is === a)) || bar.things.some((t) => t.box[3] > 60)) say('when the window gets wide, something of the menu is left hanging', { ...at, still: s.left, page: s.page, scrolls: moved, high }); if (script && !s.on.startsWith('the bar')) say('when the window gets wide, the keyboard loses its place', { ...at, on: s.on || 'nothing' });
  await page.setViewportSize({ width: 1000, height: 760 }); if (script && (await now(700)).open) say('when the window gets narrow again, the menu is open by itself', at); await context.close(); return 1;
}
// ---- small windows, the reader's own font and spacing, high contrast ----
const FONT = '*{font-family:Verdana,sans-serif!important}', FITS = [[320, 640], [320, 480], [390, 844], [430, 932], [568, 320], [640, 400], [844, 390], [768, 1024], [1000, 700]], READERS = { 'as it is': {}, 'own spacing': { css: SPACING }, 'own font': { css: FONT }, 'own font and spacing': { css: SPACING + FONT }, 'high contrast, black': { forcedColors: 'active', colorScheme: 'dark' }, 'high contrast, white': { forcedColors: 'active', colorScheme: 'light' } };
async function fits(browser, url, say, [width, height], reader) {
  const { css, ...more } = READERS[reader], { context, page, press, at } = await open(browser, url, [width, height, 'still', 'finger'], more); at.reader = reader; if (css) { await page.addStyleTag({ content: css }); await page.waitForFunction(() => document.documentElement.classList.contains('roomy'), null, { timeout: 5000 }).catch(() => {}); await page.waitForTimeout(300); }
  await press('.more'); await page.waitForTimeout(350);
  const found = await page.evaluate(async () => {
    const list = document.querySelector('.links'), W = document.documentElement.clientWidth, out = [], box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }, all = [], flat = (s) => s.replace(/\s+/g, ' ').trim(); if (list.scrollWidth > list.clientWidth + 1 || document.documentElement.scrollWidth > W) out.push(['the menu can be moved sideways']);
    for (const a of list.querySelectorAll('a')) {
      a.scrollIntoView({ block: 'nearest', behavior: 'instant' }); await new Promise((done) => requestAnimationFrame(done)); const b = a.querySelector('b'), pic = a.querySelector('.eye,.shape'), r = document.createRange(); r.selectNodeContents(b); const px = parseFloat(getComputedStyle(b).fontSize), lines = [...r.getClientRects()].filter((q) => q.width > 1).map((q) => { const cut = Math.max(0, (q.height - px * .9) / 2); return [q.left, q.top + cut, q.right, q.bottom - cut]; }), p = pic.getBoundingClientRect(), eye = [p.left, p.top, p.right, p.bottom], is = flat(b.textContent), y = list.scrollTop;
      for (const l of lines) { if (l[0] < 0 || l[2] > W || l[1] < 58 || l[3] > innerHeight + 1) out.push(['a word in the menu is cut off', is, l.map(Math.round)]); if (Math.min(l[2], eye[2]) - Math.max(l[0], eye[0]) > 1 && Math.min(l[3], eye[3]) - Math.max(l[1], eye[1]) > 1) out.push(['a word in the menu lies over its eye', is]); const mid = document.elementFromPoint((l[0] + l[2]) / 2, (l[1] + l[3]) / 2); if (!a.contains(mid)) out.push(['a finger on a word in the menu hits something else', is, mid?.className]); }
      if (eye[0] < 0 || eye[2] > W + 1 || eye[1] < 58 || eye[3] > innerHeight + 2) out.push(['an eye or the star in the menu is cut off', is, eye.map(Math.round)]); if (px < 27) out.push(['the words in the menu are small', is, px]); let high = 0; const x = (lines[0][0] + lines[0][2]) / 2; for (let v = 61; v < innerHeight; v++) if (a.contains(document.elementFromPoint(x, v))) high++; if (high < 44) out.push(['a stripe of the menu is lower than 44 pixels', is, high]);
      for (const l of lines) all.push({ is, box: [l[0], l[1] + y, l[2], l[3] + y] });
    }
    all.forEach((a, i) => all.slice(i + 1).forEach((b) => { if (a.is !== b.is && Math.min(a.box[2], b.box[2]) - Math.max(a.box[0], b.box[0]) > 1 && Math.min(a.box[3], b.box[3]) - Math.max(a.box[1], b.box[1]) > 1) out.push(['two words in the menu lie over each other', a.is, b.is]); })); return out;
  });
  for (const [rule, is, more] of found) say(rule, { ...at, is, more }); await context.close(); return 1;
}

export async function checkMenu(browser, url, dist, { only } = {}) {
  const problems = [], say = (rule, more) => problems.push({ rule, ...more }), on = (name) => !only || only.test(name), sum = (l) => l.reduce((a, b) => a + (b || 0), 0), out = {};
  const got = { ways: [], walk: [], behind: [], half: [], looks: [], wider: [], fits: [] }, FINGER = [390, 844, 'still', 'finger'], MOUSE = [390, 844, 'still', 'mouse'], BIG = [1000, 760, 'still', 'mouse'], LOW = [640, 400, 'still', 'mouse'], add = (kind, name, job) => on(`${kind} ${name}`.trim()) && jobs.push([`${kind} ${name}`, async () => got[kind].push(await job())]), jobs = [];
  for (const w of [WAYS[0], WAYS[6]]) add('half', 'way ' + w.join(' '), () => half(browser, url, say, w)); for (const w of WAYS) add('ways', w.join(' '), () => ways(browser, url, say, w)); for (const w of [[320, 640], [390, 844], [640, 400], [1000, 760]]) for (const less of [false, true]) add('walk', `${w.join(' ')} no JavaScript${less ? ', less motion' : ''}`, () => walk(browser, url, say, [...w, 'no JavaScript'], less)); for (const w of [[390, 844, 'moving'], [1000, 760, 'still']]) add('walk', w.join(' '), () => walk(browser, url, say, w));
  for (const w of [WAYS[0], WAYS[2], WAYS[5], WAYS[6], WAYS[7]]) add('behind', w.join(' '), () => behind(browser, url, say, w));
  for (const [w, r = ''] of [[FINGER], [BIG], [LOW], [MOUSE, 'high contrast, black'], [MOUSE, 'high contrast, white']]) add('looks', [...w, r].join(' ').trim(), () => looks(browser, url, say, w, r || undefined)); for (const k of ['moving', 'still', 'no JavaScript']) add('wider', k, () => wider(browser, url, say, k)); for (const s of FITS) for (const r of Object.keys(READERS)) add('fits', `${s.join(' ')} ${r}`, () => fits(browser, url, say, s, r));
  await few(jobs.map(([of, job]) => () => job().catch((e) => say('this part of the check could not go on', { of, why: String(e.message || e).split('\n')[0] }))), 5);   // what was found before still counts
  Object.assign(out, { presses: sum(got.ways), linksInTheFootReached: sum(got.walk), behind: sum(got.behind), opensIn: Math.max(0, ...got.half) + ' ms', looks: sum(got.looks), widened: sum(got.wider), fits: sum(got.fits) });
  return { name: 'The menu', pass: !problems.length, ...out, problems };
}
