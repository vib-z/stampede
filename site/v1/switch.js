// The switch between the two versions of the site. The mark is a gate: its two sides stand around v1, lean over when
// somebody comes near v2, and run across when it is pressed or pulled. The link does the work, this only shows it.
import { run } from './loop.js';
import { follow, outcome } from './pull.js';
import { Spring, softLimit } from './spring.js';

const clamp = (n) => Math.min(1, Math.max(0, n));

export function startSwitch(track, calm) {
  const link = track.querySelector('a');
  const [left, right] = ['.left', '.right'].map((s) => track.querySelector(s));
  // On the way over the right side leads and the left one follows: that is the stretch.
  const [first, second] = [new Spring(0, { response: 0.26, damping: 0.72 }), new Spring(0, { response: 0.4, damping: 0.74 })];
  const near = new Spring(0, { response: 0.3, damping: 0.6, rest: 0.002 });
  const far = () => link.offsetLeft || 1; // it can be out of sight on a phone
  let back = 0;

  function draw() {
    const lean = near.value * (1 - clamp(second.value / far()));
    left.style.transform = `translateX(${(second.value - lean).toFixed(2)}px) rotate(${(lean * 5).toFixed(2)}deg)`;
    // It is mirrored, so it leans the other way round.
    right.style.transform = `translateX(${(-first.value - lean * 3.5).toFixed(2)}px) rotate(${(lean * -9).toFixed(2)}deg)`;
    track.dataset.at = second.value > far() / 2 ? 'v2' : 'v1';
  }
  function move(dt) {
    const busy = [first, second, near].filter((s) => !s.resting);
    for (const s of busy) s.step(dt);
    draw();
    return busy.length > 0;
  }
  function aim(spring, goal) {
    if (spring.goal === goal) return;
    spring.aim(goal);
    if (calm.matches) spring.jump(goal);
    run(move);
  }
  const stand = (x) => { aim(first, x); aim(second, x); };
  function cross() {
    if (calm.matches) return;
    stand(far());
    // v2 does not answer, or the browser saved it as a file: this is still v1.
    clearTimeout(back);
    back = setTimeout(() => stand(0), 6000);
  }

  document.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' || link.matches(':focus-visible')) return;
    // Beside another button it is that one which answers.
    if (e.clientY > 220 || (!track.contains(e.target) && e.target.closest?.('a, button'))) { aim(near, 0); return; }
    const box = link.getBoundingClientRect();
    const away = Math.hypot(e.clientX - box.x - box.width / 2, e.clientY - box.y - box.height / 2);
    aim(near, calm.matches ? 0 : Math.round(clamp((110 - away) / 80) * 20) / 20);
  }, { passive: true });
  link.addEventListener('pointerdown', () => { if (!calm.matches) aim(near, 1); });
  link.addEventListener('pointercancel', () => aim(near, 0));
  link.addEventListener('focus', () => { if (link.matches(':focus-visible') && !calm.matches) aim(near, .4); }); // not into the ring
  link.addEventListener('blur', () => aim(near, 0));
  // A press that opens a new tab leaves this page where it is.
  link.addEventListener('click', (e) => { if (!(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)) cross(); });

  // The pill follows a pull too. This one is not meant for it.
  track.addEventListener('pointerdown', (e) => e.stopPropagation());
  follow(track, {
    move(by) {
      if (calm.matches) return;
      const x = by < 0 ? softLimit(by, 8) : by > far() ? far() + softLimit(by - far(), 8) : by;
      first.jump(x); second.aim(x); run(move);
    },
    end({ by, speed }) {
      if (outcome(by, speed, far() * 0.6) > 0) { cross(); location.assign(link.href); } else { first.aim(0); second.aim(0); run(move); }
    },
  });
  // "Back" may bring this page back as it was left. It is v1.
  addEventListener('pagehide', () => { clearTimeout(back); for (const s of [first, second, near]) s.jump(0); draw(); });
}
