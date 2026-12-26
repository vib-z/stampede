// The links that leave the page. Both stars and Stompy's button open their own address, letter for letter, in a new tab, with the first press:
// with the mouse, a finger or the keyboard, moving, still and without JavaScript. Every press is caught before it leaves this computer, so nothing is ever opened.
// In high contrast mode the big star still looks like a star, and the leg still comes in at the edge and stands on Stompy's button.
import { bring, go, guard, live, settled } from './browser.mjs';
const PROJECT = 'https://github.com/vib-z/stampede', STOMPY = 'https://x.ai/bot/_mNMq-0M5aA02AQMNOHTy';
const NEW = { '.hub': PROJECT, '.big': PROJECT, '.stomp': STOMPY }, REST = [PROJECT + '#install', PROJECT, 'https://code.claude.com/docs/en/setup', 'https://herdr.dev'];
const CASES = [['1440x900', 'moving'], ['390x844', 'moving'], ['1440x900', 'still'], ['390x844', 'still'], ['640x400', 'still'], ['1440x900', 'no JavaScript'], ['390x844', 'no JavaScript']];
// How much of the big star's place is amber, and how far the leg is from the edge of the window and from its button
async function shapes(browser, url, [width, height], more) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', ...more }), page = await context.newPage(); await guard(context, url); await go(page, url); await settled(page); await bring(page, '.big'); const picture = (await page.screenshot({ clip: await page.locator('.big').boundingBox() })).toString('base64');
  const share = await page.evaluate(async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(b.width, b.height).getContext('2d'); g.drawImage(b, 0, 0); const d = g.getImageData(0, 0, b.width, b.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 240 && Math.abs(d[i + 1] - 181) < 12 && d[i + 2] < 95) n++; return 4 * n / d.length; }, picture), leg = await page.evaluate(() => { const l = document.querySelector('.leg').getBoundingClientRect(); return [document.documentElement.clientWidth - l.right, document.querySelector('.stomp').getBoundingClientRect().top - l.bottom]; }); await context.close(); return { share, leg };
}
export async function checkLinks(browser, url, dist, { only } = {}) {
  const problems = [], home = new URL(url).origin; let presses = 0;
  await Promise.all(CASES.filter((c) => !only || only.test(c.join(' '))).flatMap(([size, kind]) => ['press', 'key'].map(async (hand) => {
    const [width, height] = size.split('x').map(Number), phone = width < 400, name = `${size} ${kind}, ${hand === 'key' ? 'keyboard' : phone ? 'finger' : 'mouse'}`, say = (rule, more) => problems.push({ in: name, rule, ...more });
    const context = await browser.newContext({ viewport: { width, height }, hasTouch: phone, isMobile: phone, reducedMotion: kind === 'still' ? 'reduce' : 'no-preference', javaScriptEnabled: kind !== 'no JavaScript' }), out = await guard(context, url), page = await context.newPage(); page.on('dialog', (d) => { say('a pop-up opens', { text: d.message() }); d.dismiss(); });
    await go(page, url); if (kind === 'no JavaScript') await page.waitForLoadState('networkidle'); else { await settled(page); if ((await live(page)) !== (kind === 'moving')) say('not the version that this check wants'); }
    // every address on the page is one that belongs there
    if (hand === 'press') for (const [href, text] of await page.evaluate(() => [...document.querySelectorAll('a[href]')].map((a) => [a.getAttribute('href'), a.closest('.switch') ? '' : a.textContent.trim() || a.getAttribute('aria-label')]))) if (text && !href.startsWith('#') && ![...REST, STOMPY].includes(href)) say('an address that does not belong here', { href, text });
    const star = await page.evaluate(() => document.querySelector('#star').innerText); if (/\d|thank|you gave|you have given/i.test(star)) say('the star part counts stars, or says that the reader gave one', { text: star.slice(0, 120) });
    for (const [sel, address] of Object.entries(NEW)) {
      const link = page.locator(sel), more = { link: sel }, inMenu = sel === '.hub' && await page.locator('.more').isVisible(); if (inMenu) { await (hand === 'key' ? page.focus('.more').then(() => page.keyboard.press('Enter')) : phone ? page.tap('.more') : page.click('.more')); await page.waitForTimeout(450); }   // the small star is in the menu here
      const at = await bring(page, sel).catch(() => null);
      if (!at?.shown || !at.free) { say('the link is not free to press', more); continue; }
      const is = await link.evaluate((a) => ({ href: a.getAttribute('href'), target: a.target, rel: a.rel, name: (a.getAttribute('aria-label') || a.title || '').toLowerCase() })); if (is.href !== address) say('the address is not right, letter for letter', { ...more, href: is.href }); if (is.target !== '_blank' || !/\bnoopener\b/.test(is.rel)) say('the link does not ask for a new tab of its own', more); if (!is.name.includes('new tab')) say('nobody says that a new tab opens', more);
      const before = out.length, tabs = context.pages().length, was = page.url(); if (before) say('the page asked another server for something before a press', { address: out[0] });
      if (kind !== 'no JavaScript') await page.evaluate(() => { window.held = null; addEventListener('click', (e) => { window.held = e.defaultPrevented; }, { once: true }); });
      const opens = context.waitForEvent('page', { timeout: 15000 }).catch(() => null); presses++;
      if (hand === 'key') { await link.focus(); await page.waitForTimeout(250); await page.keyboard.press('Enter'); } else if (phone) await page.touchscreen.tap(at.x, at.y); else await page.mouse.click(at.x, at.y);
      const tab = await opens; for (let i = 0; i < 40 && out.length === before; i++) await page.waitForTimeout(50); await page.waitForTimeout(250);
      if (!tab || context.pages().length !== tabs + 1) say('one press does not open one new tab', { ...more, tabs: context.pages().length - tabs }); const asked = out.splice(before);
      if (asked.length !== 1 || asked[0] !== address) say('the press opens another address, or more than one', { ...more, asked }); const gone = page.url().split('#')[0] !== was.split('#')[0]; if (gone) say('the page itself went away', more);
      else if (kind !== 'no JavaScript' && await page.evaluate(() => window.held)) say('something holds the press back, so the link does not open at once', more);
      if (tab) await tab.close(); await page.bringToFront(); if (gone) await go(page, url); if (inMenu) { await page.keyboard.press('Escape'); await page.waitForTimeout(350); } if (hand !== 'key') await page.mouse.move(2, height - 2);
    }
    const after = await page.evaluate(() => document.querySelector('#star').innerText); if (after !== star) say('the star part says something else after a press, but the page cannot know what the reader did there', { text: after.slice(0, 120) });
    await context.close();
  })));
  if (!only || only.test('high contrast')) await Promise.all([[1440, 900], [390, 844]].map(async (size) => { const is = await shapes(browser, url, size); for (const colorScheme of ['dark', 'light']) { const now = await shapes(browser, url, size, { forcedColors: 'active', colorScheme }), say = (rule, more) => problems.push({ in: `${size.join('x')}, high contrast on ${colorScheme === 'dark' ? 'black' : 'white'}`, rule, ...more });
    if (is.share < .2 || now.share < is.share * .9) say('the big star cannot be made out', { amber: +now.share.toFixed(2), without: +is.share.toFixed(2) }); if ([...is.leg, ...now.leg].some((d) => Math.abs(d) > .6)) say('the leg does not come in at the edge, or does not stand on its button', { now: now.leg, without: is.leg }); } }));
  return { name: 'Links out', pass: !problems.length, presses, addresses: { star: PROJECT, stompy: STOMPY }, problems };
}
