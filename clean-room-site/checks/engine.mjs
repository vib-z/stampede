// The two ScrollCraft files ship exactly as they came.
import fs from 'node:fs'; import { createHash } from 'node:crypto';
const SUMS = { 'scrollcraft.js': 'cf038048d4f592584b633ff28012fdfbf258064659a43627a738b56cd06cb7e8', 'scrollcraft.css': 'e19eb3aa73b0944626ca56e6e427c76f44753481e04d60f4bac20e8cf1d7758a' };
export function checkEngine() {
  const found = Object.fromEntries(Object.keys(SUMS).map((f) => [f, createHash('sha256').update(fs.readFileSync(new URL('../dist/vendor/' + f, import.meta.url))).digest('hex')]));
  const problems = Object.keys(SUMS).filter((f) => found[f] !== SUMS[f]).map((f) => ({ file: f, found: found[f] }));
  const page = fs.readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8'); if (!/ScrollCraft by Nate Herk, nateherkai\/scroll-craft, MIT/.test(page)) problems.push({ rule: 'licence line is missing' });
  if (!fs.readFileSync(new URL('../dist/licences.txt', import.meta.url), 'utf8').includes('\nCopyright (c) 2026 Nate Herk\n')) problems.push({ rule: 'copyright line is not word for word' });
  return { name: 'Engine', pass: !problems.length, sums: found, problems };
}
