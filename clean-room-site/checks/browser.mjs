// Shared by the checks that need a browser. Every check gets a fresh profile and closes what it opened.
import { chromium } from 'playwright';
// The real graphics chip, not software drawing
export const GPU = ['--enable-gpu', '--ignore-gpu-blocklist', ...(process.platform === 'darwin' ? ['--use-angle=metal'] : [])];
// Only this computer can be reached. stampede.test is this computer too, under a name for which the browser wants HTTPS
export const ALONE = '--host-resolver-rules=MAP stampede.test 127.0.0.1, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost';
export async function start(options = {}) {
  const all = { args: [...GPU, ALONE], ...options }; try { return await chromium.launch({ channel: 'chrome', ...all }); } catch { return chromium.launch(all); }
}
// Catches every request to another server before it leaves, and keeps its address
export async function guard(context, home) {
  const out = []; await context.route((u) => /^https?:$/.test(u.protocol) && !['127.0.0.1', 'stampede.test', new URL(home).hostname].includes(u.hostname), (r) => { out.push(r.request().url()); return r.abort('blockedbyclient'); }); return out;   // after any other reason Chrome would try the same address again by itself
}
// Opens a page. No more than twelve load at one time, over all checks together: with more, this computer drops some of their requests, and a page without its script is another page. One that lost a request loads again
let seats = 12; const line = [];
export async function go(page, url, options) {
  if (seats) seats--; else await new Promise((done) => line.push(done));
  try {
    for (let n = 1; ; n++) { let lost = 0; const miss = (r) => { if (/CONNECTION|SOCKET/.test(r.failure()?.errorText)) lost++; }; page.on('requestfailed', miss); const answer = await page.goto(url, { timeout: 60000, ...options }); page.off('requestfailed', miss); if (!lost || n === 4) return answer; }
  } finally { const next = line.shift(); if (next) next(); else seats++; }
}
// Does a list of jobs, a few at a time, so that a busy computer has time for each one
export async function few(jobs, lanes = 4) { const rest = [...jobs], out = []; await Promise.all(Array.from({ length: lanes }, async () => { while (rest.length) out.push(await rest.shift()()); })); return out; }
// A finger that stays on one place until we have looked. On a busy computer it can come too late, so then it presses again
export async function hold(page, cdp, sel, x, y, look) {
  const on = () => page.evaluate((s) => document.querySelector(s).matches(':active'), sel);
  for (let n = 1; n <= 4; n++) { const held = cdp.send('Input.synthesizeTapGesture', { x, y, duration: 1200 * n, tapCount: 1, gestureSourceType: 'touch' }); let is = false; for (let k = 0; k < 30 * n && !is; k++) { await page.waitForTimeout(30); is = await on(); } if (is) await look(); const still = is && await on(); await held; if (still) return; }
}
// Brings one thing into view, in the moving version and in the still one, and says where a finger would press it
export async function bring(page, sel) {
  await page.evaluate((sel) => { const star = sel === '.big' && document.documentElement.classList.contains('live'); if (star) scrollTo({ top: window.stage.star(.5), behavior: 'instant' }); else document.querySelector(sel).scrollIntoView({ block: 'center', behavior: 'instant' }); }, sel); await page.waitForTimeout(700);
  return page.evaluate((sel) => { const e = document.querySelector(sel), r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; return { x, y, free: e.contains(document.elementFromPoint(x, y)), shown: r.width > 0 && r.top >= 0 && r.bottom <= innerHeight }; }, sel);
}
export const chip = (page) => page.evaluate(() => { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return 'none'; const e = g.getExtension('WEBGL_debug_renderer_info'); return g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER); });
export const live = (page) => page.evaluate(() => document.documentElement.classList.contains('live'));
// A reader's own text spacing, as WCAG 1.4.12 asks: the page must follow, and lose nothing
export const SPACING = '*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}';
// Moments where the words of each part stand still. After them come the places at the end of the page
export const MOMENTS = [0, 1.3, 2.5, 3.4, 4.25, 5.3, 6.2, 7.0, 7.85, 8.95, 9.8, 10.7];
export async function toMoment(page, T) { await page.evaluate((T) => scrollTo({ top: window.stage.at(T), behavior: 'instant' }), T); }
export const PLACES = ['the setup', 'the end of the setup', 'half way up to the star', 'the star comes', 'the star', 'the footer'];
export async function toPlace(page, name) {
  await page.evaluate((i) => { const s = document.querySelector('#start'), y = s.getBoundingClientRect().top + scrollY, h = s.offsetHeight, H = innerHeight; scrollTo({ top: [y - 60, y + h - H, y + h - H * .5, y + h - H * .12, window.stage.star?.(.5), 1e6][i], behavior: 'instant' }); }, PLACES.indexOf(name));
}
// A page with a clock of its own. Time only passes in tick(), so a picture of a moving page is sharp, and waiting costs nothing.
export async function ownClock(page) {
  await page.addInitScript(() => {
    let now = 0, queue = []; const real = window.requestAnimationFrame.bind(window);
    performance.now = () => now; window.requestAnimationFrame = (f) => queue.push(f); window.cancelAnimationFrame = () => {};
    const once = (ms) => { now += ms; const q = queue; queue = []; q.forEach((f) => f(now)); };
    window.tick = (ms, times = 1) => new Promise((done) => real(() => { for (let i = 0; i < times; i++) once(ms); real(done); }));
    window.tickWhile = async (from, to, step) => { const n = Math.max(1, Math.round(Math.abs(to - from) / step)); for (let i = 1; i <= n; i++) await new Promise((done) => real(() => { scrollTo({ top: from + (to - from) * i / n, behavior: 'instant' }); real(() => { once(1000 / 60); done(); }); })); };
  });
}
export async function settled(page) { await page.evaluate(() => document.fonts.ready); await page.evaluate(() => window.tick?.(16, 12)); await page.waitForFunction(() => !document.documentElement.classList.contains('live') || document.documentElement.classList.contains('drawn')); }
