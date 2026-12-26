// Frame times in one steady scroll of the whole page, on the real graphics chip. A wide screen, then a phone screen with the processor slowed four times. There the menu opens and closes six times too, a little way down the page.
// Other programs on this computer can make a run slower, but nothing can make it faster than the page is. So a run that is too slow is done again, three times in all, and the best one counts.
import { chip, go, live, settled } from './browser.mjs';
const CASES = [{ name: '1440x900', viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, slow: 1, fps: 58, share: .95 }, { name: '390x844, processor slowed 4 times', viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, slow: 4, fps: 50 }];
// The frames in which the menu is on its way, six times. The middle one of the six counts
const rolls = async () => {
  const list = document.querySelector('.links'), out = [], wait = (ms) => new Promise((done) => setTimeout(done, ms)); scrollTo({ top: 3000, behavior: 'instant' }); await wait(900);
  for (let k = 0; k < 6; k++) { const frames = []; let on = true, last = 0, was = 0; requestAnimationFrame(function go(t) { const now = +getComputedStyle(list).getPropertyValue('--out'); if (last && now !== was) frames.push(t - last); last = t; was = now; if (on) requestAnimationFrame(go); }); await wait(60); document.querySelector('.more').click(); await wait(420); on = false; out.push(frames.length > 1 ? 1000 * frames.length / frames.reduce((a, b) => a + b, 0) : 0); await wait(160); }
  return +out.sort((a, b) => a - b)[2].toFixed(1);
};
export async function checkSmooth(browser, url, { seconds = 16, only } = {}) {
  const problems = [], runs = {}; let gpu = '';
  for (const { name, slow, fps, share, ...options } of CASES.filter((c) => !only || c.name.startsWith(only))) for (let n = 1, best = null; n <= 3; n++) {
    const context = await browser.newContext(options), page = await context.newPage(); await go(page, url); await settled(page); gpu = await chip(page); if (!(await live(page))) { problems.push({ in: name, rule: 'the live version did not start' }); await context.close(); break; }
    await page.waitForTimeout(1500); const cdp = await context.newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate: slow });
    const times = await page.evaluate((ms) => new Promise((done) => { const end = document.documentElement.scrollHeight - innerHeight, out = []; let t0 = 0, last = 0; requestAnimationFrame(function go(t) { if (!t0) t0 = t; else out.push([t - last, scrollY / end]); last = t; const k = Math.min(1, (t - t0) / ms); scrollTo({ top: end * k, behavior: 'instant' }); if (k < 1) requestAnimationFrame(go); else done(out); }); }), seconds * 1000), menu = await page.locator('.more').isVisible() ? await page.evaluate(rolls) : null;
    await context.close();
    const all = times.map((t) => t[0]).sort((a, b) => a - b), total = all.reduce((a, b) => a + b, 0), at = (q) => +all[Math.min(all.length - 1, Math.floor(q * all.length))].toFixed(1), under = all.filter((t) => t <= 20).length / all.length;
    const r = { framesPerSecond: +(all.length / total * 1000).toFixed(1), ...(menu === null ? {} : { menuFramesPerSecond: menu }), within20ms: +(under * 100).toFixed(1), middle: at(.5), slowest5percent: at(.95), slowest1percent: at(.99), longest: at(1), worstPlaces: times.filter((t) => t[0] > 34).slice(0, 8).map((t) => `${Math.round(t[0])} ms at ${(t[1] * 100).toFixed(0)}%`) }; if (!best || r.framesPerSecond > best.framesPerSecond) best = r; runs[name] = { ...best, runs: n };
    const slowed = best.framesPerSecond < fps, uneven = share && best.within20ms < share * 100, jerky = best.menuFramesPerSecond < fps; if (!slowed && !uneven && !jerky) break; if (n < 3) { await new Promise((done) => setTimeout(done, 4000)); continue; }
    if (slowed) problems.push({ in: name, rule: `under ${fps} frames a second`, got: best.framesPerSecond }); if (uneven) problems.push({ in: name, rule: '95% of frames inside 20 ms', got: best.within20ms }); if (jerky) problems.push({ in: name, rule: `the menu moves at under ${fps} frames a second`, got: best.menuFramesPerSecond });
  }
  if (/swiftshader|llvmpipe|software|none/i.test(gpu)) problems.push({ rule: 'software drawing, not a graphics chip', gpu });
  return { name: 'Smoothness', pass: !problems.length, graphicsChip: gpu, runs, problems };
}
