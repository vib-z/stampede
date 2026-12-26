// House rule for every file in this folder, comments and package files included:
//   1. no long dashes
//   2. no paths from the computer it was built on
//   3. no AI version names
//   4. not the name of the app that Stampede no longer works with. In small letters it is a word of CSS, and that may stay
// The patterns are put together from pieces, so this file passes its own check.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SKIP = new Set(['node_modules', '.git']);

const LONG_DASH = /[\u2012-\u2015\u2E3A\u2E3B]|&[mn]dash;|&#(?:x201[2-5]|821[0-3]);/i;
const AI_VERSION = new RegExp(
  '\\b(?:claude|opus|sonnet|haiku|fable|gpt|gemini|grok|llama|mistral|codex)' +
  '(?:[\\s_-]+(?:opus|sonnet|haiku|fable|code))?[\\s_-]*v?\\d', 'i');
const GONE = new RegExp('\\bCur' + 'sor\\b');
const slash = (...parts) => ['', ...parts, ''].join('/');
const LOCAL_PATHS = [
  slash('Users'), slash('home'), slash('private', 'tmp'), slash('var', 'folders'),
  os.homedir(), path.dirname(ROOT), 'file:' + '//' + '/',
];

function* walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(entry.name)) continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(full);
    else if (entry.isFile()) yield full;
  }
}

export function checkFiles(root = ROOT) {
  const problems = [];
  let count = 0;
  for (const file of walk(root)) {
    count++;
    const name = path.relative(root, file);
    const bytes = fs.readFileSync(file);
    const isText = !bytes.subarray(0, 8000).includes(0);
    if (!isText) {
      // Pictures and fonts: only a leaked path can hide in there.
      for (const p of LOCAL_PATHS) if (bytes.includes(p)) problems.push({ file: name, rule: 'local path' });
      continue;
    }
    bytes.toString('utf8').split('\n').forEach((line, i) => {
      const at = { file: name, line: i + 1 };
      if (LONG_DASH.test(line)) problems.push({ ...at, rule: 'long dash' });
      if (LOCAL_PATHS.some((p) => line.includes(p))) problems.push({ ...at, rule: 'local path' });
      if (GONE.test(line)) problems.push({ ...at, rule: 'an app that is gone' });
      const hit = line.match(AI_VERSION);
      if (hit) problems.push({ ...at, rule: 'AI version name', found: hit[0] });
    });
  }
  return { name: 'Files', pass: problems.length === 0, files: count, problems };
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const result = checkFiles();
  console.log(JSON.stringify(result, null, 2));
  process.exit(result.pass ? 0 : 1);
}
