// npm run check: tests the built page in dist/ and writes checks/results.json. The timing checks run last and alone, so nothing else can slow them.
import fs from 'node:fs';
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
import { checkSpeed } from './speed.mjs';
import { checkSmooth } from './smooth.mjs';

const OUT = new URL('./results.json', import.meta.url), results = [], began = Date.now();
if (!fs.existsSync(new URL('../dist/index.html', import.meta.url))) { console.error('There is no dist/ yet. Run: npm run build'); process.exit(1); }
const site = await serve({ host: '127.0.0.1', port: 0 });
const run = async (name, check) => {
  const t = Date.now(), late = new Promise((_, no) => setTimeout(() => no(new Error('it was not done after five minutes')), 3e5).unref()); let r; try { r = await Promise.race([check(), late]); } catch (e) { r = { name, pass: false, problems: [{ rule: 'the check itself stopped', text: String(e.message || e).split('\n')[0] }] }; }
  results.push({ ...r, seconds: +((Date.now() - t) / 1000).toFixed(1) }); console.log(`${r.pass ? 'PASS' : 'FAIL'}  ${name}`);
  if (!r.pass) console.log(JSON.stringify(r.problems.slice(0, 12), null, 2) + (r.problems.length > 12 ? `\n... ${r.problems.length} in all` : ''));
};
const apart = async (name, check) => run(name, async () => { const browser = await start(); try { return await check(browser, site.url); } finally { await browser.close(); } });

await run('Files', checkFiles); await run('Words', checkWords); await run('Engine', checkEngine);
await Promise.all([apart('Console', checkConsole), apart('Layout', checkLayout), apart('Access', checkAccess), apart('No JavaScript', checkNoScript), apart('First screen', checkFirst)]);
await apart('One thing at a time', checkSingle);
await apart('Contrast', checkContrast);
await run('Speed', () => checkSpeed(site.url));
await apart('Smoothness', checkSmooth);
await site.close();

const pass = results.every((r) => r.pass);
fs.writeFileSync(OUT, JSON.stringify({ pass, when: new Date().toISOString(), seconds: Math.round((Date.now() - began) / 1000), results }, null, 2) + '\n');
// The report is a file in this folder too, so it has to follow the same rule.
if (!checkFiles().pass) { console.log('FAIL  results.json breaks the file rule'); process.exit(1); }
console.log(pass ? 'All passed.' : 'Something failed.'); process.exit(pass ? 0 : 1);
