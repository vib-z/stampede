import { startDial } from './dial.js';
import { startGround } from './ground.js';
import { run } from './loop.js';
import { behind, inks, looks, picture } from './picture.js';
import { startNav } from './nav.js';
import { startPill } from './pill.js';
import { keepPlace, onProgress, onSection } from './scenes.js';
import { startSwitch } from './switch.js';

const find = (s) => document.querySelector(s);
const all = (s) => [...document.querySelectorAll(s)];
const root = document.documentElement;
const calm = matchMedia('(prefers-reduced-motion: reduce)');
// Nothing is pinned: as at still.css in index.html.
const flows = matchMedia('(prefers-reduced-motion: reduce), (max-width: 560px) and (max-height: 340px)');
const write = (el, text) => { if (el.textContent !== text) el.textContent = text; };

keepPlace(all('main > section, footer'));

/* ---------- the job: its phase follows the scroll, its answer is the visitor's ---------- */

const GATE = 0.7;
const CREW = {
  idle: ['has no job yet', 'not started', 'not started', 'not started'],
  ask: ['reads the ask', 'not started', 'not started', 'not started'],
  run: ['plans and answers', 'builds', 'writes the tests', 'waits for a commit'],
  review: ['waits for the review', 'reported', 'reported', 'reads the commit'],
  gate: ['asks you', 'reported', 'reported', 'passed it'],
  end: ['reported to you', 'done', 'done', 'done'],
};
let answer = null;       // null, 'yes' or 'no'
// After a reload the visitor may be anywhere: start with the scene in view, by the same line as onSection().
let section = all('main > section').findLast((el) => el.getBoundingClientRect().top <= innerHeight * 0.45) ?? find('main > section');
let phase = section.dataset.phase;
const state = find('.pill [data-state]');
let look, inked, dots, star, number = 0;
let gone = 0;            // how much of the herd has left through the open gate

const ground = startGround(find('.ground'), { picture, follows: true });
const paint = () => ground.show(gone ? { ...look, herd: look.herd * (1 - gone), haze: look.haze * (1 - gone * 0.6) } : look);
startDial({ looks, behind, inks, onChange(next, n) { if (inked !== root.dataset.ink) { inked = root.dataset.ink; dots?.draw(); star?.draw(); } look = next; number = n; root.toggleAttribute('data-between', (n > 0.13 && n < 0.37) || (n > 0.84 && n < 0.9)); paint(); report(); } });
const pill = startPill(find('.pill'));
startSwitch(find('.track'), calm);
const read = startNav(find('.pill'), { calm, leave: pill.leave });
read(section);

/** What the job says. New words come up from below and the lamp hops, so that one sees it from the corner of the eye. */
function says(text) {
  if (state.textContent === text) return;
  state.textContent = text;
  if (calm.matches) return;
  state.animate({ translate: ['0 70%', '0 0'], opacity: [0, 1] }, { duration: 320, easing: 'cubic-bezier(.16, 1, .3, 1)' });
  find('.lamp').animate({ translate: ['0 0', '0 -7px', '0 0'], scale: ['1.2 .7', '.9 1.2', '1 1'] }, { duration: 420, easing: 'ease-out' });
}
function report() {
  const late = phase === 'gate' || phase === 'end';
  const waits = late && answer !== 'yes';
  root.toggleAttribute('data-waits', waits);
  find('.pill').dataset.phase = phase;
  // Without a yes the job does not get past its gate, however far the page is scrolled.
  write(find('[data-now]'), `${Math.round((answer === 'yes' ? number : Math.min(number, GATE)) * 100)}%`);
  says(waits ? 'Waiting for your yes' : late ? (phase === 'end' ? 'Report is in' : 'Merged') : section.dataset.state);
  CREW[phase].forEach((text, i) => write(all('[data-crew]')[i], i === 0 && phase === 'end' && waits ? 'waits for your yes' : i === 0 && phase === 'gate' && !waits ? 'merged the commit' : text));
}

onSection(all('main > section'), (el) => { section = el; phase = el.dataset.phase; report(); read(el); });

// A pinned scene is as high as the window and cuts what does not fit. With wide text spacing its big words give way,
// and so do the two marks: the one at the gate stands on --words, the dots ask for the room above theirs.
const low = matchMedia('(max-height: 560px) and (orientation: landscape)'); // as in stampede.css
const words = find('.says-end');
for (const stage of all('.scene-ask, .scene-review, .scene-gate, .scene-report')) {
  const last = stage.lastElementChild;
  const high = () => (last === words ? (low.matches ? 60 : stage.clientHeight * 0.25) : 0);
  // Without ScrollCraft nothing is pinned, and nothing is cut.
  const cuts = () => !window.lost && (last.offsetTop < high() || last.offsetTop + last.offsetHeight > stage.clientHeight || [...stage.querySelectorAll('.commit code')].some((id) => id.scrollWidth > id.clientWidth));
  const fit = () => {
    let size = 1;
    do stage.style.setProperty('--fit', size); while (cuts() && (size -= 0.05) > 0.4);
    stage.style.setProperty('--words', `${last.offsetHeight}px`);
    if (last === words) dots?.draw();
  };
  const watch = new ResizeObserver(fit);
  for (const el of [stage, ...stage.children]) watch.observe(el);
}

