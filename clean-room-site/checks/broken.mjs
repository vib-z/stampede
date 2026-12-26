// npm run check:broken: shows that the tests of the new parts can fail. Each line below breaks one thing on purpose, in a copy of the page in dist/,
// and the test has to stop at that very fault. On the page as it is the same tests pass, and that is looked at first. dist/ stays as it is.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { serve } from '../scripts/preview.mjs'; import { start } from './browser.mjs';
import { checkFiles } from './files.mjs'; import { checkWords } from './words.mjs'; import { checkEngine } from './engine.mjs'; import { checkAccess } from './access.mjs';
import { checkApps } from './apps.mjs'; import { checkCopy } from './copy.mjs'; import { checkLinks } from './links.mjs'; import { checkSwitch, otherSide, run as buildAs } from './switch.mjs'; import { checkBar } from './bar.mjs'; import { checkFirst } from './first.mjs'; import { checkMenu } from './menu.mjs'; import { checkContrast } from './contrast.mjs';
const CACHE = fileURLToPath(new URL('../node_modules/.cache/check/broken/', import.meta.url)), ROOT = fileURLToPath(new URL('../', import.meta.url)), GONE = 'Cur' + 'sor';   // the app that is gone, in two pieces, because no file here may name it
const html = (...swaps) => ({ 'index.html': swaps }), css = (rules) => ({ 'style.css': [[/$/, rules]] }), js = (...swaps) => ({ 'app.js': swaps }), script = (code) => html(['</body>', `<script>${code}</script></body>`]);
const words = { name: 'Words', of: (p) => checkWords(p.dist) }, engine = { name: 'Engine', of: (p) => checkEngine(p.dist) };
const page = (name, check, only) => ({ name, only, of: async (p, more) => { const b = await start(); try { return await check(b, p.url, p.dist, { only: only && new RegExp(only), ...more }); } finally { await b.close(); } } });
const still = page('AI apps', checkApps, '1440x900 still'), moving = page('AI apps', checkApps, '1440x900 moving'), white = page('AI apps', checkApps, '1440x900 light'), copy = page('The line to copy', checkCopy, '640x400'), links = page('Links out', checkLinks, '1440x900 still'), plain = page('Links out', checkLinks, '1440x900 no Java'), access = page('Access', checkAccess), first = page('First screen', checkFirst);
const way = (only) => page('The switch', checkSwitch, only), bar = (only) => page('The bar', checkBar, only), menu = (only) => page('The menu', checkMenu, only), at = 'href="https://github.com/vib-z/stampede" target="_blank"', stompy = 'https://x.ai/bot/_mNMq-0M5aA02AQMNOHTy', image = (id) => `<img src="assets/apps/${id}.svg" width="24" height="24" alt="">`, V1 = /(<nav class="switch"[^>]*><span><i>Website<\/i><i>Site<\/i><\/span><a) href="([^"]*)"/;
const CASES = [
  // no trace of the app that is gone, and no more than 400 words
  ['the app that is gone, in a sentence', words, 'word not allowed', html(['such as a website.', `such as ${GONE}.`])],
  ['the app that is gone, in the words for a picture', words, 'word not allowed', html(['Each one carries an AI app.', `Each one carries ${GONE}.`])],
  ['the app that is gone, read aloud for one of the eight', words, 'word not allowed', html(['gemini.svg" width="24" height="24" alt=""', `gemini.svg" width="24" height="24" alt="${GONE}"`])],
  ['the app that is gone, said by the script after Copy', words, 'word not allowed', js(['Now paste it into your AI app.', `Now paste it into ${GONE}.`])],
  ['the app that is gone, in a line of code', { name: 'Files', of: (p) => checkFiles(p.dist) }, 'an app that is gone', js([/$/, `\n// works with ${GONE}\n`])],
  ['a big promise about the setup', words, 'word not allowed', html(['Put it where you type.', 'It does everything for you.'])],
  ['more than 400 words', words, '250 to 400 words', html(['Put it where you type.', 'Put it where you type, and then wait for a little while.'])],
  ['on a small phone the page gets longer than fourteen screens', first, 'longer than 14 screens', css('.foot{padding-bottom:180px!important}')],
  // the pictures of the AI apps
  ['one of the eight is not there', still, 'not all eight', html([`<li>${image('kimi')}<span>Kimi</span></li>`, ''])],
  ['a name is not right', still, 'not all eight', html(['<span>OpenCode</span>', '<span>Open Code</span>'])],
  ['two names have changed places', still, 'wrong name', html([/Hermes<\/span>([^]*?)Kimi<\/span>/, 'Kimi</span>$1Hermes</span>'])],
  ['the pictures have a tint', still, 'does not look as it came', css('.apps img{filter:sepia(.4)}')],
  ['the pictures glow', moving, 'does not look as it came', css('.apps img{filter:drop-shadow(0 0 5px #ffb547)}')],
  ['the pictures have an outline', still, 'does not look as it came', css('.apps img{outline:2px solid #ffb547}')],
  ['a picture is squeezed', moving, 'does not look as it came', css('.apps li:nth-child(3) img{scale:1 .86}')],
  ['the pictures are not sharp', still, 'does not look as it came', css('.apps img{filter:blur(1px)}')],
  ['a white picture lies on white', still, 'hard to see', css('.apps li:last-child{background:#fff!important}')],
  ['a block is half under the header', still, 'not in full view', css('.apps li:nth-child(2){translate:0 -70px}')],
  ['the pictures are only a row of small logos', still, 'too small', css('.apps img{width:28px!important;height:28px!important;margin:0!important}')],
  ['the eight come late', still, 'not in the first three screens', html([/(<section class="beat who"[^]*?<\/section>)([^]*?)(<section class="beat stop)/, '$2$1$3'])],
  ['one that cannot be a helper is in a box', still, 'cannot be a helper', html([`${image('codex')}Codex</span> Updates`, `${image('gemini')}Gemini</span> Updates`])],
  ['the AI that did the work checks it too', moving, 'is the one that did the work', html([`data-tag="check">${image('codex')}<span>Codex`, `data-tag="check">${image('claude')}<span>Claude Code`])],
  ['a screen reader says each name twice', still, 'says the name twice', html(['hermes.svg" width="24" height="24" alt=""', 'hermes.svg" width="24" height="24" alt="Hermes"'])],
  ['the file of a picture has another colour', still, 'not the one that came', { 'assets/apps/gemini.svg': [[/#[0-9a-f]{6}/i, '#ff00ff']] }],
  ['in high contrast mode the logo is white on white', white, 'the logo cannot be seen', html([/<source media="\(forced-colors: active\) and \(prefers-color-scheme: light\)" srcset="assets\/logo-on-light.svg">/, ''])],
  ['the credit for a picture is gone', engine, 'a credit for the app pictures', { 'licences.txt': [['Copyright (c) 2023 LobeHub', '']] }],
  // the line
  ['one letter of the line is wrong', copy, 'the line on the page is not right', html(['set up Stampede on this computer', 'set up stampede on this computer'])],
  ['the copied text ends with a new line', copy, 'the copied text is not exactly the line', js(['writeText(t)', 'writeText(t+"\\n")'])],
  ['without HTTPS nothing is copied', copy, 'does not say \\\\"Copied', js(['execCommand("copy")', 'execCommand("nothing")'])],
  ['when the browser refuses, nothing is selected', copy, 'the line is not selected', js(['getSelection().selectAllChildren(e)', '0'])],
  ['the page does not say when it is done', copy, 'does not say \\\\"Copied', js(['?"Copied":"Selected"', '?"Copy":"Copy"'])],
  ['the answer on the button is gone too soon to be read', copy, 'for two seconds', js([/(classList\.remove\("done"\),\w+\.textContent=""\}),2600/, '$1,260'])],
  ['a Get Stampede button leads to the old address', copy, 'does not lead to the setup part', html(['class="get" href="#start"', 'class="get" href="#get"'])],
  // the star, and Stompy
  ['the star leads to another page', links, 'the address is not right', html([`class="hub" ${at}`, 'class="hub" href="https://github.com/vib-z/stampede/stargazers" target="_blank"'])],
  ['the big star opens in the same tab', links, 'does not open one new tab', html([`class="big" ${at}`, 'class="big" href="https://github.com/vib-z/stampede"'])],
  ['the big star waits for its picture first', links, 'holds the press back', script("document.querySelector('.big').addEventListener('click',(e)=>{e.preventDefault();const a=e.currentTarget.href;setTimeout(()=>open(a,'_blank','noopener'),700)})")],
  ['the page asks GitHub how many stars there are', links, 'asked another server for something before a press', script("fetch('https://api.github.com/repos/vib-z/stampede').catch(()=>0)")],
  ['the page shows a number of stars', links, 'counts stars', html(['Stars help people find&nbsp;it.', '2,431 people gave a star.'])],
  ['the page says thank you, as if the reader gave a star', links, 'after a press', script("document.querySelector('.big').addEventListener('click',()=>{document.querySelector('#star h2').textContent='Thank you for your star.'})")],
  ['one letter of Stompy’s address is wrong', links, 'the address is not right', html([stompy, stompy.replace('NOHTy', 'N0HTy')])],
  ['something lies over Stompy’s button', links, 'not free to press', css('.bot{position:relative}.bot::after{content:"";position:absolute;inset:0;z-index:9}')],
  ['Stompy’s button needs JavaScript', plain, 'the address is not right', html([`class="stomp" href="${stompy}"`, `class="stomp" role="button" tabindex="0" onclick="open('${stompy}')"`])],
  ['a pop-up asks first', links, 'a pop-up opens', script("document.querySelector('.stomp').addEventListener('click',(e)=>{if(!confirm('Leave?'))e.preventDefault()})")],
  // the switch
  ['v1 opens in a new tab', way('^mouse$'), 'does not open in the same tab', html([V1, '$1 target="_blank" href="$2"']), 'with'],
  ['v1 opens only with JavaScript', way('^mouse, no Java'), 'not a plain link to another page', html([V1, '$1 onclick="location=\'$2\'" href="#top"']), 'with'],
  ['after Back the page is still shut', way('^mouse, the page is kept as it was$'), 'after Back the page is still shut', js(['addEventListener("pagehide"', 'addEventListener("nothing"'], ['addEventListener("pageshow"', 'addEventListener("nothing"']), 'with'],
  ['the page holds the reader back until its picture is done', way('while it loads'), 'the link does not open at once', script("document.querySelector('.switch a').addEventListener('click',(e)=>{e.preventDefault();const a=e.currentTarget.href;setTimeout(()=>{location=a},600)})"), 'with'],
  ['the page shuts for a reader who wants less motion too', way('while it loads'), 'who wants less motion', css('.lids{display:block!important}'), 'with'],
  ['nothing shows that v2 is on', way('sizes'), 'v2 should be on', html(['<div aria-current="page">', '<div>']), 'with'],
  ['v1 and v2 could be versions of Stampede', way('sizes'), 'nothing says that it switches the website', html(['<span><i>Website</i><i>Site</i></span>', '<span>Version</span>']), 'with'],
  ['the switch does not fit at 320 wide', way('sizes'), 'lie over each other|does not fit', css('.switch a,.switch div{width:84px!important}'), 'with'],
  ['without an address there is a gap where the switch was', way('sizes'), 'an empty place in the header', html([/(<a class="get")/, '<nav class="switch" style="width:120px"></nav>$1'])],
  ['a bad address does not stop the build', way('the build'), 'does not stop the build', {}, '', [/const wrong = \(why\) => \{ throw new Error/, 'const wrong = (why) => { (() => 0)']],
  ['a build that was cut short is in the way of the next one', way('the build'), 'cut short, the next one does not come out right', {}, '', ["for (const f of signs) fs.writeFileSync(path.join(DIST, f), '');", "for (const f of signs) fs.rmSync(path.join(DIST, f), { force: true });"]],
  ['the build does not say that there is no switch', way('the build'), 'does not say in one line', {}, '', ["'V1_URL is not set, so the page has no switch between v1 and v2.'", "''"]],
  // the reviewer's find: the logo in the header was 41 pixels wide on a small phone
  ['the logo is too narrow for a finger at 320 wide', access, 'touch target under 44px', css('.logo{min-width:0!important;padding:0!important}'), 'with'],
  ['in high contrast mode a thick line hides the big star', page('Links out', checkLinks, 'high contrast'), 'the big star cannot be made out.*"without"', css('@media(forced-colors:active){.big .shape{stroke:CanvasText!important}}')],
  ['in high contrast mode the leg stops short of the edge', page('Links out', checkLinks, 'high contrast'), 'the leg does not come in at the edge', css('@media(forced-colors:active){.leg{margin:0!important}}')],
  // the bar, at every width
  ['more than 25 words in the bar and its menu', words, '25 words at most', html(['<b>Which apps</b>', '<b>Which apps can do the work for you, and what each one costs</b>']), 'with'],
  ['the credit for GitHub’s mark is gone', engine, 'a credit for GitHub’s mark', { 'licences.txt': [['Copyright (c) 2026 GitHub Inc.', '']] }],
  ['v1 is too small for a finger on the smallest phones', bar('widths'), 'smaller than 44 pixels.*"to":359', css('@media(max-width:359px){.switch a{width:40px!important}}'), 'with'],
  ['the menu button has no air on phones', bar('widths'), 'no air between two targets', css('.more{margin-left:2px!important}'), 'with'],
  ['the label lies over the eye of v1 at some widths', bar('widths'), 'lie over each other', css('@media(min-width:700px) and (max-width:760px){.switch>span{margin-right:-14px!important}}'), 'with'],
  // two more finds of the reviewer: on small phones the two eyes touched, and a finger that rested on Menu selected the word
  ['the two eyes of the switch touch on small phones', bar('air'), 'the two eyes of the switch touch.*"width":320', css('@media(max-width:389px){.switch .eye{left:-4px;width:calc(100% + 8px)}}'), 'with'],
  ["in a reader's own font the word v2 sticks out of its eye on phones", bar('air'), 'sticks out of its eye.*"width":320', css('.switch b::before{display:none!important}'), 'with'],
  ['with the menu open, the white stripe touches the logo on small phones', bar('air'), 'touches the logo.*"width":320', css('@media(max-width:389px){.more::before{inset-inline:-30px!important;border-width:0 30px!important;border-image-width:0 30px!important}}'), 'with'],
  ['a finger that rests on the menu button selects its word', bar('^looks 390 844 touch$'), 'selects its words.*"thing":"Menu"', css('.more{-webkit-user-select:text!important;user-select:text!important}'), 'with'],
  ['the label of the switch is cut', bar('widths'), 'a word in the bar is cut off', css('.switch>span{width:20px}'), 'with'],
  ['the links come before there is room for them', bar('widths'), 'only the script helps', { 'style.css': [[/max-width:1279px/g, 'max-width:1219px']] }, 'with'],
  ['on phones without the switch the last button stands in the middle', bar('widths'), 'does not begin and end where the words of the page do', css('.top .links+.get.get{margin-left:34px!important}')],
  ['one gap between the links is wider', bar('widths'), 'the gaps between the links are not the same', css('.links a:nth-child(3){margin-left:12px}')],
  ['one word in the bar is bigger', bar('widths'), 'on one line, in one size', css('.get b{font-size:19px}'), 'with'],
  // how it answers
  ['pointed at, a link only turns amber', bar('^looks 1440 900$'), 'the same without colour.*"two":"pointed at"', css('.links a::before{display:none!important}.links a:hover{color:#ffb547!important}'), 'with'],
  ['pressed, v1 looks as if a mouse points at it', bar('^looks 1440 900$'), 'the same without colour.*"thing":"v1","one":"pointed at","two":"pressed"', css('html .top .switch a:active .lid{transform:translateY(-.94px)!important}.switch a:active .crease{transform:scaleY(0)!important}'), 'with'],
  ['a finger on the logo changes nothing', bar('^looks 390 844 touch$'), 'the same without colour.*"thing":"logo"', css('@media(hover:none){.logo:active::before{transform:scaleY(0)!important}.logo:active picture{opacity:1!important}.logo:active .lit{opacity:0!important}}'), 'with'],
  ['the keyboard leaves no mark on a link', bar('^looks 1440 900$'), 'the same without colour.*"two":"reached with the keyboard"', css('.links a:focus-visible{outline-color:transparent!important}'), 'with'],
  ['on white, in high contrast mode, the ring of v1 is hard to see', bar('^looks 1440 900 high contrast, white$'), 'the same without colour.*"thing":"v1","one":"at rest","two":"reached with the keyboard"', css('.top .switch a:focus-visible{outline-color:#ffb547!important}'), 'with'],
  ['pointed at, the words are white on white', bar('^looks 1440 900$'), 'a word in the bar cannot be seen', css('.links a:hover{color:#fff!important}'), 'with'],
  ['pointed at, a link gets wider', bar('^looks 1440 900$'), 'changes its place or its width', css('.links a:hover{padding:0 22px!important}'), 'with'],
  ['GitHub’s mark turns amber', bar('^looks 1440 900$'), 'is not white or black', css('.hub:hover .cat{fill:#ffb547!important}'), 'with'],
  ['GitHub’s mark is turned a little', bar('^looks 1440 900$'), 'does not keep its shape', css('.hub:hover .cat{rotate:9deg}'), 'with'],
  ['an answer takes half a second', bar('^times 1440 900$'), 'takes too long', css('.links a::before{transition-duration:.5s!important}'), 'with'],
  ['an answer waits for a moment first', bar('^times 1440 900$'), 'does not start at once', css('.links a::before{transition-delay:.1s!important}'), 'with'],
  ['the star in the bar twinkles by itself', bar('^times 1440 900$'), 'moves by itself', css('@keyframes twinkle{50%{opacity:.4}}.hub .shape{animation:twinkle 2s infinite}'), 'with'],
  // where you are, and the way there
  ['while the page moves, the bar marks the next part too early', bar('^here 1440 900 no-preference$'), 'the bar shows the wrong part', js(['.T<6.7?"ask"', '.T<5.1?"ask"'])],
  ['in the still version the bar marks nothing on the way up', bar('^here 1440 900 reduce$'), 'the bar shows the wrong part.*"way":"up"', script("let y=0;addEventListener('scroll',()=>{if(scrollY<y)for(const e of document.querySelectorAll('.top [aria-current=true]'))e.removeAttribute('aria-current');y=scrollY})")],
  ['the bar says where you are, but shows nothing', bar('^here 390 844 reduce$'), 'looks as if you are at another part than it says', css('.spots i{background:currentColor!important}')],
  ['a link leads there before the words are whole', bar('^jumps 1440 900 moving$'), 'the words of that part are not whole', js(['stop:7.85', 'stop:7.1'])],
  ['on the way the page races through the stripes', bar('^jumps 1440 900 moving$'), 'races through other parts', js([/(function \w+\(\w\)\{\w+=!0,scrollTo\(\{top:[^}]*behavior:)"instant"/, '$1"smooth"'])],
  ['the address stays the same after a press', bar('^jumps 1440 900 moving$'), 'the address does not change with the press', js([/history\.pushState\(\{part:(\w+)\},"",\w+\.hash\)/, 'history.pushState({part:$1},"")'])],
  ['Back changes the address, but not the place', bar('^jumps 390 844 still$'), 'Back does not lead back', script("history.scrollRestoration='manual'")],
  ['a shared address opens the top of the page', bar('^jumps 390 844 moving$'), 'a shared address does not lead to the words of its part', script("if(location.hash)setTimeout(()=>scrollTo(0,0),500)")],
  ['without JavaScript a link leads past the words', bar('^jumps 1440 900 no JavaScript$'), 'the words of that part are not whole', css('main section{scroll-margin-top:-300px!important}')],
  // the menu
  ['the menu needs JavaScript', menu('^ways 390 844 no JavaScript'), 'one press does not open the menu', html([' popovertarget="menu"', ''])],
  ['Escape does not close the menu', menu('^ways 390 844 moving finger$'), 'the menu does not close.*"by":"Escape"', html(['<div id="menu" popover>', '<div id="menu" popover="manual">'])],
  ['without JavaScript a pick leaves the menu open', menu('^ways 390 844 no JavaScript finger$'), 'the menu does not close.*"by":"Which apps"', html(['<div id="menu" popover></div>', '<div id="menu" popover>'], [/<\/nav>(\s*<a class="get")/, '</nav></div>$1'])],
  ['without JavaScript the menu comes back over the foot of the page', menu('^walk 390 844 no JavaScript$'), 'the keyboard does not reach a link in the foot.*"link":"Herdr"', { 'style.css': [[/:is\(:not\(:focus-within\),:has\(\.skip:focus,\.top:focus-within\)\)/g, ':not(:has(main:focus-within))']] }],
  ['the button does not close the menu', menu('^ways 1000 760 moving mouse$'), 'the menu does not close.*"by":"the button"', html([' popovertarget="menu"', ' popovertarget="menu" popovertargetaction="show"'])],
  ['after a pick the keyboard is somewhere on the page', menu('^ways 390 844 moving finger$'), 'the keyboard is not on the button', js([/setTimeout\((\w+)\),(\w+)\.hash&&/, 'setTimeout(()=>0),$2.hash&&'])],
  ['the open menu has a button that says Menu', menu('^ways 390 844 still finger$'), 'the button does not say what it is', css('.says b{visibility:visible!important}.says b+b{visibility:hidden!important}')],
  ['GitHub is not in the menu', menu('^ways 390 844 still finger$'), 'something is missing in the menu', css('@media(max-width:700px){.links .hub{display:none!important}}')],
  ['the menu opens slowly', menu('^half way 390 844'), 'more than 0.3 seconds to open', css('.links{transition-duration:.6s!important}')],
  ['pressed again half way, the menu first opens to the end', menu('^half way 390 844'), 'does not turn round at once|does not end where it should', script("document.querySelector('.more').addEventListener('click',(e)=>{if(document.querySelector('.links').getAnimations().length)e.preventDefault()},true)")],
  ['the page behind the menu scrolls', menu('^behind 1000 760 moving mouse$'), 'the page behind the menu scrolls', css('html,html.open{overflow:auto!important}')],
  ['the Tab key gets behind the menu', menu('^behind 390 844 moving'), 'the keyboard gets to the page behind the menu', { 'style.css': [[/$/, 'main section>*,.foot{visibility:visible!important}']], 'app.js': [[/\.inert=/, '.title=']] }],
  ['without JavaScript a screen reader reads the page behind the menu', menu('^behind 390 844 no JavaScript'), 'a screen reader gets to the page behind the menu', css('main section>*,.foot{visibility:visible!important}')],
  ['when the window gets wide, the menu stays open', menu('^wider moving$'), 'something of the menu is left hanging', js([/else if\(!(\w+)\.offsetWidth\)\{let/, 'else if(!1){let'])],
  ['with the reader’s own font the words of the menu are cut', menu('^fits 320 640 own font and spacing$'), 'a word in the menu is cut off', css('.links{font-size:52px!important}.links b{white-space:nowrap}')],
  ['on a phone held sideways the menu is too high, and does not scroll', menu('^fits 568 320 own font and spacing$'), 'a word in the menu is cut off', css('.links{overflow:clip!important}.links a{flex-basis:110px!important}')],
  ['two stripes of the menu look the same, pressed or not', menu('^looks 390 844 still finger$'), 'two looks of a stripe are the same', css('.links a:active .lid{transform:none!important}.links a:active :is(.crease,.lashes){transform:none!important}.links a:active .crease{transform:scaleY(0)!important}.links a:active .eye{scale:1!important}')],
  ['the words of the menu are grey', { name: 'Contrast', of: async (p) => { const b = await start(); try { return await checkContrast(b, p.url, { only: 'the menu' }); } finally { await b.close(); } } }, 'the menu, from', css('.links a:nth-child(2) b{color:#777}')],
  ['in the open menu the keyboard leaves no ring', access, 'the focus ring cannot be seen.*', css('.links a:focus-visible>b{outline-color:transparent!important}')],
];
// A copy of a page with one thing changed. What does not change is only linked
let n = 0; function breakIt(from, changes) {
  const to = path.join(CACHE, String(++n).padStart(2, '0')); fs.mkdirSync(to, { recursive: true });
  for (const f of ['index.html', 'style.css', 'app.js', 'licences.txt', 'assets', 'vendor']) fs.cpSync(path.join(from, f), path.join(to, f), { recursive: true });
  for (const f of ['stills', 'fonts', 'share.png']) if (!fs.existsSync(path.join(to, f))) fs.symlinkSync(path.join(from, f), path.join(to, f));
  for (const [f, swaps] of Object.entries(changes)) { let s = fs.readFileSync(path.join(to, f), 'utf8'); for (const [a, b] of swaps) { const t = typeof a === 'string' ? s.replace(a, () => b) : s.replace(a, b); if (t === s) throw new Error(`Nothing to break: ${String(a).slice(0, 60)}`); s = t; } fs.writeFileSync(path.join(to, f), s); }
  return to;
}
// The builder with one line changed, in a folder of its own
function badBuilder([a, b]) {
  const dir = path.join(CACHE, 'builder' + ++n, 'scripts'); fs.mkdirSync(dir, { recursive: true }); const s = fs.readFileSync(path.join(ROOT, 'scripts/build.mjs'), 'utf8').replace("path.join(HERE, '../src')", JSON.stringify(path.join(ROOT, 'src'))), t = s.replace(a, () => b); if (s === t) throw new Error('Nothing to break in the builder'); fs.writeFileSync(path.join(dir, 'build.mjs'), t); return path.join(dir, 'build.mjs');
}
const only = process.argv[2] && new RegExp(process.argv[2], 'i'), LIST = CASES.filter((c) => !only || only.test(c[0]));   // npm run check:broken -- logo: only the lines with that word
const other = await otherSide(), base = { '': (await buildAs(undefined, 'the-page-without')).dist, with: (await buildAs(other.url, 'the-page-with')).dist }, bad = []; let done = 0;
const inTurn = async (list, lanes, f) => { const rest = [...list]; await Promise.all(Array.from({ length: lanes }, async () => { while (rest.length) await f(rest.shift()); })); };
const at0 = async (dist, f) => { const site = await serve({ host: '127.0.0.1', port: 0, root: dist }); try { return await f({ dist, url: site.url }); } finally { await site.close(); } };
// first the page as it is: all these tests pass
await inTurn([...new Map(LIST.map(([, test, , , kind = '']) => [test.name + test.only + kind, [test, kind]])).values()], 4, async ([test, kind]) => { const r = await at0(base[kind], (p) => test.of(test.name === 'Files' ? { dist: ROOT } : p)); if (!r.pass) bad.push(`the page as it is does not pass: ${test.name}${test.only ? ` (${test.only})` : ''}: ${JSON.stringify(r.problems[0])}`); });
console.log(bad.length ? 'FAIL  the page as it is' : 'PASS  the page as it is, on all of these tests\n');
await inTurn(LIST, 4, async ([what, test, want, changes, kind = '', builder]) => {
  let r; try { r = await at0(breakIt(base[kind], changes), (p) => test.of(p, builder && { build: badBuilder(builder) })); } catch (e) { r = { pass: true, problems: [{ rule: 'the test itself stopped: ' + String(e.message || e).split('\n')[0] }] }; }
  const hit = r.problems.find((p) => new RegExp(want).test(JSON.stringify(p))), ok = !r.pass && !!hit; done++;
  if (!ok) bad.push(what); console.log(`${ok ? 'STOPPED' : 'MISSED '}  ${test.name.padEnd(17)} ${what}${ok ? `\n                             ${hit.rule}` : `\n                             wanted "${want}", got ${JSON.stringify(r.problems.slice(0, 3)).slice(0, 400)}`}`);
});
await other.close(); console.log(`\n${done - bad.length} of ${done} broken pages were stopped by the right test.`); bad.forEach((b) => console.log('NOT GOOD: ' + b)); process.exit(bad.length ? 1 : 0);
