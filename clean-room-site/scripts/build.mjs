// npm run build: writes the finished page to dist/. Needs no browser and no network.
// V1_URL=<address> npm run build: puts a switch in the header that leads to the other version of this website.
// npm run build -- <folder>: writes the page there, and leaves dist/ alone.
import { build as bundle, transform } from 'esbuild';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url)), SRC = path.join(HERE, '../src'), OUT = path.join(HERE, '../dist');
const TARGET = ['chrome100', 'firefox100', 'safari15.4'];

// Which still pictures and which still layout a window gets. An upright phone gets the tall ones, and a short one a first picture that is short enough
// to have the whole main heading on its first screen. A phone on its side gets the low ones, as high as its screen. All others get the wide ones.
const UPRIGHT = '(max-width: 700px) and (orientation: portrait)';
export const SHAPES = { tall: UPRIGHT, short: UPRIGHT + ' and (min-aspect-ratio: 13/25)', low: '(max-height: 499px) and (min-width: 740px) and (min-aspect-ratio: 19/10)' };
// In which windows the links of the bar are a menu. The switch takes room too, so with it that is sooner
const MENU = (v1) => `(max-width: ${v1 ? 1279 : 1063}px)`;
// The page while the menu is open. The script says so with a class. Without the script the browser's own popover does, but a pick with a key does not close that. So then the menu counts as closed while the keyboard is anywhere on the page below the bar.
// The rule asks if the keyboard is in the bar, and not if it is in one part of the page: on its way from one part to the next, there is a moment when neither of them has it
const OPEN = ':is(.open, :has(#menu:popover-open):is(:not(:focus-within), :has(.skip:focus, .top:focus-within)))';
// The lower edge of a stripe in the menu, from right to left. It hangs down at the right, where the eye is. The numbers go from 0, all the way up, to 1, all the way down
const WAVE = () => { const p = [.62, .5, .3, .12, .06, .18, .46, .8, .98, .96, .72, .4]; return Array.from({ length: 41 }, (_, k) => { const x = 1 - k / 40, t = x * 9 + 1, i = Math.min(9, Math.floor(t)), f = t - i, [a, b, c, d] = [p[i - 1], p[i], p[i + 1], p[i + 2]], y = .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3); return `${+(x * 100).toFixed(2)}% calc(100% - ${+(1 - y).toFixed(3)} * var(--wave))`; }).join(', '); };

// "@menu { rules }" becomes the same rules twice: for the windows above, and for a page whose words turned out too long for its bar.
// "@tall { rules }" does too: tall still pages, and upright live ones.
const block = (css, name) => { const at = css.indexOf(name + ' {'); if (at < 0) return; let depth = 0, end = at; for (let i = css.indexOf('{', at); i < css.length; i++) { if (css[i] === '{') depth++; if (css[i] === '}' && !--depth) { end = i; break; } } return [css.slice(0, at), css.slice(css.indexOf('{', at) + 1, end), css.slice(end + 1)]; };
function menu(css, where) { const cut = block(css, '@menu'); if (!cut) return css; const [before, body, after] = cut; return before + `@media ${where} {${body.replaceAll('(--open)', 'html' + OPEN)}}\nhtml.narrow {${body.replaceAll('(--open)', '&' + OPEN)}}` + menu(after, where); }
function tall(css) {
  const cut = block(css, '@tall'); if (!cut) return css; const [before, body, after] = cut, split = (s) => { const out = ['']; let d = 0; for (const c of s) { if (c === '(') d++; if (c === ')') d--; if (c === ',' && !d) out.push(''); else out[out.length - 1] += c; } return out; };
  const under = (root) => body.replace(/([^{}]+)\{([^{}]*)\}/g, (_, sel, rules) => split(sel).map((s) => s.trim() === ':root' ? root : `:where(${root}) ${s.trim()}`).join(',') + `{${rules}}`);
  return before + `@media ${SHAPES.tall} {${under('html:not(.live)')}}\n@media (max-aspect-ratio: 9/10) {${under('html.live')}}` + tall(after);
}

