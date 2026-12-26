// The AI apps. All eight pictures are there early, big, each with its name, and in the four boxes only the two that can be a helper. Moving, still and in high contrast mode.
// Each picture on the page is held next to its own file, drawn on plain ground in the same place. So a tint, a glow, an outline, a squeeze, a blur or a thing that lies over it shows up in the pixels.
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto'; import { go, live, settled, toMoment } from './browser.mjs';
// The files as they came, and how they are written on the page. The ones with one ink take the colour of the words around them
const FILES = { claude: ['Claude Code', '9e12dd953f784502699ca7f9c6b0c3734efa1e80d15e9439d282c2c0ead44a93'], codex: ['Codex', 'b33b6c002ecdcad81cb70882732ba024926912185de2aa2bd3a5d50467010784'], gemini: ['Gemini', '5b8de68d539f9c5566e10bbd4aea51c9e9fb98476311ddbf3d7fb1efdbaa5499'],
  grok: ['Grok', '322f7e7628bdcfcf177bdd5bd1708d23ba062217d946707efd78baac943188f1', 'ink'], hermes: ['Hermes', '4763287e7ba4d4949384dc4aff3cf6a59d2a3ed758b87257531ad08958ada23b', 'ink'], kimi: ['Kimi', 'f342a642ba5f4a34bd29d2866609117999650d62d6a97b1f0575754235c13e50', 'ink'],
  opencode: ['OpenCode', '85147dcec9b62195bb2dd69e9f8e83798e0e0d1d3b495ea5dd4585ec247f795e', 'ink'], pi: ['Pi', 'da0c6760c37af7f38cf30f64e0a45f36ed943a62d0bd2438e85171a678701b85', 'ink'] };
