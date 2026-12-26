// The first screen. Before any scrolling the whole main heading is there, big enough to read, in low windows too:
// a small laptop with the page made bigger, or a phone on its side. And the page stays short: fourteen screens at most at the sizes that count, and not much more in the lowest windows.
import { go, live, settled } from './browser.mjs';
const LOW = [[640, 400], [720, 450], [683, 384], [667, 375], [844, 390]], OTHERS = [[1440, 900], [1280, 640], [768, 1024], [390, 844], [375, 553], [320, 640], [932, 430], [512, 320], [480, 300], [320, 256]], BRIEF = [[1440, 900], [390, 844], [320, 640], [640, 400]], among = (list, w, h) => list.some((s) => s[0] === w && s[1] === h);
export async function checkFirst(browser, url) {
  const problems = [], screens = {};
  await Promise.all([...LOW, ...OTHERS].flatMap(([width, height]) => ['no-preference', 'reduce'].map(async (reducedMotion) => {
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion }), page = await context.newPage(); await go(page, url); await settled(page); await page.waitForTimeout(300);
    const size = `${width}x${height} ${await live(page) ? 'moving' : 'still'}`, r = await page.evaluate(() => {
      const h = document.querySelector('h1'), px = parseFloat(getComputedStyle(h).fontSize), t = document.createRange(); t.selectNodeContents(h); const all = [...t.getClientRects()].filter((q) => q.width > 1);
      // the line box is taller than its letters, so take the letters only
      const lines = all.map((q) => ({ top: Math.round((q.top + q.bottom) / 2 - px * .40), bottom: Math.round((q.top + q.bottom) / 2 + px * .46), left: q.left, right: q.right, seen: h.contains(document.elementFromPoint(q.left + q.width / 2, (q.top + q.bottom) / 2)) }));
      return { lines, px, small: parseFloat(getComputedStyle(document.querySelector('.open p')).fontSize), head: document.querySelector('.top').getBoundingClientRect().bottom, W: innerWidth, H: innerHeight, long: document.documentElement.scrollHeight / innerHeight };
    });
    const top = Math.min(...r.lines.map((l) => l.top)), bottom = Math.max(...r.lines.map((l) => l.bottom)); screens[size] = +r.long.toFixed(1);
    if (!r.lines.length || top < r.head || bottom > r.H || r.lines.some((l) => l.left < 0 || l.right > r.W)) problems.push({ size, rule: 'the main heading is not whole on the first screen', top, bottom, screen: `${r.head} to ${r.H}` });
    else if (r.lines.some((l) => !l.seen)) problems.push({ size, rule: 'something covers the main heading' });
    if (r.px < 28 || r.small < 17) problems.push({ size, rule: 'the first words are too small', heading: r.px, text: r.small });
    const most = among(BRIEF, width, height) ? 14 : among(LOW, width, height) ? 16 : 99; if (r.long > most) problems.push({ size, rule: `the page is longer than ${most} screens`, screens: +r.long.toFixed(3) });
    await context.close();
  })));
  return { name: 'First screen', pass: !problems.length, screens, problems };
}