const picture = (id, alt) => `<picture class="pic"><source media="${SHAPES.low}" srcset="stills/${id}-low.webp" width="2160" height="998">${id === 'open' ? `<source media="${SHAPES.short}" srcset="stills/open-short.webp" width="1170" height="1725">` : ''}<source media="${SHAPES.tall}" srcset="stills/${id}-tall.webp" width="1170" height="2340"><img src="stills/${id}-wide.webp" width="2160" height="1350" alt="${alt}" loading="lazy" decoding="async"${id === 'open' ? ' fetchpriority="high"' : ''}></picture>`;
// ---- the switch between the two versions of the website: two eyes. The one that is open is the one you see ----
// The address of the other one: a full http or https address, or a relative one. Anything else stops the build.
export function otherSite(value) {
  const text = value ?? ''; if (!text) return '';
  const wrong = (why) => { throw new Error(`V1_URL is "${text}", and ${why}. Give a full address that starts with http:// or https://, or a relative one such as ../v1/. Nothing was built.`); };
  if (/[\s"'<>`\\\u0000-\u001f]/.test(text)) wrong('it has a space or a sign that an address cannot have');
  if (/^https?:/i.test(text)) { let ok = /^https?:\/\/[^/?#]/i.test(text); try { ok &&= !!new URL(text).hostname; } catch { ok = false; } if (!ok) wrong('it is not a whole address'); }
  else if (/^[a-z][a-z\d+.-]*:/i.test(text)) wrong('it starts with something other than http or https');
  else if (text.startsWith('//')) wrong('it does not say http or https');
  else if (/^https?\//i.test(text)) wrong('the two dots after http or https are missing');
  else if (text.startsWith('#')) wrong('it is only a place on this page');
  else if (/^[\w-]+(\.[\w-]+)*\.(?!html?\b|php\b)[a-z]{2,}(?=[/?#]|$)/i.test(text)) wrong('it looks like a full address without its beginning');
  return text;
}
const place = (x, y) => `${+x.toFixed(3)} ${+y.toFixed(3)}`, curve = (f, back) => Array.from({ length: 25 }, (_, i) => { const x = (i / 12 - 1) * (back ? -1 : 1); return place(x, -f(x)); }).join('L');
const almond = (x) => Math.max(0, 1 - x * x), upper = (x) => .66 * almond(x) ** .92 * (1 - x * .1), lower = (x) => -.52 * almond(x) ** 1.02 * (1 + x * .1), crease = (k) => (x) => k * (Math.max(0, 1 - x * x * .76) ** .78 - .24 ** .78) * .84;   // the same eye as in src/js/field.js
const rays = Array.from({ length: 26 }, (_, i) => { const a = i / 13 * Math.PI, p = (r, b) => place(Math.cos(b) * r, Math.sin(b) * r); return `M${p(.7, a)}L${p(1.2, a - .13)}L${p(1.2, a + .13)}Z`; }).join('');
const below = (x) => -lower(x) + .15, lashes = `M${Array.from({ length: 21 }, (_, i) => { const x = (i / 10 - 1) * .86; return place(x, below(x)); }).join('L')}${[-.6, 0, .6].map((x) => { const a = Math.atan2(1, x * .9); return `M${place(x, below(x))}L${place(x + Math.cos(a) * .18, below(x) + Math.sin(a) * .18)}`; }).join('')}`;
// ---- the eye of the bar. It is drawn once, and used by the switch and by the menu. A lid slides up out of it. Shut, it has a line with lashes below, and open, it has a crease above ----
const eyes = `<svg class="eyes" width="0" height="0" aria-hidden="true" focusable="false"><path id="rim" d="M${curve(upper)}L${curve(lower, true)}Z"/><clipPath id="inside"><use href="#rim"/></clipPath><clipPath id="outside"><use href="#rim" transform="scale(1.05)"/></clipPath><g id="ball" clip-path="url(#inside)"><path fill="#ffb547" d="M-1.1-1h2.2v2h-2.2z"/><path fill="#b28138" d="${rays}"/><rect x="-.52" y="-.31" width="1.04" height=".62" rx=".2" fill="#0a0a0a"/></g><path id="lid" d="M-1.3-1.2H1.3V.1Q0 1.12-1.3 .1Z"/><path id="crease" d="M${curve(crease(1.5))}L${curve(crease(1.36), true)}Z"/><path id="lashes" d="${lashes}"/></svg>`;
const eye = '<svg class="eye" viewBox="-1.1 -.86 2.2 1.72" aria-hidden="true" focusable="false"><use href="#ball"/><g clip-path="url(#outside)"><use class="lid" href="#lid"/></g><use class="crease" href="#crease"/><use class="lashes" href="#lashes"/></svg>';
const switcher = (v1) => v1 && `<nav class="switch" aria-label="Two versions of this website"><span><i>Website</i><i>Site</i></span><a href="${v1.replace(/&/g, '&amp;')}" title="Go to version 1 of this website">${eye}<b>v1</b></a><div aria-current="page">${eye}<b>v2</b></div></nav>`;
// GitHub's mark, just as it came. The text round it says where the link goes
const github = () => fs.readFileSync(path.join(SRC, 'assets/github/mark-github-24.svg'), 'utf8').trim().replace('<svg xmlns="http://www.w3.org/2000/svg"', '<svg class="cat" aria-hidden="true" focusable="false"');
const lids = '<div class="lids" aria-hidden="true"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><path fill="#fff" d="M0 0H100V52Q50 92 0 52Z"/><path fill="#0a0a0a" d="M0 0H100V50.6Q50 89 0 50.6Z"/></svg><svg viewBox="0 0 100 100" preserveAspectRatio="none"><path fill="#0a0a0a" d="M0 100V51Q50 91 100 51V100Z"/></svg></div>';
// The logo in the header. The small mark stands in for it on a narrow screen with a switch. In high contrast mode on a white ground the black one is shown,
// and the same black one lies ready for the moment when the white stripe comes up behind it
const NARROW = '(max-width: 759px)', WHITE = '(forced-colors: active) and (prefers-color-scheme: light)';
const logo = (small) => `<picture>${small ? `<source media="${NARROW} and ${WHITE}" srcset="assets/mark-on-light.svg" width="54" height="24"><source media="${NARROW}" srcset="assets/mark-on-dark.svg" width="54" height="24">` : ''}<source media="${WHITE}" srcset="assets/logo-on-light.svg"><img src="assets/logo-on-dark.svg" width="184" height="24" alt="Stampede"></picture><picture class="lit">${small ? `<source media="${NARROW}" srcset="assets/mark-on-light.svg" width="54" height="24">` : ''}<img src="assets/logo-on-light.svg" width="184" height="24" alt=""></picture>`;
const star = `<svg class="shape" viewBox="-1 -1 2 2" aria-hidden="true" focusable="false"><path d="M${Array.from({ length: 10 }, (_, i) => place(Math.sin(i * Math.PI / 5) * (i % 2 ? .5 : 1), -Math.cos(i * Math.PI / 5) * (i % 2 ? .5 : 1))).join('L')}Z"/></svg>`;

// The leg that stamps on the button for Stompy. It is one line from the shoulder over the knee to the hoof, with a width at each point, and white bands across it
function leg() {
  const spine = [[500, 0, 134], [400, 18, 118], [300, 58, 98], [212, 112, 77], [154, 178, 58], [132, 256, 42], [130, 318, 36], [134, 360, 43], [128, 392, 41]], last = spine.length - 1;
  const at = (t) => { const i = Math.min(last - 1, Math.floor(t * last)), f = t * last - i, p = (k) => spine[Math.max(0, Math.min(last, i + k))]; return [0, 1, 2].map((d) => .5 * (2 * p(0)[d] + (p(1)[d] - p(-1)[d]) * f + (2 * p(-1)[d] - 5 * p(0)[d] + 4 * p(1)[d] - p(2)[d]) * f * f + (3 * p(0)[d] - p(-1)[d] - 3 * p(1)[d] + p(2)[d]) * f ** 3)); };
  const line = Array.from({ length: 161 }, (_, i) => at(i / 160)), gone = [0]; for (let i = 1; i < 161; i++) gone.push(gone[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
  // a point at one distance down the leg, and to its side: -1 and 1 are the edges
  const all = gone[160], point = (s, side) => { s = Math.max(0, Math.min(all, s)); const i = Math.max(1, gone.findIndex((g) => g >= s)), [a, b] = [line[i - 1], line[i]], f = (s - gone[i - 1]) / (gone[i] - gone[i - 1]), d = gone[i] - gone[i - 1], r = a[2] + (b[2] - a[2]) * f; return [a[0] + (b[0] - a[0]) * f - (b[1] - a[1]) / d * r * side, a[1] + (b[1] - a[1]) * f + (b[0] - a[0]) / d * r * side, r]; };
  const put = (q) => `${+q[0].toFixed(1)} ${+q[1].toFixed(1)}`, side = (k) => Array.from({ length: 41 }, (_, i) => put(point(all * (k > 0 ? i : 40 - i) / 40, k))).join('L');
  const ring = (s, k) => Array.from({ length: 11 }, (_, i) => { const w = (i / 5 - 1) * k; return put(point(s + point(s, 0)[2] * .34 * (1 - w * w), w)); }).join('L');   // bent, like a ring round a tube
  let bands = ''; for (let s = -10, w; s < all - 16; s += w * 1.92) { w = Math.max(11, point(s, 0)[2] * .44); bands += `M${ring(s, 1)}L${ring(s + w, -1)}Z`; }
  return `<svg class="leg" viewBox="50 -110 350 570" aria-hidden="true" focusable="false"><path fill="#0a0a0a" stroke="#0a0a0a" stroke-width="7" d="M${side(1)}L${side(-1)}Z"/><path fill="#fff" d="${bands}"/><path fill="#fff" stroke="#0a0a0a" stroke-width="7" d="M85 390H171L188 449Q190 457 181 457H66Q55 457 58 446Z"/></svg>`;
}
// the edge between the face with the star and the footer
const smile = '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path fill="#0a0a0a" d="M0-20Q50 156 100-20V8Q50 192 0 8Z"/><path fill="#fff" d="M0 0Q50 178 100 0V8Q50 192 0 8Z"/><path fill="#ffb547" d="M0 8Q50 192 100 8V101H0Z"/></svg>';

export async function build({ out: DIST = OUT, v1 = process.env.V1_URL } = {}) {
  // The build empties its folder first, so it only takes a folder that is new, empty, or an earlier build of this page. It knows one by three files. They are there from first to last, so a build that was cut short is known too
  const signs = ['app.js', 'licences.txt', 'index.html'], inside = fs.existsSync(DIST) ? fs.readdirSync(DIST) : []; if (inside.length && !signs.every((f) => inside.includes(f))) throw new Error(`${DIST} is not empty, and it does not look like an earlier build of this page. Nothing was built, and nothing in it has changed.`);
  v1 = otherSite(v1); fs.mkdirSync(DIST, { recursive: true }); for (const f of signs) fs.writeFileSync(path.join(DIST, f), ''); for (const f of inside) if (!signs.includes(f)) fs.rmSync(path.join(DIST, f), { recursive: true });
  for (const d of ['vendor', 'fonts', 'assets', 'stills']) if (fs.existsSync(path.join(SRC, d))) fs.cpSync(path.join(SRC, d), path.join(DIST, d), { recursive: true, filter: (f) => !f.endsWith('places.css') && path.basename(f) !== 'github' });
  for (const f of ['share.png', 'licences.txt']) if (fs.existsSync(path.join(SRC, f))) fs.copyFileSync(path.join(SRC, f), path.join(DIST, f));
  await bundle({ entryPoints: [path.join(SRC, 'js/main.js')], bundle: true, minify: true, format: 'iife', target: TARGET, outfile: path.join(DIST, 'app.js'), legalComments: 'none' });
  const places = path.join(SRC, 'stills/places.css');
  const css = await transform(menu(tall(fs.readFileSync(path.join(SRC, 'style.css'), 'utf8')), MENU(v1)).replaceAll('/*wave*/', WAVE()).replace('/*places*/', () => (fs.existsSync(places) ? fs.readFileSync(places, 'utf8') : '')).replace(/\(--(tall|short|low)\)/g, (_, shape) => SHAPES[shape]), { loader: 'css', minify: true, target: TARGET });
  fs.writeFileSync(path.join(DIST, 'style.css'), css.code);
  const html = fs.readFileSync(path.join(SRC, 'index.html'), 'utf8').replace(/<!--pic (\w+) (.*?)-->/g, (_, id, alt) => picture(id, alt)).replace('<!--smile-->', smile).replace('<!--leg-->', leg).replace('<!--eyes-->', eyes).replace(/<!--eye-->/g, eye).replace('<!--github-->', github).replace('<!--logo-->', logo(v1)).replace('<!--switch-->', () => switcher(v1)).replace('<!--lids-->', v1 ? lids : '').replace(/<!--star-->/g, star).replace(/^\s*\n/gm, '');
  fs.writeFileSync(path.join(DIST, 'index.html'), html);
  return DIST;
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const DIST = await build(process.argv[2] && { out: path.resolve(process.argv[2]) }).catch((e) => { console.error(e.message); process.exit(1); }); let all = 0;
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => { const p = path.join(d, e.name); if (e.isDirectory()) walk(p); else all += fs.statSync(p).size; });
  walk(DIST); console.log(`Built ${path.basename(DIST)}/ (${Math.round(all / 1024)} KB in all, app.js ${Math.round(fs.statSync(path.join(DIST, 'app.js')).size / 1024)} KB)`);
  console.log(process.env.V1_URL ? 'V1_URL is set, so the header has the switch between v1 and v2.' : 'V1_URL is not set, so the page has no switch between v1 and v2.');
}
