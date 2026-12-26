// npm run build: writes the finished page to dist/. Needs no browser and no network.
import { build as bundle, transform } from 'esbuild';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url)), SRC = path.join(HERE, '../src'), DIST = path.join(HERE, '../dist');
const TARGET = ['chrome100', 'firefox100', 'safari15.4'];

// Which still pictures and which still layout a window gets. An upright phone gets the tall ones, and a short one a first picture that is short enough
// to have the whole main heading on its first screen. A phone on its side gets the low ones, as high as its screen. All others get the wide ones.
const UPRIGHT = '(max-width: 700px) and (orientation: portrait)';
export const SHAPES = { tall: UPRIGHT, short: UPRIGHT + ' and (min-aspect-ratio: 13/25)', low: '(max-height: 499px) and (min-width: 740px) and (min-aspect-ratio: 19/10)' };

// "@tall { rules }" becomes the same rules twice: tall still pages, and upright live ones.
function tall(css) {
  const at = css.indexOf('@tall {'); if (at < 0) return css;
  let depth = 0, end = at; for (let i = css.indexOf('{', at); i < css.length; i++) { if (css[i] === '{') depth++; if (css[i] === '}' && !--depth) { end = i; break; } }
  const body = css.slice(css.indexOf('{', at) + 1, end), split = (s) => { const out = ['']; let d = 0; for (const c of s) { if (c === '(') d++; if (c === ')') d--; if (c === ',' && !d) out.push(''); else out[out.length - 1] += c; } return out; };
  const under = (root) => body.replace(/([^{}]+)\{([^{}]*)\}/g, (_, sel, rules) => split(sel).map((s) => s.trim() === ':root' ? root : `:where(${root}) ${s.trim()}`).join(',') + `{${rules}}`);
  return css.slice(0, at) + `@media ${SHAPES.tall} {${under('html:not(.live)')}}\n@media (max-aspect-ratio: 9/10) {${under('html.live')}}` + tall(css.slice(end + 1));
}

const picture = (id, alt) => `<picture class="pic"><source media="${SHAPES.low}" srcset="stills/${id}-low.webp" width="2160" height="998">${id === 'open' ? `<source media="${SHAPES.short}" srcset="stills/open-short.webp" width="1170" height="1725">` : ''}<source media="${SHAPES.tall}" srcset="stills/${id}-tall.webp" width="1170" height="2340"><img src="stills/${id}-wide.webp" width="2160" height="1350" alt="${alt}" loading="lazy" decoding="async"${id === 'open' ? ' fetchpriority="high"' : ''}></picture>`;
const lid = '<svg class="lid" viewBox="0 0 1440 190" preserveAspectRatio="xMidYMin slice" aria-hidden="true" focusable="false"><rect x="560" y="40" width="320" height="112" rx="46" fill="#0a0a0a"/><path d="M0 0H1440V14Q720 210 0 14Z" fill="#0a0a0a"/><path d="M0 14Q720 210 1440 14Q720 178 0 14Z" fill="#fff"/></svg>';

export async function build() {
  fs.rmSync(DIST, { recursive: true, force: true }); fs.mkdirSync(DIST, { recursive: true });
  for (const d of ['vendor', 'fonts', 'assets', 'stills']) if (fs.existsSync(path.join(SRC, d))) fs.cpSync(path.join(SRC, d), path.join(DIST, d), { recursive: true, filter: (f) => !f.endsWith('places.css') });
  for (const f of ['share.png', 'licences.txt']) if (fs.existsSync(path.join(SRC, f))) fs.copyFileSync(path.join(SRC, f), path.join(DIST, f));
  await bundle({ entryPoints: [path.join(SRC, 'js/main.js')], bundle: true, minify: true, format: 'iife', target: TARGET, outfile: path.join(DIST, 'app.js'), legalComments: 'none' });
  const places = path.join(SRC, 'stills/places.css');
  const css = await transform(tall(fs.readFileSync(path.join(SRC, 'style.css'), 'utf8')).replace('/*places*/', () => (fs.existsSync(places) ? fs.readFileSync(places, 'utf8') : '')).replace(/\(--(tall|short|low)\)/g, (_, shape) => SHAPES[shape]), { loader: 'css', minify: true, target: TARGET });
  fs.writeFileSync(path.join(DIST, 'style.css'), css.code);
  const html = fs.readFileSync(path.join(SRC, 'index.html'), 'utf8').replace(/<!--pic (\w+) (.*?)-->/g, (_, id, alt) => picture(id, alt)).replace('<!--lid-->', lid);
  fs.writeFileSync(path.join(DIST, 'index.html'), html);
  return DIST;
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  await build(); let all = 0;
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => { const p = path.join(d, e.name); if (e.isDirectory()) walk(p); else all += fs.statSync(p).size; });
  walk(DIST); console.log(`Built dist/ (${Math.round(all / 1024)} KB in all, app.js ${Math.round(fs.statSync(path.join(DIST, 'app.js')).size / 1024)} KB)`);
}
