// The last question. A herd grazes on the plain and keeps clear of the words. When somebody comes near it runs together into a star.
import { createDots, seeded } from './dots.js';
import { run } from './loop.js';
import { Spring } from './spring.js';

const clamp = (n) => Math.min(1, Math.max(0, n));

/** still() says that nothing may move. Then the star stands there, complete. */
export function startStar(section, { path, still, ink }) {
  const canvas = section.querySelector('canvas'), words = section.querySelector('.ask-star'), link = section.querySelector('.star-big');
  const gather = new Spring(0, { response: 0.75, damping: 0.78, rest: 0.002 });
  const burst = new Spring(0, { response: 0.8, damping: 0.5, rest: 0.002 });
  const random = seeded(23);
  const ways = Array.from({ length: 2000 }, () => [random() * 6.28, 0.35 + random(), random()]);
  let clock = 0, seen = false, edge, room, star;

  /** Where the words and the star are in the window now. */
  function look() {
    const box = section.getBoundingClientRect(), text = words.getBoundingClientRect(), [w, h] = [innerWidth, innerHeight];
    edge = [box.top, box.bottom];
    room = [text.left - 14, text.top - 14, text.right + 14, text.bottom + 14];
    // Beside the words, or below them where there is no room.
    const beside = w - text.right > 260;
    const side = beside ? Math.min(w - text.right - 70, h * 0.62, 460) : Math.max(60, Math.min(w * 0.7, h * 0.34, box.bottom - text.bottom - 56));
    star = beside ? [(text.right + w) / 2 - w * 0.01, text.top + Math.max(text.height, side) / 2, side] : [w / 2, text.bottom + 24 + side / 2, side];
    const put = (name, n) => words.style.setProperty(name, `${Math.round(n)}px`);
    put('--star-x', star[0] - side / 2 - text.left); put('--star-y', star[1] - side / 2 - text.top); put('--star-w', side);
  }
  look();
  const dots = createDots(canvas, {
    path, box: [0, 0, 100, 98], step: 100 / 29, seed: 58,
    horizon: () => 0.65,
    place: () => star,
    tint: (x, t) => (t > 0.5 ? '#e8961e' : ink()),
    drift(i, x, y, t) {
      const [turn, far, late] = ways[i], loose = 1 - t;
      const bang = burst.value * far * star[2] * 0.9;
      const dx = Math.sin(clock * (0.25 + late * 0.3) + turn) * 14 * far * loose + Math.cos(turn) * bang;
      const dy = -Math.max(0, Math.sin(clock * (0.8 + late) + turn * 3) - 0.8) * 26 * far * loose + Math.sin(turn) * bang;
      // The herd keeps off the words: near them a cell gets smaller, on them there is none.
      const off = Math.hypot(Math.max(room[0] - x - dx, 0, x + dx - room[2]), Math.max(room[1] - y - dy, 0, y + dy - room[3]));
      // The section shows only its own part of the plain, and no cell is cut at its edge.
      const inside = Math.min(y + dy - edge[0], edge[1] - y - dy);
      return [dx, dy, clamp(off / 26) * (loose ? Math.max(1 - loose, clamp((inside - 10) / 50)) : 1)];
    },
  });
  const draw = () => { look(); dots.draw(still() ? 1 : 0.15 + 0.85 * gather.value); };
  function move(dt) {
    if (still()) { draw(); return false; }
    clock += dt;
    for (const s of [gather, burst]) if (!s.resting) s.step(dt);
    draw();
    return seen;
  }
  function come(near) { if (gather.goal !== near) gather.aim(near); }

  const starred = () => 'starred' in document.documentElement.dataset;
  /** 1 on the button or on the star, 0 from 300 px on. A finger has no way to come near, so there the middle of the window counts. */
  let mouse = null;
  function ask() {
    if (starred() || link.matches(':focus-visible')) return come(1);
    if (matchMedia('(hover: none)').matches) return come(Math.abs(star[1] - innerHeight / 2) < innerHeight * 0.24 ? 1 : 0);
    if (!mouse) return come(0);
    const box = link.firstElementChild.getBoundingClientRect(), away = Math.hypot(Math.max(box.left - mouse[0], 0, mouse[0] - box.right), Math.max(box.top - mouse[1], 0, mouse[1] - box.bottom));
    const other = Math.hypot(star[0] - mouse[0], star[1] - mouse[1]) - star[2] * 0.45;
    come(Math.round(clamp((260 - Math.max(0, Math.min(away, other))) / 200) * 25) / 25);
  }
  addEventListener('pointermove', (e) => { if (seen && e.pointerType === 'mouse') { mouse = [e.clientX, e.clientY]; ask(); } }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { mouse = null; ask(); });
  addEventListener('scroll', () => { if (seen) { look(); ask(); if (still()) draw(); } }, { passive: true });
  for (const type of ['focus', 'blur']) link.addEventListener(type, ask);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) { look(); ask(); run(move); } }).observe(section);
  addEventListener('resize', draw);
  draw();

  return {
    draw,
    /** The press: the star flies apart and comes together again, and stays for this visit. */
    burst() { ask(); if (still()) return; burst.aim(0, 9); run(move); },
  };
}
