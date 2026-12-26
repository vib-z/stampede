// The one line to copy. After a press the clipboard holds exactly that line, as one line, however many lines the screen shows it on: with the mouse, a finger and the keyboard,
// with and without HTTPS. When the browser refuses, the text is selected and the page says what to press. The test browser has a clipboard of its own, so yours is left alone.
import { go, live, settled } from './browser.mjs';
const LINE = 'Read https://github.com/vib-z/stampede and set up Stampede on this computer. Ask me before you install anything.';
const CASES = [['1440x900', 'moving'], ['320x640', 'moving'], ['390x844', 'still'], ['640x400', 'still'], ['1440x900', 'still, wide spacing']];
export async function checkCopy(browser, url, dist, { only } = {}) {
  const problems = [], lines = {}, away = url.replace('127.0.0.1', 'stampede.test'); let copies = 0, queue = Promise.resolve();
  const alone = (f) => (queue = queue.then(f, f));             // all these pages share one clipboard, so they take turns
  await Promise.all(CASES.filter((c) => !only || only.test(c.join(' '))).flatMap(([size, kind]) => [url, away].map(async (address) => {
    const [width, height] = size.split('x').map(Number), phone = width < 400, context = await browser.newContext({ viewport: { width, height }, hasTouch: phone, isMobile: phone, reducedMotion: kind === 'moving' ? 'no-preference' : 'reduce' }), name = `${size} ${kind}, ${address === url ? 'as with HTTPS' : 'without HTTPS'}`, say = (rule, more) => problems.push({ in: name, rule, ...more });
    await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: new URL(url).origin }); const desk = await context.newPage(); await go(desk, url + 'licences.txt');
    const page = await context.newPage(); await go(page, address); await settled(page); if ((await live(page)) !== (kind === 'moving')) say('not the version that this check wants'); if (kind.includes('spacing')) { await page.addStyleTag({ content: '*{letter-spacing:.12em!important;word-spacing:.16em!important;line-height:1.5!important}' }); await page.waitForTimeout(300); }
    if ((await page.evaluate(() => isSecureContext)) !== (address === url)) say('not the kind of address that this check wants');
    const clip = async (text) => { await desk.bringToFront(); const got = await desk.evaluate(async (t) => { if (t) await navigator.clipboard.writeText(t); return navigator.clipboard.readText(); }, text); await page.bringToFront(); return got; };
    const button = page.locator('.copy'), shown = await page.evaluate(() => { const c = document.querySelector('.line code'), r = document.createRange(); r.selectNodeContents(c); return { text: c.textContent, rows: new Set([...r.getClientRects()].filter((q) => q.width > 2).map((q) => Math.round(q.top))).size, buttons: document.querySelectorAll('.copy').length, get: [...document.querySelectorAll('a')].filter((a) => /get stampede/i.test(a.textContent)).map((a) => a.getAttribute('href')) }; });
    lines[size] = shown.rows; if (shown.text !== LINE) say('the line on the page is not right, letter for letter', { text: shown.text }); if (shown.buttons !== 1) say('there should be one copy button', { found: shown.buttons }); if (shown.get.length < 2 || shown.get.some((h) => h !== '#start')) say('a Get Stampede button does not lead to the setup part', { found: shown.get });
    // the page itself notes what the button and the voice say, and when. So on a busy computer this check cannot look too late
    await page.evaluate(() => { const b = document.querySelector('.copy'), t = document.querySelector('.told'); window.heard = []; new MutationObserver(() => heard.push({ button: b.textContent, told: t.textContent, at: performance.now() })).observe(document.querySelector('.start'), { subtree: true, childList: true, characterData: true }); });
    const hear = (word) => page.waitForFunction((w) => heard.find((h) => h.button === w), word, { polling: 50, timeout: 8000 }).then((h) => h.jsonValue(), () => null), says = async (want) => { const got = await hear(want); if (!got?.told.startsWith(want)) say(`the page does not say "${want}"`, got || { heard: await page.evaluate(() => heard) }); return got; };
    await button.scrollIntoViewIfNeeded(); await page.waitForTimeout(400);
    for (const hand of ['press', 'Enter', 'Space']) {
      let said; const got = await alone(async () => { await clip('something else'); if (hand === 'press') { if (phone) await button.tap(); else await button.click(); } else { await button.focus(); await page.keyboard.press(hand); } said = await says('Copied'); copies++; return clip(); }); if (got !== LINE) say('the copied text is not exactly the line', { by: hand, got: got.slice(0, 160) }); const back = await hear('Copy'), stays = Math.round(back?.at - said?.at); if (said && !(stays > 2000)) say('the button does not show its answer for two seconds and then go back to its first word', { by: hand, ms: stays }); await page.evaluate(() => { heard.length = 0; });
    }
    if (address === url && !phone) {   // marked by hand and copied with the keys, it is one line too
      const got = await alone(async () => { await clip('something else'); await page.evaluate(() => getSelection().selectAllChildren(document.querySelector('.line code'))); await page.keyboard.press('ControlOrMeta+c'); await page.waitForTimeout(150); return clip(); }); if (got !== LINE) say('the text that a reader marks and copies is not exactly the line', { got: got.slice(0, 160) }); await page.evaluate(() => getSelection().removeAllRanges());
    }
    await page.evaluate(() => { if (navigator.clipboard) navigator.clipboard.writeText = () => Promise.reject(new Error('no')); document.execCommand = () => false; });   // the browser refuses
    await button.click(); await says('Selected'); const marked = await page.evaluate(() => getSelection().toString()); if (marked !== LINE) say('when the browser refuses, the line is not selected', { marked: marked.slice(0, 160) });
    await context.close();
  })));
  if (!only && !(lines['320x640'] >= 5)) problems.push({ rule: 'on the smallest phone the line should take five lines or more, or this check proves less', lines });
  return { name: 'The line to copy', pass: !problems.length, copies, linesOnScreen: lines, problems };
}
