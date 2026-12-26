// No sideways scroll, and no text that is cut off, lies over other text or sits under the header. Live, still, and with a reader's own wide spacing.
// 375x553 and 390x664 are two iPhones with Safari's bars showing. The last five are low windows: a small laptop with the page made bigger, or a phone on its side.
import { MOMENTS, PLACES, SPACING, go, live, settled, toMoment, toPlace } from './browser.mjs';
const SIZES = [[320, 640], [375, 553], [390, 664], [390, 844], [768, 1024], [1024, 768], [1440, 900], [1920, 1080], [1280, 640], [640, 400], [720, 450], [667, 375], [844, 390], [512, 320]];
// Every line of text that can be seen now: whose it is and where it is
const read = (whole) => {
  const lines = [], shown = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .5) return false; } return true; };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let id = 0; const owners = new Map();
  while (walk.nextNode()) {
    const t = walk.currentNode, e = t.parentElement; if (!t.data.trim() || e.closest('script,style,.told,.skip') || !shown(e)) continue;
    const block = e.closest('.app,.switch > *,h1,h2,h3,p,li,button,code,.top a,a.pupil,a.stomp,small') || e; if (!owners.has(block)) owners.set(block, id++);
    const clip = getComputedStyle(e.closest('.jobs li,.bars li,.press,.note,.sheet,.tag span,.stop h2 span,.stop p,.say') || e).clipPath; if (/inset\((?:[^)]*\b100%|0px 100%|50%\))/.test(clip)) continue;
    const r = document.createRange(); r.selectNodeContents(t); const name = e.closest('.switch > span'); if (name && r.getBoundingClientRect().top >= name.getBoundingClientRect().bottom - 1) continue;   // when a reader's own spacing makes all words longer, this one gives way: it slips out of sight, whole
    for (const q of r.getClientRects()) if (q.width > 1) lines.push({ id: owners.get(block), text: t.data.trim().slice(0, 40), fixed: !!e.closest('.top'), story: !!e.closest('.story'), star: !!e.closest('#star'), x0: q.left, x1: q.right, y0: q.top + (whole ? scrollY : 0), y1: q.bottom + (whole ? scrollY : 0), px: parseFloat(getComputedStyle(e).fontSize), cut: (() => { for (let n = e; n && n !== document.body; n = n.parentElement) { const s = getComputedStyle(n); if (s.overflowX === 'visible') continue; if (n.scrollWidth > n.clientWidth + 1 && !n.matches('.stage,.beat,.start')) return true; const b = n.getBoundingClientRect(), k = (q.bottom - q.top) * .25; if (q.top < b.top - k || q.bottom > b.bottom + k || q.left < b.left - 2 || q.right > b.right + 2) return true; } return false; })() });
  }
  return { lines, wide: document.documentElement.scrollWidth, W: innerWidth, H: innerHeight };
};
export async function checkLayout(browser, url) {
  const problems = []; let looks = 0; const versions = {};
  const judge = (name, at, { lines, wide, W, H }, whole) => {
    looks++; if (wide > W) problems.push({ size: name, at, rule: 'sideways scroll', by: wide - W });
    // the line box of big type is taller than its letters, so take the letters only
    const box = lines.map((l) => { const h = l.y1 - l.y0, k = Math.max(0, (h - l.px * .92) / 2); return { ...l, y0: l.y0 + k, y1: l.y1 - k }; });
    for (const l of box) {
      if (l.x0 < -1 || l.x1 > W + 1) problems.push({ size: name, at, rule: 'text runs off the side', text: l.text, from: Math.round(l.x0), to: Math.round(l.x1) });
      if (l.cut) problems.push({ size: name, at, rule: 'text is cut by its box', text: l.text });
      if (!whole && !l.fixed && (l.y0 < 58 || l.y1 > H + 1)) problems.push({ size: name, at, rule: 'text under the header or below the screen', text: l.text, top: Math.round(l.y0), bottom: Math.round(l.y1) });
    }
    for (let i = 0; i < box.length; i++) for (let j = i + 1; j < box.length; j++) { const a = box[i], b = box[j]; if (a.id === b.id || (whole && a.fixed !== b.fixed)) continue; const w = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0), h = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0); if (w > 2 && h > 2) problems.push({ size: name, at, rule: 'text over text', one: a.text, two: b.text }); }
  };
  await Promise.all(SIZES.flatMap(([width, height]) => ['no-preference', 'reduce'].map(async (reducedMotion) => {
    const phone = width < 700, name = `${width}x${height} ${reducedMotion === 'reduce' ? 'still' : 'live'}`, context = await browser.newContext({ viewport: { width, height }, reducedMotion, isMobile: phone, hasTouch: phone }), page = await context.newPage(); await go(page, url); await settled(page);
    const on = await live(page); versions[name] = on ? 'live' : 'still';
    if (on) for (const T of MOMENTS) { await toMoment(page, T); await page.waitForTimeout(650); judge(name, 'moment ' + T, await page.evaluate(read, false).then((r) => ({ ...r, lines: r.lines.filter((l) => l.story || l.fixed) })), false); }
    if (on) for (const place of PLACES) { // the end of the page, below the story. The part with the star waits behind the setup part, so its words count where they show
      await toPlace(page, place); await page.waitForTimeout(650); const all = await page.evaluate(read, true); all.lines = all.lines.filter((l) => !l.fixed && !l.story && !l.star); judge(name, place, all, true);
      if (place === 'the star') { const now = await page.evaluate(read, false); now.lines = now.lines.filter((l) => l.star); if (!now.lines.length) problems.push({ size: name, at: place, rule: 'the words of the star do not show' }); judge(name, place, now, false); }
    } else judge(name, 'whole page', await page.evaluate(read, true), true);
    // the same page once more, now with wide spacing: it steps back to its roomy version
    await page.addStyleTag({ content: SPACING }); await page.waitForFunction(() => document.documentElement.classList.contains('roomy'), null, { timeout: 8000 }).catch(() => {}); await page.waitForTimeout(300); const roomy = `${width}x${height} ${on ? 'live' : 'still'}, wide spacing`; versions[roomy] = await page.evaluate(() => document.documentElement.className);
    judge(roomy, 'whole page', await page.evaluate(read, true), true);
    await context.close();
  })));
  return { name: 'Layout', pass: !problems.length, sizes: SIZES.map((s) => s.join('x')), looks, versions, problems };
}