// The gate asks once its two halves have closed, and only while it is on the screen.
let asking = false;
const gate = find('#gate');
function ask() {
  const { top, bottom } = gate.getBoundingClientRect();
  // With reduced motion the scene is one still screen, so it asks as soon as most of it shows.
  const still = gate.offsetHeight < innerHeight * 1.5;
  const there = still ? top < innerHeight * 0.3 && bottom > innerHeight * 0.75 : -top > (gate.offsetHeight - innerHeight) * 0.24 && bottom >= innerHeight;
  const now = !answer && there;
  if (now === asking) return;
  pill.page((asking = now) ? 'gate' : null);
  if (now) pill.say('The example job waits for you: merge the pricing page into main?');
}
onProgress(gate, ask);
onProgress(find('.scene-list'), ask);

function settle(next) {
  answer = next;
  if (next) root.dataset.answer = next; else delete root.dataset.answer;
  for (const el of all('[data-when]')) el.hidden = !el.dataset.when.split(' ').includes(next ?? 'wait');
  report();
  dots?.draw();
}
function reply(next) {
  asking = false;
  settle(next);
  if (next === 'yes') { pill.answered('done', 'Merged. The gate is open.'); open(); }
  if (next === 'no') pill.close('Not yet. The job waits for your yes.');
}
/** The herd runs through the open gate: two and a half seconds, then the plain is empty. */
function open() {
  let time = 0;
  if (calm.matches) { gone = 1; paint(); return; }
  run((dt) => {
    if (answer !== 'yes') { ground.rush(0); return false; }
    time += dt;
    ground.rush(2.6 * Math.min(1, time / 0.5) * Math.max(0, 1 - Math.max(0, time - 1.8) / 1.4));
    gone = Math.min(1, Math.max(gone, (time - 1.1) / 1.8));
    paint();
    return time < 3.3;
  });
}
/** The gate closes again and the herd comes back up out of the plain. */
function close() {
  if (!calm.matches) find('.gate .cells').animate({ opacity: [0, 1] }, { duration: 600, easing: 'ease-out' });
  run((dt) => {
    if (answer === 'yes') return false;
    gone = calm.matches ? 0 : Math.max(0, gone - dt / 0.9);
    paint();
    return gone > 0;
  });
}
// The first paint after a reload comes before this script. index.html reads this.
addEventListener('pagehide', () => {
  const air = behind.map((name) => `--${name}:rgb(${look[name].map((c) => Math.round(c * 255)).join(' ')})`).join(';');
  const waits = phase === 'gate' || phase === 'end'; // a reload forgets the answer
  const pill = { phase, waits, here: find('.pill').dataset.here, says: waits ? 'Waiting for your yes' : section.dataset.state, now: `${Math.round(Math.min(number, GATE) * 100)}%` };
  try { sessionStorage.air = JSON.stringify({ ink: root.dataset.ink, air, pill }); } catch {}
});
document.addEventListener('click', (e) => {
  // The whole block copies, unless somebody has just marked a part of the text.
  const button = e.target.closest('button') ?? (getSelection().isCollapsed && e.target.closest('.hand')?.querySelector('button'));
  if (!button) return;
  if (button.dataset.answer === 'again') { settle(null); ask(); close(); pill.open('gate'); }
  else if (button.dataset.answer) reply(button.dataset.answer);
  if ('openGate' in button.dataset) pill.open('gate');
  if ('copy' in button.dataset) copy(button);
});

/* ---------- the star: GitHub has no address that sets one, so the page says what is left to do ---------- */

function starred() {
  root.dataset.starred = '';
  try { sessionStorage.starred = '1'; } catch {}
}
try { if (sessionStorage.starred) starred(); } catch {}
for (const link of all('[data-star]')) for (const type of ['click', 'auxclick']) link.addEventListener(type, (e) => {
  if (e.button > 1) return;
  starred();
  // In the bar the note is a card, beside the big star it stands below the button.
  const inBar = link.matches('.star-bar'), note = find(inBar ? '[data-card=star] .ask' : '.after-star');
  const text = [...note.children].find((el) => el.offsetWidth).textContent;
  if (inBar) { pill.leave(); pill.notice('star', text, 6); } else pill.say(text);
  star?.burst();
});

/* ---------- one thing to copy ---------- */

