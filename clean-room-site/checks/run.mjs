// npm run check: tests the built page in dist/ and writes checks/results.json. Then it tests the same page of the other kind:
// with the switch between v1 and v2 when dist/ has none, and without it when dist/ has one. That one is built in a folder of its own, and dist/ stays as it is.
// The timing checks run last and alone, so nothing else can slow them.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { serve } from '../scripts/preview.mjs';
import { start } from './browser.mjs';
import { checkFiles } from './files.mjs';
import { checkWords } from './words.mjs';
import { checkEngine } from './engine.mjs';
import { checkConsole } from './console.mjs';
import { checkLayout } from './layout.mjs';
import { checkAccess } from './access.mjs';
import { checkFirst } from './first.mjs';
import { checkSingle } from './single.mjs';
import { checkNoScript } from './nojs.mjs';
import { checkContrast } from './contrast.mjs';
import { checkApps } from './apps.mjs';
import { checkCopy } from './copy.mjs';
import { checkLinks } from './links.mjs';
import { checkSwitch, otherSide, run as buildAs } from './switch.mjs';
import { checkBar } from './bar.mjs';
import { checkMenu } from './menu.mjs';
import { checkSpeed } from './speed.mjs';
import { checkSmooth } from './smooth.mjs';

const DIST = fileURLToPath(new URL('../dist/', import.meta.url)), OUT = new URL('./results.json', import.meta.url), began = Date.now(), pages = [];
if (!fs.existsSync(path.join(DIST, 'index.html'))) { console.error('There is no dist/ yet. Run: npm run build'); process.exit(1); }
const other = await otherSide(), has = (dist) => /class="switch"/.test(fs.readFileSync(path.join(dist, 'index.html'), 'utf8')), twin = await buildAs(has(DIST) ? undefined : other.url, 'the-other-kind');
if (twin.code) { console.error(twin.wrong); process.exit(1); }

for (const dist of [DIST, twin.dist]) {
  const page = `${dist === DIST ? 'dist/' : 'the same page'}, ${has(dist) ? 'with' : 'without'} the switch`, results = [], site = await serve({ host: '127.0.0.1', port: 0, root: dist }); pages.push({ page, results }); console.log(`\n${page}`);
  const run = async (name, check) => {
    const t = Date.now(), late = new Promise((_, no) => setTimeout(() => no(new Error('it was not done after ten minutes')), 6e5).unref()); let r; try { r = await Promise.race([check(), late]); } catch (e) { r = { name, pass: false, problems: [{ rule: 'the check itself stopped', text: String(e.message || e).split('\n')[0] }] }; }
    results.push({ ...r, seconds: +((Date.now() - t) / 1000).toFixed(1) }); console.log(`${r.pass ? 'PASS' : 'FAIL'}  ${name}`);
    if (!r.pass) console.log(JSON.stringify(r.problems.slice(0, 12), null, 2) + (r.problems.length > 12 ? `\n... ${r.problems.length} in all` : ''));
  };
  const apart = async (name, check) => run(name, async () => { const browser = await start(); try { return await check(browser, site.url, dist); } finally { await browser.close(); } });

  if (dist === DIST) await run('Files', checkFiles); await run('Words', () => checkWords(dist)); await run('Engine', () => checkEngine(dist));
  await Promise.all([apart('Console', checkConsole), apart('Layout', checkLayout), apart('No JavaScript', checkNoScript), apart('First screen', checkFirst)]);
  await Promise.all([apart('Access', checkAccess), apart('AI apps', checkApps), apart('Links out', checkLinks)]);
  await apart('The bar', checkBar); await apart('The menu', checkMenu);
  await apart('The line to copy', checkCopy); await apart('The switch', checkSwitch);
  await apart('One thing at a time', checkSingle);
  await apart('Contrast', (browser, url) => checkContrast(browser, url));
  await run('Speed', () => checkSpeed(site.url));
  await apart('Smoothness', (browser, url) => checkSmooth(browser, url));
  await site.close();
}
await other.close();

const pass = pages.every((p) => p.results.every((r) => r.pass));
fs.writeFileSync(OUT, JSON.stringify({ pass, when: new Date().toISOString(), seconds: Math.round((Date.now() - began) / 1000), pages }, null, 2) + '\n');
// The report is a file in this folder too, so it has to follow the same rule.
if (!checkFiles().pass) { console.log('FAIL  results.json breaks the file rule'); process.exit(1); }
console.log(pass ? '\nAll passed.' : '\nSomething failed.'); process.exit(pass ? 0 : 1);
