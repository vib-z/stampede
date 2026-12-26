// The herd at rest: dots stand on the plain, then gather into the mark as the scroll goes on.
const clamp = (n) => Math.min(1, Math.max(0, n));
const ease = (t) => (1 - Math.cos(Math.PI * t)) / 2;
const mix = (a, b, t) => a + (b - a) * t;

/** mulberry32: the same seed gives the same field on every visit. */
export function seeded(state) {
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Every place of a square grid that lies inside the path, so the finished mark is crisp. */
function placesIn(d, [, , bw, bh], step) {
  const [shape, pen, places] = [new Path2D(d), document.createElement('canvas').getContext('2d'), []];
  for (let y = step / 2; y < bh; y += step) for (let x = step / 2; x < bw; x += step) if (pen.isPointInPath(shape, x, y)) places.push([x, y]);
  return places;
}

/**
 * path, box  the mark as SVG path data, and its viewBox
 * step       the distance of the dots in units of the box. It decides how many there are
 * horizon    where the plain begins, as a share of the height from the top
 * place      (w, h) => [centre x, centre y, width of the mark] in pixels
 * tint       (x) => the colour of a dot at x in the box
 * drift      (i, x, y, t) => [dx, dy, size]: what moves a dot besides the scroll. t is 0 on the plain and 1 in the mark
 */
export function createDots(canvas, { path, box, step, horizon, place, tint, drift, seed = 137 }) {
  const pen = canvas.getContext('2d');
  const random = seeded(seed);
  const places = placesIn(path, box, step);
  // From left to right, so their ways hardly cross.
  const starts = places.map(() => [random(), random() ** 1.7, random()]).sort((a, b) => a[0] - b[0]);
  places.sort((a, b) => a[0] - b[0]);
  let shown = 0;

  /** 0 to .15 the dots come up, .15 to .85 the mark gathers, then it stands. */
  function draw(progress = shown) {
    shown = progress;
    const zoom = Math.min(2, devicePixelRatio);
    const [w, h] = [canvas.clientWidth, canvas.clientHeight];
    if (!w || !h) return;
    const size = [w, h].map((n) => Math.round(n * zoom));
    if (canvas.width !== size[0] || canvas.height !== size[1]) [canvas.width, canvas.height] = size;
    pen.setTransform(zoom, 0, 0, zoom, 0, 0);
    pen.clearRect(0, 0, w, h);
    const [cx, cy, width] = place(w, h);
    const unit = width / box[2];
    const from = h * horizon(w / h);
    pen.globalAlpha = clamp(progress / 0.15);
    places.forEach(([x, y], i) => {
      const [sx, depth, late] = starts[i];
      const t = ease(clamp((progress - 0.15 - late * 0.3) / 0.4));
      const big = mix(2 + depth * 15, step * unit * 0.8, t);
      const px = mix((sx - 0.5) * w * (1.05 + depth * 0.5) + w / 2, cx + (x - box[2] / 2) * unit, t);
      const py = mix(from + 4 + depth * (h - from) * 0.9, cy + (y - box[3] / 2) * unit, t) - Math.sin(Math.PI * t) * h * 0.06;
      const [dx, dy, size] = drift?.(i, px, py, t) ?? [0, 0, 1];
      pen.fillStyle = tint(x, t);
      pen.fillRect(px + dx - (big * size) / 2, py + dy - (big * size) / 2, big * size, big * size);
    });
  }
  new ResizeObserver(() => draw()).observe(canvas);
  return { draw, count: places.length };
}
