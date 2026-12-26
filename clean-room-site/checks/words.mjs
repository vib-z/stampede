// The words of the built page, measured. Reads the files in dist/, so it needs no browser.
// The rules hold for every word that a reader sees or hears: also for the labels, the words in the tab and in a shared link, and what the script says.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';
const DIST = fileURLToPath(new URL('../dist/', import.meta.url)), file = (dist, name) => fs.readFileSync(path.join(dist, name), 'utf8');
const plain = (s) => s.replace(/<!--[\s\S]*?-->/g, '').replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&nbsp;/g, ' ').replace(/&#39;|&rsquo;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ').trim();
const BANNED = ['agents?', 'multi-?agent', 'orchestrat\\w*', 'fleets?', 'swarms?', 'workers?', 'panes?', 'cli', 'command[ -]lines?', 'repos?', 'repositor(?:y|ies)', 'branch(?:es)?', 'commits?', 'committed', 'merg(?:e|es|ed|ing)', 'pull requests?', 'push(?:es|ed|ing)?', 'deploy\\w*', 'gat(?:e|es|ed)', 'hooks?', 'back-?ends?', 'work-?flows?', 'pipelines?', 'automat\\w*', 'autonomous\\w*', 'parallel', 'models?', 'llms?', 'prompts?', 'contexts?', 'tokens?', 'plug-?ins?', 'frameworks?', 'platforms?', 'solutions?', 'seamless\\w*', 'effortless\\w*', 'powerful', 'robust', 'leverag\\w*', 'streamlin\\w*', 'supercharg\\w*', 'unlock\\w*', 'unleash\\w*', 'empower\\w*', 'transform\\w*', 'elevat\\w*', 'boost\\w*', 'next-level', 'cutting-edge', 'game-chang\\w*', 'magic\\w*', 'ai-powered', '10x',
  'sub-?agents?', 'terminals?', 'threads?', 'sessions?', 'instances?', 'impossible', 'guarantee\\w*', 'safe(?:ly|ty)?', 'secur\\w*', 'private\\w*', 'never', 'windows', 'anything online', 'into your files',
  'cursor', 'everything', '(?:every|any) ai app', 'minutes?', 'seconds?', 'instant\\w*', 'one (?:click|press)'];   // the second pass: no such app any more, and no big promises about the setup
const US = /\b(?:colors?|organi[z]e\w*|licensed? under|license|centers?|favorites?|behaviors?|canceled|gray)\b/i;

export function readPage(html = file(DIST, 'index.html')) {
  const all = html.slice(html.indexOf('<body')).replace(/<script[\s\S]*?<\/script>|<svg[\s\S]*?<\/svg>/g, ''), bar = /<header class="top">([\s\S]*?)<\/header>/.exec(all)?.[1] || '', body = all.replace(bar, ''), blocks = [];
  let part = 'header';
  // the bar and its menu: each word in it stands in a <b>, and the two names of the switch, a long and a short one, in an <i>
  const inBar = () => { for (const m of bar.matchAll(/<i>([^<]+)<\/i>|<a\b([^>]*)>|<b>([\s\S]*?)<\/b>/g)) { if (m[2] !== undefined) { link = /href="(http[^"]*)"/.exec(/class="hub"/.test(m[2]) ? m[2] : '')?.[1]; continue; } blocks.push({ part, tag: 'bar', text: plain(m[1] ?? m[3]), link }); link = undefined; } }; let link;
  for (const m of body.matchAll(/<(section|footer|header)\b(?:[^>]*?\bid="(\w+)")?[^>]*>|<(h[1-6]|p|li|code|button|small|a)\b([^>]*)>([\s\S]*?)<\/\3>|<img[^>]*?alt="([^"]*)"/g)) {
    if (m[1]) { part = m[2] || m[1]; if (m[1] === 'header') inBar(); continue; }
    if (m[6] !== undefined) { if (m[6]) blocks.push({ part, tag: 'alt', text: m[6] }); continue; }
    let [, , , tag, attrs, inner] = m;
    if (/class="told"/.test(attrs)) continue;
    // a list row that holds other blocks is read piece by piece
    const put = (t, h) => { const text = plain(h); if (text) blocks.push({ part, tag: t, text, link: /href="(http[^"]*)"/.exec(h)?.[1] || (t === 'a' && /href="(http[^"]*)"/.exec(attrs)?.[1]) || undefined, skip: /class="skip"/.test(attrs) || undefined, jump: /href="#start"/.test(attrs) || undefined, later: /class="went"/.test(attrs) || undefined }); };   // later: it only shows after a press, but it counts
    if (/<(?:h[1-6]|p|div|code|button)\b/.test(inner)) { for (const n of inner.matchAll(/<(h[1-6]|p|code|button)\b[^>]*>([\s\S]*?)<\/\1>/g)) put(n[1], n[2]); continue; }
    const small = /<small>([\s\S]*?)<\/small>/.exec(inner); if (small) { put('small', small[1]); inner = inner.replace(small[0], ''); }
    put(tag, inner);
  }
  return blocks;
}
export const sentences = (text) => text.split(/(?<=[.!?:])\s+(?=[A-Z0-9"])/).map((s) => s.trim()).filter(Boolean);
export const words = (text) => text.match(/[A-Za-z0-9][\w.'’~/-]*/g) || [];
export function syllables(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, ''); if (!w) return 1; if (w.length <= 3) return 1;
  const known = { stampede: 2, codex: 2, linux: 2, stompy: 2, hermes: 2, gemini: 3, everyday: 3, asked: 1, project: 2, finished: 2, computer: 3, website: 2, everywhere: 3 }; if (known[w]) return known[w];
  return Math.max(1, (w.replace(/(?:[^laeiouy]es|[^td]ed|[^laeiouy]e)$/, (x) => x[0]).replace(/^y/, '').match(/[aeiouy]{1,2}/g) || []).length);
}

// The sentences that the script can say, from the code as it ships
export const spoken = (js) => [...new Set([...js.matchAll(/(?<=[(,=:?[+])(["`])([A-Z][a-z]+(?:[ .,][^"`{};=]*|\$\{[^}]*\}[^"`{};=]*)*)\1/g)].map((m) => m[2]))];

export function checkWords(dist = DIST) {
  const html = file(dist, 'index.html'), says = spoken(file(dist, 'app.js')), blocks = readPage(html), problems = [], shown = blocks.filter((b) => !['alt', 'code', 'bar'].includes(b.tag) && !b.skip), all = shown.flatMap((b) => words(b.text)), bar = blocks.filter((b) => b.tag === 'bar').flatMap((b) => words(b.text));
  const prose = shown.filter((b) => /^(h\d|p|li)$/.test(b.tag)).flatMap((b) => sentences(b.text)).map((s) => ({ s, n: words(s).length })), long = prose.reduce((a, b) => (b.n > a.n ? b : a));
  const count = prose.reduce((a, b) => a + b.n, 0), average = count / prose.length, syl = prose.flatMap((p) => words(p.s)).reduce((a, w) => a + syllables(w), 0), grade = .39 * average + 11.8 * syl / count - 15.59;
  prose.filter((p) => p.n > 14).forEach((p) => problems.push({ rule: 'sentence over 14 words', text: p.s, words: p.n }));
  if (average > 9) problems.push({ rule: 'average over 9 words', average }); if (grade > 5) problems.push({ rule: 'reading grade over 5', grade });
  if (all.length < 250 || all.length > 400) problems.push({ rule: 'page is not 250 to 400 words', words: all.length });
  if (bar.length < 10 || bar.length > 25) problems.push({ rule: 'the bar and its menu should have 25 words at most, and this check should find them', words: bar });
  const hidden = [...html.matchAll(/<title>([^<]*)|(?:content|aria-label|title|placeholder|alt)="([^"]+)"/g)].map((m) => m[1] || m[2]).concat(says).map((text) => ({ part: 'hidden', tag: 'heard', text }));
  if (says.length < 4) problems.push({ rule: 'this check no longer finds what the script says', found: says });
  for (const b of [...blocks.filter((b) => b.tag !== 'code'), ...hidden]) {
    for (const w of BANNED) { const hit = new RegExp(`(?<![\\w-])(?:${w})(?![\\w-])`, 'i').exec(b.text); if (hit) problems.push({ rule: 'word not allowed', word: hit[0], text: b.text }); }
    if (/[\u2012-\u2015]/.test(b.text)) problems.push({ rule: 'long dash', text: b.text });
    if (US.test(b.text)) problems.push({ rule: 'not British spelling', text: b.text });
  }
  return { name: 'Words', pass: !problems.length, words: all.length, inTheBar: bar.length, heardOnly: hidden.length, sentences: prose.length, longest: { words: long.n, text: long.s }, average: +average.toFixed(2), grade: +grade.toFixed(2), problems };
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  if (process.argv[2] === '--text') { let part = ''; for (const b of readPage(file(process.argv[3] || DIST, 'index.html'))) { if (b.tag === 'alt' || b.skip) continue; if (b.part !== part) { console.log(''); part = b.part; } console.log(({ h1: '# ', h2: '## ', h3: '### ', button: '[button] ', code: '    ', li: '- ', small: '(label) ', a: '[button] ' }[b.tag] || '') + b.text + (b.link ? ` (link: ${b.link})` : '')); } }
  else { const r = checkWords(process.argv[2]); console.log(JSON.stringify(r, null, 2)); process.exit(r.pass ? 0 : 1); }
}
