// With JavaScript off, every word, the line to copy and every link of the page is there, and every picture loads. And no word shows that the word check has not counted.
// The words in the bar are looked at in the checks of the bar and of the menu, also without JavaScript.
// Two things need the script, so they are not there without it: the copy buttons, and the answer to a press on Yes.
import fs from 'node:fs'; import path from 'node:path'; import { readPage } from './words.mjs';
import { go } from './browser.mjs';
export async function checkNoScript(browser, url, dist) {
  const problems = [], read = readPage(fs.readFileSync(path.join(dist, 'index.html'), 'utf8')).filter((b) => !b.skip && b.tag !== 'alt' && b.text !== 'Copy' && !b.later), want = read.filter((b) => b.tag !== 'bar'); let seen = 0, pictures = 0;
  await Promise.all([[1440, 900], [390, 844]].map(async ([width, height]) => {
    const context = await browser.newContext({ viewport: { width, height }, javaScriptEnabled: false, isMobile: width < 700 }), page = await context.newPage(); await go(page, url, { waitUntil: 'load' });
    for (let i = 0; i < 40; i++) { await page.mouse.wheel(0, 600); await page.waitForTimeout(25); } await page.waitForLoadState('networkidle');
    const found = await page.evaluate(({ want, read }) => {
      const flat = (s) => s.replace(/\s+/g, ' ').trim(), all = [...document.querySelectorAll('h1,h2,h3,p,li,code,button,small,a')];
      const shown = (e) => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .99) return false; } return true; };
      const loose = []; for (const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); w.nextNode();) { const t = flat(w.currentNode.data), e = w.currentNode.parentElement; if (t && !e.closest('script,style,noscript,.skip,.copy,.went') && !read.some((k) => k.text.includes(t))) loose.push(t); }
      return { loose, missing: want.filter((w) => !all.some((e) => flat(e.textContent).includes(w.text) && shown(e))).map((w) => w.text), links: want.filter((w) => w.link && !all.some((e) => e.href && e.href.replace(/\/$/, '') === w.link.replace(/\/$/, '') && shown(e))).map((w) => w.link), pictures: [...document.images].map((i) => ({ name: i.currentSrc.split('/').pop(), ok: i.complete && i.naturalWidth > 0 })), copy: [...document.querySelectorAll('.copy')].filter(shown).length, live: document.documentElement.className };
    }, { want, read });
    seen += want.length - found.missing.length; pictures += found.pictures.filter((p) => p.ok).length;
    found.missing.forEach((text) => problems.push({ wide: width, rule: 'words are missing', text })); found.loose.forEach((text) => problems.push({ wide: width, rule: 'a word that the word check does not count', text })); found.links.forEach((text) => problems.push({ wide: width, rule: 'a link is missing', text })); found.pictures.filter((p) => !p.ok).forEach((p) => problems.push({ wide: width, rule: 'a picture did not load', text: p.name }));
    if (found.copy) problems.push({ wide: width, rule: 'copy buttons that cannot work are shown', text: String(found.copy) }); if (found.live) problems.push({ wide: width, rule: 'not the still version', text: found.live });
    await context.close();
  }));
  return { name: 'No JavaScript', pass: !problems.length, piecesOfText: seen, pictures, problems };
}
