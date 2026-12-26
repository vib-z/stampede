// One thing at a time. Scrolls the whole moving page in small steps, on a laptop and on a phone, and fails where
// the words of two parts show in the same picture, or where there is nothing at all below the header.
// Then it presses Yes: the question has to be gone before the answer comes, and the answer has to stay.
// Where the page stands still the button may be anywhere on the screen, so there it presses from three heights.
// Each part's letters get a red of their own that no picture has, so the pixels say whose words are on the screen.
import { SPACING, go, live, ownClock, settled, toMoment } from './browser.mjs';
const SIZES = [[1440, 900], [390, 844]], STILL = [[1440, 900], [1280, 640], [390, 844], [375, 553], [320, 640], [844, 390], [640, 400], [480, 300]], STEP = 22, LANES = 5;
const paint = () => {
  // the footer is the mouth of the face with the star, so its words belong to that part
  const names = [...document.querySelectorAll('.beat')].map((e) => e.id || e.parentNode.id), css = names.map((id, i) => `#${id} *${id === 'star' ? ',.foot *' : ''}{color:rgb(255,0,${i * 18})!important}`);
  css.push(`#start *{color:rgb(255,0,${names.length * 18})!important}`, `#stop .went,#stop .went *{color:rgb(255,0,${(names.length + 1) * 18})!important}`, 'body *{text-decoration-color:transparent!important}');
  const s = document.createElement('style'); s.textContent = css.join(''); document.head.append(s); return [...names, 'start', 'after yes'];
};
const count = async ({ shot, names }) => {
  const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + shot)).blob()), c = new OffscreenCanvas(b.width, b.height), g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(b, 0, 0);
  const d = g.getImageData(0, 62, b.width, b.height - 62).data, n = names.map(() => 0); let empty = true;
  for (let i = 0; i < d.length; i += 4) {
    if (empty && Math.abs(d[i] - d[0]) + Math.abs(d[i + 1] - d[1]) + Math.abs(d[i + 2] - d[2]) > 12) empty = false;
    if (d[i] > 253 && d[i + 1] < 2) { const k = Math.round(d[i + 2] / 18); if (k < n.length && Math.abs(d[i + 2] - k * 18) < 2) n[k]++; }
  }
  return { empty, seen: names.map((name, k) => [name, n[k]]).filter((x) => x[1] > 3) };
};
// the bottom edge of the button is at this part of the window's height. Says what is wrong with the answer, if anything is
const press = async (part) => {
  const yes = document.querySelector('.yes'), went = document.querySelector('.went'), frames = () => new Promise((f) => requestAnimationFrame(() => requestAnimationFrame(f))); if (!went) return 'nothing on the screen says what the yes did';
  if (yes.getAttribute('aria-pressed') === 'true') yes.click(); await frames(); scrollTo({ top: scrollY + yes.getBoundingClientRect().bottom - innerHeight * part, behavior: 'instant' }); await frames(); yes.click(); await frames();
  const t = document.createRange(), b = yes.getBoundingClientRect(), head = document.querySelector('.top').getBoundingClientRect().bottom; t.selectNodeContents(went); const px = parseFloat(getComputedStyle(went).fontSize);
  // the box of a line is taller than its letters, so take the letters only
  const lines = [...t.getClientRects()].filter((r) => r.width > 1).map((r) => { const y = (r.top + r.bottom) / 2; return { y, top: y - px * .4, bottom: y + px * .46, left: r.left, right: r.right }; });
  if (!lines.length || lines.some((r) => r.top < head || r.bottom > innerHeight || r.right > innerWidth || !went.contains(document.elementFromPoint((r.left + r.right) / 2, r.y)))) return 'the answer to a yes is not whole on the screen';
  if (lines.some((r) => r.bottom > b.top && r.top < b.bottom && r.right > b.left && r.left < b.right)) return 'the answer to a yes lies on the button';
};
export async function checkSingle(browser, url) {
  const problems = [], places = {}, lab = await (await browser.newContext()).newPage(); await go(lab, url + 'licences.txt').catch(() => {});
  const look = async (page, names) => lab.evaluate(count, { shot: (await page.screenshot({ animations: 'allow' })).toString('base64'), names });
  const open = async ([width, height], more = {}) => { const phone = width < 700, page = await (await browser.newContext({ viewport: { width, height }, isMobile: phone, hasTouch: phone, deviceScaleFactor: 1, ...more })).newPage(); await ownClock(page); await go(page, url); await settled(page); return page; };
  await Promise.all(SIZES.flatMap((size) => { const name = size.join('x'); places[name] = 0; return [...Array.from({ length: LANES }, (_, lane) => async () => {
    const page = await open(size); if (!(await live(page))) { if (!lane) problems.push({ size: name, rule: 'the moving version did not start' }); return; }
    const names = await page.evaluate(paint); await page.evaluate(() => window.tick(200, 40));
    const end = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight), all = Math.ceil(end / STEP), from = Math.floor(all * lane / LANES), to = Math.floor(all * (lane + 1) / LANES) - (lane < LANES - 1 ? 1 : 0);
    for (let i = from; i <= to; i++) {
      const y = Math.min(end, i * STEP); await page.evaluate(async ([y, n]) => { scrollTo({ top: y, behavior: 'instant' }); await window.tick(200, n); }, [y, i === from ? 56 : 12]);
      const { seen, empty } = await look(page, names); places[name]++;
      if (seen.length > 1) problems.push({ size: name, y, rule: 'words of two parts at once', letters: seen.map((s) => `${s[0]} ${s[1]} px`).join(', ') }); if (empty) problems.push({ size: name, y, rule: 'nothing on the screen' });
    }
    await page.context().close();
  }), ...['no-preference', 'reduce'].map((reducedMotion) => async () => {
    const page = await open(size, { reducedMotion }), moving = await live(page), names = await page.evaluate(paint), at = `${name} ${moving ? 'moving' : 'still'}, after a yes`;
    if (moving) { await toMoment(page, 7.85); await page.evaluate(() => window.tick(200, 56)); } else await page.evaluate(() => { const q = document.querySelector('#stop').getBoundingClientRect(); scrollTo({ top: scrollY + q.bottom - innerHeight, behavior: 'instant' }); });
    await page.evaluate(() => document.querySelector('.yes').click()); let last;
    for (let i = 0; i < (moving ? 90 : 1); i++) { if (moving) await page.evaluate(() => window.tick(40)); last = (await look(page, names)).seen.map((s) => s[0]); if (last.includes('stop') && last.includes('after yes')) { const both = await page.evaluate(() => [...document.querySelectorAll('#stop .say')].some((e) => getComputedStyle(e).visibility !== 'hidden' && [...e.querySelectorAll('span,p')].some((x) => +getComputedStyle(x).opacity > .5 && !/ 100%/.test(getComputedStyle(x).clipPath)))); if (both) problems.push({ size: at, step: i, rule: 'the question and the answer at once' }); } }
    if (!last.includes('after yes')) problems.push({ size: at, rule: 'nothing on the screen says what the yes did' });
    await page.context().close();
  })].map((f) => f()); }));
  await Promise.all(STILL.flatMap((size) => ['', ', spacing of their own'].map(async (own) => {
    const context = await browser.newContext({ viewport: { width: size[0], height: size[1] }, reducedMotion: 'reduce' }), page = await context.newPage(); await go(page, url); await settled(page); if (own) { await page.addStyleTag({ content: SPACING }); await page.waitForTimeout(400); }
    for (const part of [.95, .6, .3]) { const rule = await page.evaluate(press, part); if (rule) problems.push({ size: `${size.join('x')} still${own}`, button: `bottom edge at ${part * 100}% of the window`, rule }); }
    await context.close();
  })));
  await lab.context().close();
  return { name: 'One thing at a time', pass: !problems.length, step: STEP, places, problems: problems.sort((a, b) => (a.size < b.size ? -1 : a.size > b.size ? 1 : (a.y || 0) - (b.y || 0))) };
}
