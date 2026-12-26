// With JavaScript off, every word, every line to copy and every link of the page is there, and every picture loads.
// Two things need the script, so they are not there without it: the copy buttons, and the answer to a press on Yes.
import { readPage } from './words.mjs';
export async function checkNoScript(browser, url) {
  const problems = [], want = readPage().filter((b) => !b.skip && b.tag !== 'alt' && b.text !== 'Copy' && !b.later); let seen = 0, pictures = 0;
  await Promise.all([[1440, 900], [390, 844]].map(async ([width, height]) => {
    const context = await browser.newContext({ viewport: { width, height }, javaScriptEnabled: false, isMobile: width < 700 }), page = await context.newPage(); await page.goto(url, { waitUntil: 'load' });
    for (let i = 0; i < 40; i++) { await page.mouse.wheel(0, 600); await page.waitForTimeout(25); } await page.waitForLoadState('networkidle');
    const found = await page.evaluate((want) => {
      const flat = (s) => s.replace(/\s+/g, ' ').trim(), all = [...document.querySelectorAll('h1,h2,h3,p,li,code,button,small,a')];
      const shown = (e) => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .99) return false; } return true; };
      return { missing: want.filter((w) => !all.some((e) => flat(e.textContent).includes(w.text) && shown(e))).map((w) => w.text), links: want.filter((w) => w.link && !all.some((e) => e.href && e.href.replace(/\/$/, '') === w.link.replace(/\/$/, '') && shown(e))).map((w) => w.link), pictures: [...document.images].map((i) => ({ name: i.currentSrc.split('/').pop(), ok: i.complete && i.naturalWidth > 0 })), copy: [...document.querySelectorAll('.copy')].filter(shown).length, live: document.documentElement.className };
    }, want);
    seen += want.length - found.missing.length; pictures += found.pictures.filter((p) => p.ok).length;
    found.missing.forEach((text) => problems.push({ wide: width, rule: 'words are missing', text })); found.links.forEach((text) => problems.push({ wide: width, rule: 'a link is missing', text })); found.pictures.filter((p) => !p.ok).forEach((p) => problems.push({ wide: width, rule: 'a picture did not load', text: p.name }));
    if (found.copy) problems.push({ wide: width, rule: 'copy buttons that cannot work are shown', text: String(found.copy) }); if (found.live) problems.push({ wide: width, rule: 'not the still version', text: found.live });
    await context.close();
  }));
  return { name: 'No JavaScript', pass: !problems.length, piecesOfText: seen, pictures, problems };
}
