// Frame times in one steady scroll of the whole page, on the real graphics chip. A wide screen, then a phone screen with the processor slowed four times.
import { chip, live, settled } from './browser.mjs';
const CASES = [{ name: '1440x900', viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, slow: 1, fps: 58, share: .95 }, { name: '390x844, processor slowed 4 times', viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, slow: 4, fps: 50 }];
export async function checkSmooth(browser, url, { seconds = 16, only } = {}) {
  const problems = [], runs = {}; let gpu = '';
  for (const { name, slow, fps, share, ...options } of CASES.filter((c) => !only || c.name.startsWith(only))) {
    const context = await browser.newContext(options), page = await context.newPage(); await page.goto(url); await settled(page); gpu = await chip(page); if (!(await live(page))) problems.push({ in: name, rule: 'the live version did not start' });
    await page.waitForTimeout(1500); const cdp = await context.newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate: slow });
    const times = await page.evaluate((ms) => new Promise((done) => { const end = document.documentElement.scrollHeight - innerHeight, out = []; let t0 = 0, last = 0; requestAnimationFrame(function go(t) { if (!t0) t0 = t; else out.push([t - last, scrollY / end]); last = t; const k = Math.min(1, (t - t0) / ms); scrollTo({ top: end * k, behavior: 'instant' }); if (k < 1) requestAnimationFrame(go); else done(out); }); }), seconds * 1000);
    await context.close();
    const all = times.map((t) => t[0]).sort((a, b) => a - b), total = all.reduce((a, b) => a + b, 0), at = (q) => +all[Math.min(all.length - 1, Math.floor(q * all.length))].toFixed(1), under = all.filter((t) => t <= 20).length / all.length;
    const r = { framesPerSecond: +(all.length / total * 1000).toFixed(1), within20ms: +(under * 100).toFixed(1), middle: at(.5), slowest5percent: at(.95), slowest1percent: at(.99), longest: at(1), worstPlaces: times.filter((t) => t[0] > 34).slice(0, 8).map((t) => `${Math.round(t[0])} ms at ${(t[1] * 100).toFixed(0)}%`) }; runs[name] = r;
    if (r.framesPerSecond < fps) problems.push({ in: name, rule: `under ${fps} frames a second`, got: r.framesPerSecond }); if (share && under < share) problems.push({ in: name, rule: '95% of frames inside 20 ms', got: r.within20ms });
  }
  if (/swiftshader|llvmpipe|software|none/i.test(gpu)) problems.push({ rule: 'software drawing, not a graphics chip', gpu });
  return { name: 'Smoothness', pass: !problems.length, graphicsChip: gpu, runs, problems };
}
