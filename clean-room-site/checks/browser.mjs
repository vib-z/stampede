// Shared by the checks that need a browser. Every check gets a fresh profile and closes what it opened.
import { chromium } from 'playwright';
// The real graphics chip, not software drawing
export const GPU = ['--enable-gpu', '--ignore-gpu-blocklist', ...(process.platform === 'darwin' ? ['--use-angle=metal'] : [])];
export async function start(options = {}) {
  try { return await chromium.launch({ channel: 'chrome', args: GPU, ...options }); } catch { return chromium.launch({ args: GPU, ...options }); }
}
export const chip = (page) => page.evaluate(() => { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return 'none'; const e = g.getExtension('WEBGL_debug_renderer_info'); return g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER); });
export const live = (page) => page.evaluate(() => document.documentElement.classList.contains('live'));
// A reader's own text spacing, as WCAG 1.4.12 asks: the page must follow, and lose nothing
export const SPACING = '*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}';
// Moments where the words of each part stand still, and places in the still version
export const MOMENTS = [0, 1.3, 2.5, 3.4, 4.25, 5.3, 6.2, 7.0, 7.85, 8.95, 9.8, 10.7];
export async function toMoment(page, T) { await page.evaluate((T) => scrollTo({ top: window.stage.at(T), behavior: 'instant' }), T); }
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