const before = find('[data-next]').textContent;
async function copy(button) {
  const hand = button.closest('.hand'), code = hand.querySelector('code'), next = hand.querySelector('[data-next]');
  clearTimeout(hand.rest);
  try { await navigator.clipboard.writeText(code.textContent); } catch {
    // An address with plain http has no clipboard. The old way copies what is selected.
    getSelection().selectAllChildren(code);
    const plain = (e) => { e.preventDefault(); e.clipboardData.setData('text/plain', code.textContent); };
    document.addEventListener('copy', plain, { once: true });
    const copied = document.execCommand('copy');
    document.removeEventListener('copy', plain);
    if (!copied) {
      // It stays selected, so that one key copies it.
      next.textContent = 'It is selected. Copy it, then paste it to your agent.';
      pill.say(next.textContent);
      return;
    }
    getSelection().removeAllRanges();
  }
  hand.dataset.done = '';
  button.textContent = 'Copied';
  next.textContent = 'Now paste it to your agent.';
  pill.say(`Copied. ${next.textContent}`);
  hand.rest = setTimeout(() => ready(hand), 8000);
}
function ready(hand) {
  clearTimeout(hand.rest);
  delete hand.dataset.done;
  hand.querySelector('[data-copy]').textContent = 'Copy';
  hand.querySelector('[data-next]').textContent = before;
}
addEventListener('pagehide', () => all('.hand').forEach(ready));

/* ---------- not needed for the first screen ---------- */

const later = async () => {
  if (window.lost) return; // half of ScrollCraft is missing, and the page stands still: see index.html
  window.ScrollCraft?.mount(document.body);
  // ScrollCraft moves the rail by hundredths of a pixel, and letters between two pixels are soft. This adds what is missing.
  const rail = find('.rail');
  let moved = '';
  const snap = () => {
    if (rail.style.transform === moved) return;
    const x = new DOMMatrix(moved = rail.style.transform).m41;
    rail.style.translate = `${(Math.round(x * devicePixelRatio) / devicePixelRatio - x).toFixed(3)}px`;
  };
  new MutationObserver(snap).observe(rail, { attributeFilter: ['style'] });
  snap();
  const [{ createDots }, { startStar }] = await Promise.all([import('./dots.js'), import('./star.js')]);
  const mark = all('#open-gate path').map((p) => p.getAttribute('d')).join('');
  const field = find('#report');
  const screens = () => field.offsetHeight / innerHeight;
  dots = createDots(field.querySelector('canvas'), {
    path: mark, box: [0, 0, 310, 137], step: 5,
    horizon: () => 0.64,
    // In a low, wide window the mark stands beside the words. Else it stands above them, smaller if they leave less room.
    place: (w, h) => {
      if (low.matches) return [w * 0.76, h / 2 + 24, Math.min(w * 0.36, h)];
      const width = Math.min(w * 0.86, h * 0.86, 900), tall = 137 / 310, room = words.offsetTop;
      return h * 0.33 + width * tall / 2 <= room ? [w / 2, h * 0.33, width] : [w / 2, (64 + room) / 2, Math.min(width, (room - 76) / tall)];
    },
    tint: (x, t) => (t > 0.5 && x > 128 && x < 182 ? (answer === 'yes' ? '#1f9d63' : '#e8961e') : inks[root.dataset.ink]),
  });
  write(find('[data-dots]'), String(dots.count));
  onProgress(field, (p) => dots.draw(flows.matches ? 1 : Math.min(1, Math.max(0, (p * screens() - 0.5) / 1.4))));
  star = startStar(find('#star'), { path: find('#a-star').getAttribute('d'), still: () => calm.matches, ink: () => inks[root.dataset.ink] });
  // The crab walks once, when somebody gets there.
  new IntersectionObserver(([e], me) => { if (e.isIntersecting) { e.target.dataset.seen = ''; me.disconnect(); } }, { threshold: 1 }).observe(find('.agents li'));
};
if (window.requestIdleCallback) requestIdleCallback(later, { timeout: 1200 }); else setTimeout(later, 300);

// Tab can land on a button in words that the wheel has not brought in yet. Go on to where they stand and the scene is whole.
addEventListener('focusin', ({ target }) => {
  const cue = target.closest('[data-sc-act] [data-sc-cue]');
  if (!cue || flows.matches || !target.matches(':focus-visible')) return;
  requestAnimationFrame(() => {
    if (document.activeElement !== target) return; // a quick Tab is already further on
    const [from, , rise] = cue.dataset.scCue.split(' ').map(Number), act = cue.closest('[data-sc-act]');
    const top = act.getBoundingClientRect().top + scrollY + (from + rise + 0.05) * (act.offsetHeight - innerHeight);
    if (scrollY < top) scrollTo({ top, behavior: 'instant' });
  });
});

// The head of the page asks for this. An error above, or a file that did not come, and it is not set.
window.runs = true;