const NAMES = Object.values(FILES).map((f) => f[0]), HELPERS = ['Claude Code', 'Codex'];
const CASES = [['1440x900', 2], ['390x844', 3], ['320x640', 2], ['1024x768', 1], ['1440x900', 2, 'still'], ['390x844', 3, 'still'], ['320x640', 2, 'still'], ['640x400', 2, 'still'], ['844x390', 2, 'still'], ['1440x900', 1, 'dark'], ['1440x900', 1, 'light'], ['390x844', 2, 'dark'], ['390x844', 2, 'light']];
// Where every picture of one group is, what its ground has to be, and where its name is
const find = ([sel, one]) => [...document.querySelectorAll(sel)].map((e) => {
  const img = e.querySelector('img'), li = e.closest('li'), range = document.createRange(), text = [...e.querySelectorAll('*'), e].flatMap((n) => [...n.childNodes]).filter((n) => n.nodeType === 3 && n.data.trim())[0]; range.selectNodeContents(text); const box = (r) => [r.left, r.top, r.right, r.bottom], n = range.getBoundingClientRect(), r = img.getBoundingClientRect(), s = getComputedStyle(img), pad = [s.paddingLeft, s.paddingTop].map(parseFloat);
  const w = r.width - 2 * pad[0], h = r.height - 2 * pad[1], side = Math.min(w, h), x = r.left + r.width / 2, y = r.top + r.height / 2; let see = 1; for (let k = img; k && k.nodeType === 1; k = k.parentElement) see *= +getComputedStyle(k).opacity;
  return { file: img.src.split('/').pop(), alt: img.alt, name: text.data.trim(), rest: li.textContent.replace(text.data, '').replace(/\s+/g, ' ').trim(), at: box({ left: x - side / 2, top: y - side / 2, right: x + side / 2, bottom: y + side / 2 }), words: box(n), block: box(one ? li.getBoundingClientRect() : r), see, dark: one ? li.classList.contains('ink') : true, H: innerHeight, W: innerWidth, down: (scrollY + li.parentElement.getBoundingClientRect().bottom) / innerHeight, screens: (scrollY + innerHeight) / innerHeight };
});
// Both pictures of the page, side by side in numbers
const compare = async ({ page, plain, list, k }) => {
  const load = async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(b.width, b.height).getContext('2d'); g.drawImage(b, 0, 0); return g.getImageData(0, 0, b.width, b.height); };
  const [A, B] = await Promise.all([load(page), load(plain)]), W = A.width, f = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }, lum = (d, i) => .2126 * f(d[i]) + .7152 * f(d[i + 1]) + .0722 * f(d[i + 2]), apart = (d, i, e, j) => Math.max(Math.abs(d[i] - e[j]), Math.abs(d[i + 1] - e[j + 1]), Math.abs(d[i + 2] - e[j + 2]));
  return list.map(({ region, ground }) => {
    const g = [ground, ground, ground], all = region.map((v) => Math.round(v * k)), ink = [1e9, 1e9, 0, 0]; let best;
    for (let y = all[1]; y < all[3]; y++) for (let x = all[0]; x < all[2]; x++) if (apart(B.data, (y * W + x) * 4, g, 0) >= 6) { ink[0] = Math.min(ink[0], x); ink[1] = Math.min(ink[1], y); ink[2] = Math.max(ink[2], x + 1); ink[3] = Math.max(ink[3], y + 1); }
    const air = Math.round(Math.max(ink[2] - ink[0], ink[3] - ink[1]) * .07), [x0, y0, x1, y1] = [Math.max(all[0], ink[0] - air), Math.max(all[1], ink[1] - air), Math.min(all[2], ink[2] + air), Math.min(all[3], ink[3] + air)];   // the drawing itself, and clear space round it
    let under = 0, bare = 0; for (let y = y0 + 1; y < y1 - 1; y++) for (let x = x0 + 1; x < x1 - 1; x++) { const i = (y * W + x) * 4; if (apart(B.data, i, g, 0) < 6) { bare++; under += lum(A.data, i); } } under /= Math.max(1, bare);   // how light the ground really is on the page
    // the browser may put the picture on the next pixel of the screen, so one step to each side counts as the same place
    for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [1, -1], [-1, 1]]) {
      let drawn = 0, solid = 0, other = 0, rough = 0, easy = 0;
      for (let y = y0 + 1; y < y1 - 1; y++) for (let x = x0 + 1; x < x1 - 1; x++) {
        const i = (y * W + x) * 4, j = i + (dy * W + dx) * 4, flat = [4, -4, 4 * W, -4 * W].every((s) => apart(B.data, i, B.data, i + s) < 6), off = apart(A.data, j, B.data, i);
        if (off > 110) rough++; if (flat) { solid++; if (off > 9) other++; } if (apart(B.data, i, g, 0) < 6) continue;
        drawn++; const a = lum(A.data, j), b = under; if ((Math.max(a, b) + .05) / (Math.min(a, b) + .05) >= 3) easy++;
      }
      const r = { other: other / Math.max(1, solid), rough: rough / Math.max(1, drawn), easy: easy / Math.max(1, drawn) }; if (!best || r.other + r.rough < best.other + best.rough) best = r; if (best.other < .004 && best.rough < .01) break;
    }
    return best;
  });
};
export async function checkApps(browser, url, dist, { only } = {}) {
  const problems = [], seen = {}, worst = { other: 0, rough: 0, easy: 1 }; let compared = 0;
  for (const [file, [, sum, ink]] of Object.entries(FILES)) { const s = fs.readFileSync(path.join(dist, 'assets/apps', file + '.svg'), 'utf8'), as = ink ? s.replace(/fill="#(?:fff|0a0a0a)"/g, 'fill="currentColor"') : s; if (createHash('sha256').update(as).digest('hex') !== sum) problems.push({ rule: 'a picture is not the one that came', file }); }
  await Promise.all(CASES.filter((c) => !only || only.test(`${c[0]} ${c[2] || 'moving'}`)).map(async ([size, k, kind]) => {
    const [width, height] = size.split('x').map(Number), phone = width < 700, high = kind === 'dark' || kind === 'light', name = `${size} ${high ? 'high contrast on ' + (kind === 'dark' ? 'black' : 'white') : kind || 'moving'}`, say = (rule, more) => problems.push({ in: name, rule, ...more });
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: k, isMobile: phone, hasTouch: phone, reducedMotion: kind ? 'reduce' : 'no-preference', ...(high ? { forcedColors: 'active', colorScheme: kind } : {}) }), page = await context.newPage(); await go(page, url); await settled(page);
    const moving = await live(page); if (moving === !!kind) say('not the version that this check wants');
    const lab = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: k })).newPage(); await go(lab, url + 'licences.txt');
    const hold = async (list, group) => {                        // the page as it is now, against the bare files
      const shot = (await page.screenshot({ animations: 'allow' })).toString('base64');
      const areas = list.map((p) => { const s = (p.at[2] - p.at[0]) * .07, r = [p.at[0] - s, p.at[1] - s, p.at[2] + s, p.at[3] + s]; if (group === 'the eight') r[3] = Math.min(r[3], p.words[1]); else r[2] = Math.min(r[2], p.words[0] - 1); return { region: r, ground: p.ground, src: 'assets/apps/' + p.file, at: p.at }; });
      await lab.evaluate(async ([areas, base]) => { document.body.style.cssText = 'margin:0;background:#888'; document.body.innerHTML = areas.map(({ region: r, at, ground, src }) => `<i style="position:absolute;left:${r[0] - 2}px;top:${r[1] - 2}px;width:${r[2] - r[0] + 4}px;height:${r[3] - r[1] + 4}px;background:rgb(${ground},${ground},${ground})"></i><img src="${base + src}" style="position:absolute;left:${at[0]}px;top:${at[1]}px;width:${at[2] - at[0]}px;height:${at[3] - at[1]}px">`).join(''); await Promise.all([...document.images].map((i) => i.decode())); }, [areas, url]);
      const plain = (await lab.screenshot({ animations: 'allow' })).toString('base64'), got = await lab.evaluate(compare, { page: shot, plain, list: areas, k });
      got.forEach((g, i) => { compared++; const p = { group, name: list[i].name }; worst.other = Math.max(worst.other, g.other); worst.rough = Math.max(worst.rough, g.rough); worst.easy = Math.min(worst.easy, g.easy);
        if (g.other > .006 || g.rough > .02) say('the picture does not look as it came: another colour, another shape, not sharp, or something lies over it or too close to it', { ...p, flatParts: (g.other * 100).toFixed(1) + '%', edges: (g.rough * 100).toFixed(1) + '%' }); if (g.easy < .6) say('the picture is hard to see on its ground', { ...p, clear: (g.easy * 100).toFixed(0) + '%' }); });
    };
    const inside = (p, b) => b[0] >= -1 && b[2] <= p.W + 1 && b[1] >= 58 && b[3] <= p.H + 1;
    // ---- the eight ----
    for (const [group, sel, T] of [['the eight', '.apps li', 1.3], ['the four boxes', '.jobs .app', 4.25]]) {
      const eight = group === 'the eight', q = [sel, eight], add = (l) => l.map((p) => ({ ...p, ground: p.dark ? 10 : 255 }));
      if (moving) { await toMoment(page, T); await page.waitForTimeout(1300); } else { await page.evaluate((sel) => { const r = document.querySelector(sel).closest('ul').getBoundingClientRect(); scrollTo({ top: scrollY + Math.min(r.top - 62, r.bottom - innerHeight), behavior: 'instant' }); }, sel); await page.waitForTimeout(250); await page.evaluate(() => Promise.all([...document.images].filter((i) => Math.abs(i.getBoundingClientRect().top) < innerHeight * 2).map((i) => i.decode().catch(() => 0)))); }
      const all = add(await page.evaluate(find, q)), low = height < 500;
      for (const p of all) {
        const file = p.file.replace('.svg', ''); if (FILES[file]?.[0] !== p.name) say('a picture has the wrong name', { group, file: p.file, name: p.name });
        if (p.alt) say('a screen reader says the name twice', { group, name: p.name }); if (p.see < .99) say('a picture or its name does not show', { group, name: p.name });
        if (!eight && !HELPERS.includes(p.name)) say('this app cannot be a helper in a box', { name: p.name }); if (!eight && !p.rest.replace('Example', '').trim()) say('a box does not say what its AI does', { name: p.name });
        if (!low && ![p.at, p.words, ...(eight ? [p.block] : [])].every((b) => inside(p, b))) say('a picture or its name is not in full view', { group, name: p.name });
      }
      if (eight) {
        if (all.map((p) => p.name).sort().join() !== [...NAMES].sort().join()) say('not all eight AI apps are there, once each', { found: all.map((p) => p.name).join(', ') });
        const down = moving ? all[0]?.screens : all[0]?.down; if (!(down <= 3)) say('the eight are not in the first three screens', { screens: down?.toFixed(2) }); (seen[name] = {}).screens = +down?.toFixed(2);
        const side = Math.min(...all.map((p) => p.at[2] - p.at[0])), area = all.reduce((a, p) => a + (p.block[2] - p.block[0]) * (p.block[3] - p.block[1]), 0) / (width * height); seen[name].smallestPicture = Math.round(side); seen[name].blocksFill = Math.round(area * 100) + '%'; if (side < (width < height ? .13 * width : Math.min(.07 * width, .12 * height))) say('a picture is too small', { side: Math.round(side) }); if (area < .24) say('the blocks are too small', { area: seen[name].blocksFill });
      } else if (all.length !== 4) say('there are not four boxes with an app', { found: all.length });
      // in a low window only a part of the blocks fits between the header and the edge, so there each one is brought into the middle
      if (!low) await hold(all, group); else for (let i = 0; i < all.length; i++) { await page.evaluate(([sel, i]) => document.querySelectorAll(sel)[i].querySelector('img').scrollIntoView({ block: 'center', behavior: 'instant' }), [sel, i]); await page.waitForTimeout(60); const p = add(await page.evaluate(find, q))[i]; if (!inside(p, p.at) || !inside(p, p.words)) say('a picture or its name is not in full view', { group, name: p.name }); else await hold([p], group); }
      const heard = await page.locator(eight ? '.apps' : '.jobs').ariaSnapshot(); for (const p of eight ? NAMES : HELPERS) { const n = heard.split('\n').filter((l) => l.includes(p)).length, twice = heard.split('\n').some((l) => l.split(p).length > 2); if (n !== (eight ? 1 : 2) || twice) say('a screen reader does not say the name once', { group, name: p, heard: heard.slice(0, 300) }); }
    }
    // ---- who takes charge and who checks ----
    const tag = (id) => page.evaluate((id) => { const e = document.querySelector(`[data-tag="${id}"]`), i = e.querySelector('img'), r = i.getBoundingClientRect(), s = getComputedStyle(e); return { file: i.src.split('/').pop().replace('.svg', ''), name: e.textContent.trim(), on: +s.opacity > .99 && r.width > 20 && r.right > 0 && r.left < innerWidth }; }, id);
    for (const [ids, T] of [[['lead'], 3.4], [['check', 'made'], 6.2]]) { if (moving) { await toMoment(page, T); await page.waitForTimeout(1300); } const got = await Promise.all(ids.map(tag)); for (const [i, g] of got.entries()) { if (!g.on && !(ids[i] === 'made' && height < 500)) say('the picture of this one does not show', { who: ids[i] }); if (g.name && FILES[g.file]?.[0] !== g.name) say('a picture has the wrong name', { who: ids[i], file: g.file, name: g.name }); } if (got[1] && got[0].file === got[1].file) say('the AI that checks is the one that did the work', { file: got[0].file }); }
    // ---- the logo: white on black, and black on a white ground ----
    await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' })); await page.waitForTimeout(moving ? 900 : 120); const r = await page.evaluate(() => { const r = document.querySelector('.logo img').getBoundingClientRect(); return { x: r.left - 6, y: r.top, width: r.width + 6, height: r.height }; }), logo = (await page.screenshot({ clip: r })).toString('base64');
    const strong = await lab.evaluate(async (s) => { const b = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob()), g = new OffscreenCanvas(b.width, b.height).getContext('2d'); g.drawImage(b, 0, 0); const d = g.getImageData(0, 0, b.width, b.height).data, l = []; for (let i = 0; i < d.length; i += 4) l.push((d[i] + d[i + 1] + d[i + 2]) / 3); const ground = l.slice(0, 3).reduce((a, v) => a + v, 0) / 3; return { ground, share: l.filter((v) => Math.abs(v - ground) > 150).length / l.length }; }, logo);
    if (strong.share < .06 || (kind === 'light') !== strong.ground > 128) say('the logo cannot be seen on the ground of the header', strong);
    await lab.context().close(); await context.close();
  }));
  return { name: 'AI apps', pass: !problems.length, compared, worst: { otherColour: (worst.other * 100).toFixed(2) + '%', rough: (worst.rough * 100).toFixed(2) + '%', easyToSee: (worst.easy * 100).toFixed(0) + '%' }, seen, problems };
}
