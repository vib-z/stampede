// The pill: the bar at the top, which opens downwards into cards. One black shape, cut out of a
// box that never changes size, so the browser lays nothing out while it moves.
import { run } from './loop.js';
import { follow, outcome } from './pull.js';
import { Spring, softLimit } from './spring.js';

/** The visitor comes first, then a notice, then the section in view. With no wish left the pill is closed. */
export const decide = ({ visitor, notice, page }) => visitor ?? notice ?? page ?? 'closed';

const HOVER_MS = 120;
const LEAVE_MS = 280;

export function startPill(root) {
  const [skin, bar, job, more, said] = ['.pill-skin', '.pill-bar', '.job', '.more', '[role=status]'].map((s) => root.querySelector(s));
  const cards = [...root.querySelectorAll('.pill-card')];
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const wishes = { visitor: null, notice: null, page: null };
  const body = { response: 0.42, damping: 0.8 };
  const width = new Spring(0, body);
  const height = new Spring(0, body);
  const shift = new Spring(0, { response: 0.34, damping: 0.5 });
  let size = null;
  let held = false;
  let hover = 0;
  let hovers = false; // the mouse has moved over the pill since it came, or closed it: it asks for nothing more
  let onJob = false; // its last move was on what the job says. Nothing else in the bar opens a card by a hover
  let quiet = 0;
  let hoveredAt = -1e9; // when a hover opened the closed pill
  let quietUntil = 0;
  let asks = null; // what the section in view still wants to know, also when its card is closed

  // At 400% zoom a card hides the words of its section. There it waits for a press on the bar.
  const low = matchMedia('(max-width: 560px) and (max-height: 340px)');
  const current = () => decide(low.matches ? { ...wishes, page: null } : wishes);
  function cut() {
    // The spring swings past its goal. The shape never gets smaller than the bar, or a mouse on its edge would leave and come in again.
    const [w, h, x] = [Math.max(width.value, size.bar[0]), Math.max(height.value, size.bar[1]), shift.value];
    const side = (size.skin[0] - w) / 2;
    // The edge that is pulled leads, the other one follows: that is the stretch.
    const left = side + x * (x > 0 ? 0.35 : 1);
    const right = side - x * (x > 0 ? 1 : 0.35);
    skin.style.clipPath = `inset(0px ${right.toFixed(2)}px ${(size.skin[1] - h).toFixed(2)}px ${left.toFixed(2)}px round ${Math.min(h / 2, 24).toFixed(1)}px)`;
  }
  function move(dt) {
    const busy = [width, height, held ? null : shift].filter((s) => s && !s.resting);
    for (const s of busy) s.step(dt);
    cut();
    return busy.length > 0;
  }
  function refresh() {
    if (!size) return;
    const card = current();
    const open = size.cards[card];
    root.dataset.card = card;
    if (!open) hoveredAt = -1e9;
    more.setAttribute('aria-expanded', String(card === 'menu'));
    job.setAttribute('aria-expanded', String(Boolean(open) && card !== 'menu' && card !== 'star'));
    // A card that goes must not take the focus with it, or the next Tab starts at the top of the page.
    const left = cards.find((c) => c.dataset.card !== card && c.contains(document.activeElement));
    if (left) (left.dataset.card === 'menu' || !job.offsetWidth ? more : job).focus({ preventScroll: true });
    for (const c of cards) {
      c.inert = c.dataset.card !== card;
      c.toggleAttribute('data-on', !c.inert);
    }
    width.aim(Math.max(size.bar[0], open?.[0] ?? 0));
    height.aim(size.bar[1] + (open?.[1] ?? 0));
    if (calm.matches) for (const s of [width, height, shift]) s.jump(s.goal);
    run(move);
  }
  function wish(who, card) {
    wishes[who] = card;
    refresh();
  }
  function measure() {
    const first = !size;
    const box = (el) => [el.offsetWidth, el.offsetHeight];
    const rooms = cards.map((c) => [c.dataset.card, box(c)]);
    skin.style.height = `${bar.offsetHeight + Math.max(...rooms.map(([, room]) => room[1]))}px`;
    size = { bar: box(bar), skin: box(skin), cards: Object.fromEntries(rooms) };
    // Longer words in the bar need their room at once, or both ends slide over them.
    if (!first) { if (width.value < size.bar[0]) width.jump(size.bar[0]); cut(); }
    refresh();
    if (first) { width.jump(width.goal); height.jump(height.goal); cut(); }
  }

  root.dataset.live = '';
  measure();
  const sizes = new ResizeObserver(measure);
  for (const el of [bar, skin, ...cards]) sizes.observe(el);
  // A window that only gets lower changes no size of the pill.
  low.addEventListener('change', refresh);

  const open = () => { wish('visitor', current() === 'closed' ? asks ?? 'job' : current()); };
  const stay = () => { clearTimeout(hover); hover = 0; };
  // After an answer the card shrinks away under a resting mouse, and its edge may swing back over it. That is no hover.
  const letGo = () => { stay(); quietUntil = performance.now() + 700; };
  /** What a note said is over once the visitor opens or closes a card. */
  const endNotice = () => { clearTimeout(quiet); wishes.notice = null; };
  /** Who closes the pill is done with all that it shows. What stays wished for would open it again. */
  const shut = () => { letGo(); hovers = true; endNotice(); wishes.page = null; wish('visitor', null); };
  /** The visitor is done with their own card. What the page asks comes back. */
  const leave = () => { letGo(); hovers = true; wish('visitor', null); };
  // The browser tells what the mouse did before it draws a frame. A busy page may run a timer first, so this waits for that frame too.
  const later = (ms, then) => {
    stay();
    const mine = setTimeout(() => requestAnimationFrame(() => { if (hover === mine) { hover = 0; then(); } }), ms);
    hover = mine;
  };
  // The browser sends pointerenter for a mouse at rest too, when a card opens below it. Only a mouse that moves asks for something.
  skin.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') hovers = false; });
  skin.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' || held) return;
    onJob = job.contains(e.target);
    if (current() === 'closed' && !onJob) { hovers = false; stay(); return; }
    // A card that a hover opened goes when the mouse stops at another part of the bar.
    if (hoveredAt > 0 && current() !== 'menu') {
      if (onJob || !bar.contains(e.target) || e.target.closest('.pill-card')) stay();
      else if (!hover) later(LEAVE_MS, () => { hovers = false; wish('visitor', null); });
      return;
    }
    if (hovers || performance.now() < quietUntil) return;
    hovers = true;
    later(HOVER_MS, () => {
      const closed = current() === 'closed';
      // The page's card stays the page's and goes with its section. If it has just gone, the mouse is left below the bar.
      if (closed ? !onJob : wishes.page && !wishes.notice) { hovers = false; return; }
      if (closed) hoveredAt = performance.now();
      open();
    });
  });
  skin.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse' && !held && current() !== 'menu') later(LEAVE_MS, () => { if (!root.querySelector(':focus-visible')) wish('visitor', null); }); });
  job.addEventListener('click', (e) => {
    // Hovering opened it a moment ago, and this click meant the same thing. A busy page hears of it late: ask when it was made.
    if (e.timeStamp - hoveredAt < 500) return;
    stay();
    if (current() === 'closed') open(); else shut();
  });
  more.addEventListener('click', () => { if (current() === 'menu') leave(); else { stay(); wish('visitor', 'menu'); } });
  // Safari on a phone shows what is pressed only where somebody listens for a touch.
  root.addEventListener('touchstart', () => {}, { passive: true });
  root.addEventListener('keydown', (e) => {
    if (e.repeat && e.key === 'Enter') e.preventDefault(); // a held key is one press
  });
  // On the document, as the mouse may hold a card open while the focus is on the page.
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    // In Safari a press with the mouse gives a button no focus. Who leaves the menu by a key goes on from its button.
    if (current() === 'menu') more.focus({ preventScroll: true });
    shut();
  });
  root.addEventListener('focusout', (e) => { if (e.relatedTarget && !root.contains(e.relatedTarget)) wish('visitor', null); });
  document.addEventListener('pointerdown', (e) => { if (wishes.visitor && !skin.contains(e.target)) wish('visitor', null); });

  // "Back" may bring this page back as it is now: what the visitor opened is closed, and nothing is on its way.
  addEventListener('pagehide', () => {
    letGo();
    hovers = false;
    endNotice();
    wish('visitor', null);
    for (const s of [width, height]) s.jump(s.goal);
    shift.jump(0);
    cut();
  });

  const turns = cards.filter((c) => 'swipe' in c.dataset).map((c) => c.dataset.card);
  const next = (by) => turns[turns.indexOf(current()) + (by < 0 ? 1 : -1)];
  follow(skin, {
    start() { held = true; stay(); },
    move(by) { shift.jump(softLimit(by, next(by) ? 38 : 14)); run(move); },
    end({ by, speed }) {
      held = false;
      const way = outcome(by, speed);
      const to = way && next(way);
      shift.aim(0, Math.max(-700, Math.min(700, speed * 0.4)));
      if (to) wish('visitor', to); else run(move);
    },
  });

  return {
    /** What the section in view wants to show, or null. Call it only when that changes: it opens a closed pill. */
    page(card) { wish('page', (asks = card)); },
    /** Shows a card for a moment and says it to screen readers. Not while the visitor is using the pill. */
    notice(card, text, seconds = 4) {
      if (wishes.visitor) return false;
      said.textContent = text;
      wish('notice', card);
      clearTimeout(quiet);
      // Who has gone to another tab reads it when they come back.
      const end = () => { if (document.hidden) document.addEventListener('visibilitychange', wait, { once: true }); else wish('notice', null); };
      const wait = () => { if (wishes.notice === card) quiet = setTimeout(end, seconds * 1000); };
      wait();
      return true;
    },
    /** Opens a card for the visitor and puts the focus on its first button. */
    open(card) {
      endNotice();
      stay(); // the mouse has just left the pill to press the button that calls this
      wish('visitor', card);
      root.querySelector(`.pill-card[data-card="${card}"] button`)?.focus({ preventScroll: true });
    },
    /** The visitor answered: their card goes, and a last one says what happened. */
    answered(card, text) {
      shut();
      asks = null;
      this.notice(card, text);
    },
    close(text) {
      shut();
      asks = null;
      said.textContent = text;
    },
    say(text) { said.textContent = text; },
    leave,
  };
}
