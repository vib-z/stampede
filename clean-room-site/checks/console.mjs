// No errors, no warnings, no failed requests and no requests to other servers, through a full scroll. Live, still and without JavaScript.
import { go, live, settled } from './browser.mjs';
export async function checkConsole(browser, url) {
  const problems = [], seen = {}, home = new URL(url).origin;
  await Promise.all([['live desktop', { viewport: { width: 1440, height: 900 } }], ['live phone', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }], ['still', { viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }], ['still phone', { viewport: { width: 390, height: 844 }, reducedMotion: 'reduce', isMobile: true }], ['no JavaScript', { viewport: { width: 1440, height: 900 }, javaScriptEnabled: false }]].map(async ([name, options]) => {
    const context = await browser.newContext(options), page = await context.newPage(); let requests = 0;
    page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) problems.push({ in: name, rule: m.type(), text: m.text().slice(0, 300) }); });
    page.on('pageerror', (e) => problems.push({ in: name, rule: 'page error', text: String(e).slice(0, 300) }));
    page.on('requestfailed', (r) => problems.push({ in: name, rule: 'failed request', text: new URL(r.url()).pathname }));
    page.on('response', (r) => { if (r.status() >= 400) problems.push({ in: name, rule: 'status ' + r.status(), text: new URL(r.url()).pathname }); });
    page.on('request', (r) => { requests++; const u = new URL(r.url()); if (u.origin !== home && !/^(data|blob):/.test(u.protocol)) problems.push({ in: name, rule: 'request to another server', text: u.origin }); });
    await go(page, url, { waitUntil: 'load' });
    if (options.javaScriptEnabled !== false) {
      await settled(page); seen[name] = (await live(page)) ? 'live version' : 'still version';
      if (name.startsWith('live') !== (await live(page))) problems.push({ in: name, rule: 'wrong version', text: seen[name] });
      await page.evaluate(() => new Promise((done) => { const end = document.documentElement.scrollHeight - innerHeight, t0 = performance.now(); (function go(t) { const k = Math.min(1, (t - t0) / 7000); scrollTo(0, end * k); if (k < 1) requestAnimationFrame(go); else setTimeout(done, 400); })(t0); }));
    } else { for (let i = 0; i < 30; i++) { await page.mouse.wheel(0, 700); await page.waitForTimeout(40); } seen[name] = 'still version'; }
    const jar = await context.cookies(); if (jar.length) problems.push({ in: name, rule: 'cookies', text: String(jar.length) });
    seen[name] += `, ${requests} requests`; await context.close();
  }));
  return { name: 'Console', pass: !problems.length, seen, problems };
}
