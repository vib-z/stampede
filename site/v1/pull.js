// Follows one finger, or the mouse, along one axis.
// The element needs `touch-action: pan-y` for axis x. Without it the browser takes the gesture away.

/** Pixels a second over the last tenth of a second. A finger that stopped before letting go has no speed. */
export function speedOf(trail, now) {
  const late = trail.filter(([time]) => now - time < 100);
  const [a, b] = [late[0], late.at(-1)];
  return late.length > 1 && b[0] > a[0] ? ((b[1] - a[1]) * 1000) / (b[0] - a[0]) : 0;
}

/** Where a pull ends up: its distance plus what the speed still carries. -1, 0 or 1. */
export function outcome(by, speed, far = 60) {
  const end = by + speed * 0.12;
  return Math.abs(end) < far ? 0 : Math.sign(end);
}

export function follow(el, { axis = 'x', start, move, end }) {
  const [along, across] = axis === 'x' ? ['clientX', 'clientY'] : ['clientY', 'clientX'];
  let from = null;
  let trail = [];
  let endedAt = -1e9;

  // Without this a pull that starts beside words selects them.
  el.style.webkitUserSelect = 'none';
  el.addEventListener('pointerdown', (e) => {
    if (from || e.button) return;
    from = { id: e.pointerId, along: e[along], across: e[across], sure: false };
    trail = [];
  });
  // On the window, as a quick pull has left a small handle before the next move arrives.
  addEventListener('pointermove', (e) => {
    if (e.pointerId !== from?.id) return;
    const by = e[along] - from.along;
    if (!from.sure) {
      const off = Math.abs(e[across] - from.across);
      if (Math.max(Math.abs(by), off) < 6) return;
      // It goes the other way, so it is a scroll or a selection.
      if (off > Math.abs(by)) { from = null; return; }
      from.sure = true;
      el.setPointerCapture(e.pointerId);
      start?.(e);
    }
    trail.push([e.timeStamp, by]);
    move(by, e);
  });
  const stop = (e) => {
    if (e.pointerId !== from?.id) return;
    const { sure } = from;
    from = null;
    if (!sure) return;
    endedAt = e.timeStamp;
    const gone = e.type === 'pointercancel';
    end({ by: gone ? 0 : trail.at(-1)[1], speed: gone ? 0 : speedOf(trail, e.timeStamp) });
  };
  addEventListener('pointerup', stop);
  addEventListener('pointercancel', stop);
  // The click that follows a pull was not meant for the button below it.
  el.addEventListener('click', (e) => { if (e.timeStamp - endedAt < 80) { e.preventDefault(); e.stopPropagation(); } }, { capture: true });
  el.addEventListener('dragstart', (e) => e.preventDefault());
}
