// Where you are. The two sides of the mark stand around the herd at the top of the page. Further down they walk to the
// link of the section that you read, in the bar or in the open menu. The links do the work, this only shows the place.
import { run } from './loop.js';
import { Spring } from './spring.js';

const TALL = 137; // of the mark, whose sides are 71 wide

export function startNav(root, { calm, leave }) {
  const [skin, bar, herd, nav, menu, more] = ['.pill-skin', '.pill-bar', '.herd', 'nav', '#pill-menu', '.more'].map((s) => root.querySelector(s));
  const [left, right] = root.querySelectorAll('.hold');
  const links = [...nav.querySelectorAll('a')];
  const x = [new Spring(0), new Spring(0)];
  const [y, high] = [new Spring(0, { response: 0.32 }), new Spring(16, { response: 0.32 })];
  const lean = new Spring(0, { response: 0.3, damping: 0.6, rest: 0.002 });
  let here = null, stood = false;

  /** The box of a part inside the skin, whatever scales or moves it now. */
  function boxOf(el) {
    let [px, py] = [0, 0];
    for (let e = el; e && e !== skin; e = e.offsetParent) { px += e.offsetLeft; py += e.offsetTop; }
    return [px, py + el.offsetHeight / 2, el.offsetWidth];
  }
  function draw() {
    const size = high.value / TALL, way = Math.max(0, lean.value), back = Math.max(0, -lean.value);
    // The side that is nearer to where the mouse is leans further.
    const side = (el, px, by, turn, flip) => { el.style.transform = `translate(${(px + by).toFixed(2)}px, ${y.value.toFixed(2)}px) scale(${size.toFixed(4)}) translate(35.5px, 137px) rotate(${turn.toFixed(2)}deg) scale(${flip}, 1) translate(-35.5px, -137px)`; };
    side(left, x[0].value, way - back * 5, way * 5 - back * 9, 1);
    side(right, x[1].value - 71 * size, way * 5 - back, way * 9 - back * 5, -1);
  }
  function move(dt) {
    const busy = [...x, y, high, lean].filter((s) => !s.resting);
    for (const s of busy) s.step(dt);
    draw();
    return busy.length > 0;
  }
  function stand(now) {
    const row = menu.contains(nav), on = here && (!row || root.dataset.card === 'menu') ? here.firstElementChild : herd;
    const [tall, room] = on === herd ? [16, 0] : row ? [38, 28] : [24, 17];
    const [px, middle, wide] = boxOf(on), goals = [px - room, px + wide + room].map(Math.round);
    // The side in front leads and the other one follows: that is the stretch.
    const ahead = goals[0] >= x[0].goal ? 1 : 0;
    x.forEach((s, i) => { Object.assign(s, i === ahead ? { response: 0.26, damping: 0.74 } : { response: 0.42, damping: 0.78 }); s.aim(goals[i]); });
    y.aim(Math.round(middle - tall / 2) - (row && on !== herd ? menu.scrollTop : 0));
    high.aim(tall);
    // Rows that scroll go away under the bar, and so do the two sides.
    left.style.zIndex = right.style.zIndex = row && on !== herd && menu.scrollTop > 0 ? 0 : 2;
    if (now === true || !stood || calm.matches) for (const s of [...x, y, high]) s.jump(s.goal);
    stood = true;
    run(move);
  }
  const tilt = (to) => { if (calm.matches || to === lean.goal) return; lean.aim(to); run(move); };
  const toward = (link) => (!link || link === here || menu.contains(nav) ? 0 : Math.sign(boxOf(link)[0] - x[0].goal));

  nav.addEventListener('pointerover', (e) => { if (e.pointerType === 'mouse') tilt(toward(e.target.closest('a'))); });
  nav.addEventListener('pointerleave', () => tilt(0));
  nav.addEventListener('focusin', (e) => { if (e.target.matches(':focus-visible')) tilt(toward(e.target)); });
  nav.addEventListener('focusout', () => tilt(0));
  nav.addEventListener('click', (e) => { if (e.target.closest('a')) { tilt(0); leave(); } });
  menu.addEventListener('scroll', () => stand(true), { passive: true });
  matchMedia('(max-width: 1023px)').addEventListener('change', () => { leave(); stand(true); });
  // The words get their width when the font comes, and the bar changes with the window.
  const sizes = new ResizeObserver(() => stand(true));
  for (const el of [skin, nav]) sizes.observe(el);
  let card = root.dataset.card;
  new MutationObserver(() => { if (card !== (card = root.dataset.card)) stand(); }).observe(root, { attributeFilter: ['data-card'] });

  const spots = links.map((a) => document.querySelector(a.hash));
  /** The section in view. It belongs to the last link whose section has come. */
  return function read(section) {
    const at = spots.findLastIndex((spot) => spot === section || spot.compareDocumentPosition(section) & Node.DOCUMENT_POSITION_FOLLOWING);
    const next = links[at] ?? null;
    if (next === here && stood) return;
    here = next;
    links.forEach((a) => { if (a === here) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    const held = document.activeElement;
    if (here) root.dataset.here = here.hash.slice(1); else delete root.dataset.here;
    // On a phone the switch and the status take turns. The one that goes must not take the focus with it.
    if (bar.contains(held) && !held.offsetWidth) more.focus({ preventScroll: true });
    tilt(0);
    stand();
  };
}
