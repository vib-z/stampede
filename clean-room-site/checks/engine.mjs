// The two ScrollCraft files ship exactly as they came, and everyone whose work is on the page is named.
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto';
const SUMS = { 'scrollcraft.js': 'cf038048d4f592584b633ff28012fdfbf258064659a43627a738b56cd06cb7e8', 'scrollcraft.css': 'e19eb3aa73b0944626ca56e6e427c76f44753481e04d60f4bac20e8cf1d7758a' };
export function checkEngine(dist) {
  const found = Object.fromEntries(Object.keys(SUMS).map((f) => [f, createHash('sha256').update(fs.readFileSync(path.join(dist, 'vendor', f))).digest('hex')]));
  const problems = Object.keys(SUMS).filter((f) => found[f] !== SUMS[f]).map((f) => ({ file: f, found: found[f] }));
  const page = fs.readFileSync(path.join(dist, 'index.html'), 'utf8'); if (!/ScrollCraft by Nate Herk, nateherkai\/scroll-craft, MIT/.test(page)) problems.push({ rule: 'licence line is missing' });
  const credits = fs.readFileSync(path.join(dist, 'licences.txt'), 'utf8'); if (!credits.includes('\nCopyright (c) 2026 Nate Herk\n')) problems.push({ rule: 'copyright line is not word for word' });
  // the pictures of the AI apps: where they come from, whose they are, and the MIT licence of Lobe Icons
  for (const line of ['\nCopyright (c) 2023 LobeHub\n', 'https://herdr.dev/assets/agent-icons/', 'gemini.svg from Lobe Icons', 'https://github.com/lobehub/lobe-icons', 'belong to their owners']) if (!credits.includes(line)) problems.push({ rule: 'a credit for the app pictures is missing', line: line.trim() });
  // GitHub's mark in the bar: the MIT licence of Octicons, and whose mark it is
  for (const line of ['\nCopyright (c) 2026 GitHub Inc.\n', 'mark-github-24.svg from @primer/octicons', 'trademark of GitHub, Inc.']) if (!credits.includes(line)) problems.push({ rule: 'a credit for GitHub’s mark is missing', line: line.trim() });
  if ((credits.match(/Permission is hereby granted, free of charge, to any person obtaining a copy of this software/g) || []).length !== 3) problems.push({ rule: 'the MIT licence should be there three times, for ScrollCraft, for Lobe Icons and for Octicons' });
  return { name: 'Engine', pass: !problems.length, sums: found, problems };
}
