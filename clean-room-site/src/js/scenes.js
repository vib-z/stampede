// The whole story as one long take. T is the place in the story. Every picture is a function of T.
import { C, TAU, clamp, mix, smooth, seg, out3, inOut, blend, perspective, mul, toPage, Flat } from './gl.js';
import { Field } from './field.js';
import { Herd, headPoint, bodyPoint, eyeOn, place } from './herd.js';

export const LENGTH = 10.88;                       // the end. From here the page scrolls on, and the eye goes up with it
// Stripe wipes. While one runs, both pictures are on screen, but only one set of words: the old words go in the first
// third of it, the new ones come in the last third, and in between the stripes have the screen to themselves.
export const CUTS = {
  lead: { from: 2.74, to: 3.02, turn: 68, n: 6 },
  boxes: { from: 3.74, to: 4.02, turn: 180, n: 5 },
  check: { from: 5.56, to: 5.84, turn: 112, n: 6 },
  stop: { from: 6.56, to: 6.84, turn: 24, n: 6 },
  report: { from: 9.22, to: 9.50, turn: 292, n: 6 },
};
export const gone = (cut) => CUTS[cut].from + .09, due = (cut) => CUTS[cut].to - .09;
// How much scrolling each stretch of the story gets: up to which T, its share, and a 1 where there is something to read.
const PACE = [[.56, .56, 1], [1.14, .58], [1.46, .66, 1], [2.14, .62], [2.74, .70, 1], [3.02, .28], [3.74, .74, 1], [4.02, .28], [4.44, .62, 1], [5.06, .57], [5.56, .60, 1], [5.84, .28], [6.56, .74, 1], [6.84, .28], [7.40, .60], [8.14, .74, 1], [8.70, .57], [9.22, .62, 1], [9.50, .28], [10.0, .68, 1], [10.54, .50], [LENGTH, .50, 1]];
const total = (list) => list.reduce((sum, p) => sum + p[1], 0), READ = PACE.filter((p) => p[2]), MOVE = PACE.filter((p) => !p[2]);
let pace = PACE, all = total(PACE);
export const NEEDS = (least) => READ.length * least + total(MOVE) * 300;       // pixels of scrolling, when no idea may get less than this
export function setPace(long, least) {       // long: the pixels of scrolling in the whole story
  const k = long / total(PACE), read = READ.reduce((sum, p) => sum + Math.max(least, p[1] * k), 0), rest = Math.max(long * .15, long - read) / total(MOVE);
  pace = PACE.map(([to, w, r]) => [to, r ? Math.max(least, w * k) : w * rest]); all = total(pace);
}
export function toT(p) {                     // from 0..1 of the scroll to a place in the story
  let left = p * all, from = 0;
  for (const [to, long] of pace) { if (left <= long) return from + (to - from) * left / long; left -= long; from = to; }
  return LENGTH;
}
export function toP(T) {                     // and back
  let sum = 0, from = 0;
  for (const [to, long] of pace) { if (T <= to) return (sum + long * (T - from) / (to - from)) / all; sum += long; from = to; }
  return 1;
}
const EYE_UNIT = .066;                       // half the width of the eye on the model
// The eight blocks round the eye, in the order of the page: column, row, black or white, and when it comes. They come clockwise
const APPS = [[0, 0, 1, 7], [1, 0, 0, 0], [2, 0, 1, 1], [0, 1, 0, 6], [2, 1, 0, 2], [0, 2, 1, 5], [1, 2, 0, 4], [2, 2, 1, 3]];
const CIRCLE = Array.from({ length: 180 }, (_, i) => [Math.cos(i / 180 * TAU), Math.sin(i / 180 * TAU)]);
const soft = (x) => x * x * (3 - 2 * x);

export function slats(cut, w, W, H) {
  const r = cut.turn * Math.PI / 180, long = Math.abs(W * Math.sin(r)) + Math.abs(H * Math.cos(r)), per = long / cut.n, list = [];
  for (let i = -3; i < cut.n + 3; i++) {
    const g = soft(clamp(w * 1.55 - .55 * clamp(i / (cut.n - 1))));
    if (g <= 0) continue;
    const a = i * per, b = (i + g) * per, last = list[list.length - 1];
    if (last && a - last[1] < .5) last[1] = b; else list.push([a, b]);
  }
  return { r, long, list };
}

const quat = {
  of(x, y, z) {                              // from three axes
    const t = x[0] + y[1] + z[2]; let q;
    if (t > 0) { const s = Math.sqrt(t + 1) * 2; q = [(y[2] - z[1]) / s, (z[0] - x[2]) / s, (x[1] - y[0]) / s, s / 4]; }
    else if (x[0] > y[1] && x[0] > z[2]) { const s = Math.sqrt(1 + x[0] - y[1] - z[2]) * 2; q = [s / 4, (y[0] + x[1]) / s, (z[0] + x[2]) / s, (y[2] - z[1]) / s]; }
    else if (y[1] > z[2]) { const s = Math.sqrt(1 + y[1] - x[0] - z[2]) * 2; q = [(y[0] + x[1]) / s, s / 4, (z[1] + y[2]) / s, (z[0] - x[2]) / s]; }
    else { const s = Math.sqrt(1 + z[2] - x[0] - y[1]) * 2; q = [(z[0] + x[2]) / s, (z[1] + y[2]) / s, s / 4, (x[1] - y[0]) / s]; }
    return q;
  },
  slerp(a, b, t) {
    let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]; if (d < 0) { b = b.map((v) => -v); d = -d; }
    if (d > .9995) return a.map((v, i) => mix(v, b[i], t));
    const o = Math.acos(d), s = Math.sin(o); return a.map((v, i) => (Math.sin((1 - t) * o) * v + Math.sin(t * o) * b[i]) / s);
  },
  view(q, e) {                               // camera at e
    const [x, y, z, w] = q;
    const X = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)], Y = [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)], Z = [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)];
    const d = (a) => -(a[0] * e[0] + a[1] * e[1] + a[2] * e[2]);
    return new Float32Array([X[0], Y[0], Z[0], 0, X[1], Y[1], Z[1], 0, X[2], Y[2], Z[2], 0, d(X), d(Y), d(Z), 1]);
  },
};

export class Show {
  constructor(gl) {
    this.gl = gl; this.field = new Field(gl); this.flat = new Flat(gl); this.herd = new Herd(gl, 200);
    this.sheets = {}; this.bars = []; this.tags = {}; this.up = APPS.map(() => 0); this.crew = null;
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
  }
  // The models are built after the first picture is up
  build(step) {
    const d = this.tall ? [.8, 1.3, 2.4] : [.9, 1.6, 3];
    if (step < 3) { this.herd.add(d[step]); return true; }
    return false;
  }
  // Use every program once in a corner of one pixel, so that nothing stalls when it is first needed
  warm() {
    const gl = this.gl, look = this.look({}); gl.enable(gl.SCISSOR_TEST); gl.scissor(0, 0, 1, 1);
    for (let lod = 0; lod < 3; lod++) this.herd.draw(place(0, 0, 40, this.W, this.L), [{}], look, lod);
    this.field.lone({ w: this.W, h: this.L, at: [0, 0], axes: [9, 0, 0, -9], open: 1, gaze: [0, 0], ink: C.ink, paper: C.white, iris: C.amber });
    gl.disable(gl.SCISSOR_TEST);
  }
  // W, H: the stage in css pixels. L: the canvas, which on a phone runs on under the address bar.
  size(W, H, L, D) {
    const tall = W / H < .9;
    if (this.crew && tall !== this.tall) this.crew = null;
    Object.assign(this, { W, H, L, D, tall }); this.u = tall ? Math.min(W / 390, H / 700) : Math.min(W / 1440, H / 860);
    this.flat.size(W, L);
  }

  draw(s) {
    const gl = this.gl, T = s.T; this.s = s; this.sheets = {}; this.bars = []; this.tags = {};
    gl.viewport(0, 0, Math.round(this.W * this.D), Math.round(this.L * this.D));
    gl.disable(gl.STENCIL_TEST); gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(...C.white, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT | gl.STENCIL_BUFFER_BIT);
    const order = ['lead', 'boxes', 'check', 'stop', 'report'];
    let now = T < 1.7 ? 'eye' : 'ask'; for (const k of order) if (T >= CUTS[k].to) now = k;
    this.scene(now, T);
    for (const k of order) {
      const c = CUTS[k]; if (T <= c.from || T >= c.to) continue;
      const cut = slats(c, seg(c.from, c.to, T), this.W, this.H);
      const n = [Math.sin(cut.r), -Math.cos(cut.r)], m = [Math.cos(cut.r), Math.sin(cut.r)], R = this.W + this.L, cx = this.W / 2, cy = this.H / 2;
      gl.enable(gl.STENCIL_TEST); gl.stencilFunc(gl.ALWAYS, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE); gl.colorMask(false, false, false, false);
      for (const [a, b] of cut.list) {
        const p = (d, e) => [cx + n[0] * (d - cut.long / 2) + m[0] * e, cy + n[1] * (d - cut.long / 2) + m[1] * e];
        this.flat.poly([p(a, -R), p(b, -R), p(b, R), p(a, R)], C.ink);
      }
      this.flat.flush(); gl.colorMask(true, true, true, true); gl.stencilFunc(gl.EQUAL, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP);
      this.scene(k, T); gl.disable(gl.STENCIL_TEST);
    }
  }
  scene(name, T) { this[name](T); }
  ground(col) { this.flat.rect(0, 0, this.W, this.L, col).flush(); this.gl.clear(this.gl.DEPTH_BUFFER_BIT); }

  // A sheet of paper that hangs from (x, y). The words on it are real text, laid over it by the page.
  paper(id, x, y, w, h, a, o = {}) {
    const c = Math.cos(a), s = Math.sin(a), e = o.edge ?? 5 * this.u, P = (px, py) => [x + c * px - s * py, y + s * px + c * py], b = o.bend || 0;
    const shape = (g) => {
      const pts = []; for (let i = 0; i <= 8; i++) { const t = i / 8; pts.push(P(-w / 2 - g + b * t * t * 18 * this.u, -g + t * (h + 2 * g))); }
      for (let i = 8; i >= 0; i--) { const t = i / 8; pts.push(P(w / 2 + g + b * t * t * 18 * this.u, -g + t * (h + 2 * g))); }
      return pts;
    };
    const strip = (p, col) => { for (let i = 0; i < 8; i++) this.flat.poly([p[i], p[i + 1], p[16 - i], p[17 - i]], col); };
    if (e > 0) strip(shape(e), o.line || C.ink);
    strip(shape(0), o.col || C.white); this.flat.flush();
    // The words show from one edge to the other, in parts of the width. Where they do not, black lines stand for the writing
    const [from, to] = o.words || [0, 1];
    for (const [k, t] of [[.80, .26], [.62, .47], [.72, .68]]) for (const [p, q] of [[.10, Math.min(.10 + k, from)], [Math.max(.10, to), .10 + k]]) if (q > p) this.flat.poly([P(w * (p - .5), h * t), P(w * (q - .5), h * t), P(w * (q - .5), h * (t + .11)), P(w * (p - .5), h * (t + .11))], C.ink);
    this.flat.flush(); this.sheets[id] = { x, y, w, h, a, k: o.k || 1, show: to > from, from, to };
  }

  // ---- 1. The stripes open an eye. 2. Eight blocks shoot out of it ------------------------------
  eyeSpots() {                               // at the start, among the blocks, and when it has the page to itself
    const { W, H, tall } = this, G = this.grid(), x = G.x + G.w / 2, y = G.y + G.h / 2, size = Math.min(G.w * .133, G.h * .17);
    return [tall ? [W * .57, H * .285, W * .335] : [W * .765, H * .53, Math.min(W * .152, H * .25)], [x, y, size], [x, y, size * (tall ? 2.4 : 1.7)]];
  }
  // Three rows of three, with the eye in the middle. On an upright screen they stand below the words, however much of it those take
  grid() {
    const { W, H, u, tall, s } = this, y = tall ? (s.low?.who ?? H * .3) + 12 * u : 60;
    return tall ? { x: 4 * u, y, w: W - 8 * u, h: H - y - 4 * u, gap: 12 * u } : { x: W * .345, y, w: W * .655, h: H - y, gap: 44 * u };
  }
  gaze(x, y, reach, rest) {
    const p = this.s.ptr, k = p.on, far = Math.hypot(p.x - x, p.y - y) || 1, g = Math.min(1, far / reach);
    return [mix(rest[0], (p.x - x) / far * g, k), mix(rest[1], -(p.y - y) / far * g, k)];
  }
  eye(T) {
    const { W, H, L, D, u, tall, s } = this, [A, B, E] = this.eyeSpots(), p = s.ptr, lean = tall ? .10 : .06;
    const g = inOut(seg(.60, .98, T)), out = inOut(seg(1.48, 1.70, T)), arc = Math.sin(g * Math.PI), turn = lean * (1 - g);
    const eye = [mix(A[0], B[0], g), mix(A[1], B[1], g) - (tall ? 0 : arc * H * .05), mix(mix(A[2], B[2], g), E[2], out)];
    // the plain island for the words closes from one side, while the amber runs out of the eye and over the white
    const r = s.rects.open, a = seg(.56, .84, T), spill = smooth(.54, .92, T) * Math.hypot(W, L);
    const shut = clamp((1 - a - .36) / .64), rim = eye[2] * 1.34;
    this.clips = { open: [a ? Math.max(a * 1.06 + .03, 1 - shut) : 0, tall ? 1 : Math.min(1, (eye[0] - rim - r[0] + r[2]) / (2 * r[2])), smooth(0, .55, 1 - a)] };
    let rest = tall ? [-.15, -.8] : [-.75, -.05];
    if (T > .6) {                            // it watches each block fly out, and then it looks at you
      const n = clamp((T - .66) / .035, 0, 7), at = (-.25 + n / 8) * TAU, k = smooth(.60, .72, T) * (1 - smooth(1.02, 1.16, T));
      rest = [mix(rest[0] * (1 - g), Math.cos(at) * 1.15, k), mix(rest[1] * (1 - g), -Math.sin(at) * 1.15, k)];
    }
    const look = this.gaze(eye[0], eye[1], Math.min(W, H) * .5, rest);
    if (T < .94) {
      const period = (tall ? .128 : .150) * H, tilt = tall ? -.21 : -.125, level = Math.floor((Math.sin(tilt) * (r[0] - A[0]) + Math.cos(tilt) * (r[1] - A[1])) / period) + .5;
      this.field.draw({
        w: W, h: L, dpr: D, eye, rect: a >= 1 ? [-9999, 0, .01, .01] : [r[0] - r[2] + (a + 1) * r[2], r[1], (1 - a) * r[2], r[3] * smooth(0, .55, 1 - a)], dent: [p.x, p.y, p.on * (1 - smooth(.6, .8, T))],
        period, tilt, level, hold: smooth(0, .4, 1 - a), swell: 1, shift: s.drift + T * 1.5, spill,
        duty: .5 * s.grow * (1 - smooth(.60, .90, T)), turn, gaze: look, open: s.open, pupil: s.pupil, ink: C.ink, paper: C.white, iris: C.amber,
      });
    } else this.ground(C.amber);
    this.blocks = []; if (T > .64) this.shoot(T, eye, out);
    // where the story goes on the black round the eye swells until it is the whole page
    const R = out > 0 ? Math.max(eye[2] * .93, Math.hypot(W, L) * out ** 1.6) : 0, more = eye[2] * (1 + .13 * (1 - g)); this.pit = [eye[0], eye[1], Math.max(more * 1.34, R), Math.max(more * .94, R)];   // a little more while the eye still leans
    if (R) this.flat.poly(CIRCLE.map(([x, y]) => [eye[0] + x * R, eye[1] + y * R]), C.ink).flush();
    if (T > .64) { const c = Math.cos(turn) * eye[2], n = Math.sin(turn) * eye[2]; this.field.lone({ w: W, h: L, at: eye, axes: [c, n, n, -c], open: Math.min(s.open, 1 - s.blink), gaze: look, pupil: s.pupil, ink: C.ink, paper: C.white, iris: C.amber }); }
  }
  // One block with striped sides. P(x, y, k): where the corner x, y of its front is, k: how near. open: which sides show, left, right, top, bottom
  block(P, open, dark, near, far, thick = .135) {
    const ring = (n) => Math.max(far, near / (1 + n * thick)), sides = [[[-1, -1], [-1, 1]], [[1, -1], [1, 1]], [[-1, -1], [1, -1]], [[-1, 1], [1, 1]]].filter((_, i) => open[i]);
    for (let n = 9; n >= 0; n--) { const a = ring(n), b = ring(n + 1); if (a > far + .001) for (const [p, q] of sides) this.flat.poly([P(...p, a), P(...q, a), P(...q, b), P(...p, b)], n % 2 !== dark ? C.white : C.ink); }
    this.flat.poly([P(-1, -1, near), P(1, -1, near), P(1, 1, near), P(-1, 1, near)], dark ? C.ink : C.white);
  }
  // The block of an AI app, on top of its zebra. foot: the point on the animal and how far that leans, up: how far the block has come, size: of its front
  rider(id, vp, foot, up, size) {
    if (up <= 0) return;
    const { W, L, u } = this, k = 1 + 1.9 * (up - 1) ** 3 + .9 * (up - 1) ** 2, [w, h] = size.map((v) => v * u), [bx, by] = toPage(vp, ...foot.slice(0, 3), W, L), c = Math.cos(foot[3]), n = Math.sin(foot[3]);
    const on = (x, y) => [bx + c * x + n * y, by - n * x + c * y], corner = (x, y, z) => { const j = z / k; return on((x * w / 2 - w * .7 * (1 - j)) * k, ((y - 1) * h / 2 - h * .7 * (1 - j)) * k + 7 * u); };
    this.block(corner, [1, 0, 1, 0], 0, k, k * .74, .085); const e = 1 - 6 * u / w, f = 1 - 6 * u / h;   // black, with a white rim, so that it stands out on black too
    this.flat.poly([[-e, -f], [e, -f], [e, f], [-e, f]].map(([x, y]) => corner(x, y, k)), C.ink).flush(); this.tags[id] = { x: bx + 7 * u * n, y: by + 7 * u * c, w, h, a: -foot[3], k };
  }
  // The blocks come out of the eye one by one, a little too far, and settle. Their striped sides run back into it.
  // They answer the hand: all of them lean, and the one you point at comes closer
  shoot(T, eye, out) {
    const { W, u, s } = this, p = s.ptr, G = this.grid(), cw = G.w / 3, ch = G.h / 3, hw = (cw - G.gap) / 2, hh = (ch - G.gap) / 2, far = .40;
    const vx = eye[0] + p.on * (p.x - eye[0]) * .10, vy = eye[1] + p.on * (p.y - eye[1]) * .10, ease = s.dt > 1 ? 1 : 1 - Math.exp(-s.dt * 14);
    const all = APPS.map(([c, r, dark, turn], i) => {
      const e = seg(.66 + turn * .035, .92 + turn * .035, T), cx = G.x + (c + .5) * cw, cy = G.y + (r + .5) * ch, hit = p.on > .5 && e === 1 && Math.abs(p.x - cx) < hw && Math.abs(p.y - cy) < hh;
      this.up[i] += ((hit ? 1 : 0) - this.up[i]) * ease; if (this.up[i] < .002) this.up[i] = 0;
      const k = (far + (1 - far) * (1 + 1.9 * (e - 1) ** 3 + .9 * (e - 1) ** 2)) * (1 + this.up[i] * .06) * (1 + out * .9);
      return { i, e, dark, cx, cy, k, corner: c !== 1 && r !== 1 };
    });
    for (const b of [...all].sort((a, c) => c.corner - a.corner || a.k - c.k)) if (b.e > 0) this.block((x, y, k) => [vx + (b.cx + x * hw - vx) * k, vy + (b.cy + y * hh - vy) * k], [b.cx - hw > vx, b.cx + hw < vx, b.cy - hh > vy, b.cy + hh < vy], b.dark, b.k, far);
    this.flat.flush();
    // the words and pictures on the fronts are real text and images. This says where each front is now
    this.blocks = all.map((b) => ({ e: b.e, k: b.k, x: vx + (b.cx - vx) * b.k - b.cx, y: vy + (b.cy - vy) * b.k - b.cy }));
  }

  // ---- the zebra in charge ----------------------------------------------------------------------
  // Puts it so that its mouth, or its eye, is at (x, y). Returns where its eye and mouth are.
  hero(q, x, y, unit, look, { lod = 2, roll = 0, by = 'mouth', from, square = 0, ...eye } = {}) {
    const { W, L } = this, side = Math.abs(q.yaw || 0) > 1.6 ? -1 : 1, mouth = headPoint(q, .605, -.036), key = by === 'mouth' ? mouth : eyeOn(q, side).at;
    const vp = place(x, y, unit, W, L, { roll, key, from });
    this.gl.clear(this.gl.DEPTH_BUFFER_BIT);
    this.herd.draw(vp, [q], { ...look, bare: true }, lod);
    const at = this.eyes(q, vp, look, { square, ...eye })[0];
    return { eye: at, mouth: toPage(vp, mouth[0], mouth[1], mouth[2], W, L), vp, tilt: mouth[3] };
  }
  // Where the eye is, when the mouth is at (x, y)
  eyeSpot(q, x, y, unit) {
    const { W, L } = this, side = Math.abs(q.yaw || 0) > 1.6 ? -1 : 1, e = eyeOn(q, side).at, m = headPoint(q, .605, -.036);
    return [...toPage(place(x, y, unit, W, L, { key: m }), ...e, W, L).slice(0, 2), unit / (1 - (e[2] - m[2]) / 9)];
  }
  // The eyes are drawn on top, in the same hand as the big one at the start
  eyes(q, vp, look, { open = 1, gaze = [0, 0], pupil = 1, light = 1, square = 0 } = {}) {
    const { W, L } = this, found = [];
    for (const side of [1, -1]) {
      const { at, nose, up } = eyeOn(q, side), size = Math.hypot(...nose) * Math.hypot(...up);
      if (side * (nose[0] * up[1] - nose[1] * up[0]) < size * .22) continue;       // looks away from us
      const m = toPage(vp, ...at, W, L), n = toPage(vp, at[0] + nose[0], at[1] + nose[1], at[2] + nose[2], W, L), u = toPage(vp, at[0] + up[0], at[1] + up[1], at[2] + up[2], W, L);
      const ax = [n[0] - m[0], n[1] - m[1]], flat = [u[0] - m[0], u[1] - m[1]], turn = ax[0] * flat[1] - ax[1] * flat[0] < 0 ? 1 : -1, full = [ax[1] * turn, -ax[0] * turn];
      this.field.lone({ w: W, h: L, at: m, axes: [...ax, mix(flat[0], full[0], square), mix(flat[1], full[1], square)], open, gaze, pupil, light, ink: look.ink, paper: look.paper, iris: C.amber });
      found.push(m);
    }
    return found;
  }
  look(o) { return { ink: C.ink, paper: C.white, eye: C.amber, ...o }; }

  // On an upright screen the head goes under the words, so it gets the room that they leave
  under(low, my, unit, h) {
    const { H, u } = this, k = Math.min(unit, (H - low - h - 34 * u) / .74); return { unit: k, my: Math.min(Math.max(my, low + 12 * u + .72 * k), H - h - 18 * u) };
  }
  askPlace() {
    const { W, H, u, tall, s } = this;
    if (tall) return { mx: W * .69, w: 212 * u, h: 156 * u, ...this.under(s.low?.ask ?? H * .3, H * .60, 290 * u, 156 * u) };
    return tall ? { mx: W * .69, my: H * .60, unit: 290 * u, w: 212 * u, h: 156 * u } : { mx: W * .845, my: H * .56, unit: 520 * u, w: 330 * u, h: 240 * u };
  }
  ask(T) { this.ground(C.ink); this.carry(T); }
  lead(T) { this.ground(C.white); this.carry(T, true); }
  carry(T, light) {
    const { W, H, L, u, tall, s } = this, A = this.askPlace(), B = this.eyeSpots()[2];
    const back = inOut(seg(1.66, 2.10, T)), go = smooth(2.86, 3.08, T), wide = inOut(seg(2.84, 3.34, T));
    const run = go * s.run, st = (T - 2.86) * 5.2, idle = 1 - run;
    const reach = Math.sin(seg(2.12, 2.44, T) * Math.PI);
    const q = { yaw: 0, st, run, nod: -.16 * reach + .03 * idle, turn: 0, blink: 0 };
    const M = headPoint(q, .605, -.036), tilt = M[3], feet = A.my + A.unit * headPoint({ ...q, run: 0, nod: .03 - .16 * reach }, .605, -.036)[1];
    const far = tall ? { unit: Math.min(112 * u, (H * .955 - (s.low?.lead ?? H * .3) - 12 * u) / 4.2), mx: W * .845, foot: H * .955 } : { unit: 212 * u, mx: W * .885, foot: H * .945 };
    const foot = mix(feet, far.foot, wide), at = { mx: mix(A.mx, far.mx, wide), unit: mix(A.unit, far.unit, wide) }; at.my = foot - at.unit * M[1];
    if (light) {
      const line = foot - 2 * u; this.flat.rect(0, line, W, L - line + 400, C.ink);
      // on a phone the team runs in two rows, one above the other
      const row = tall ? line - 2.125 * far.unit : 0, up = smooth(3.22, 3.34, T);
      if (tall && up > 0) this.flat.rect(0, row, W * up, 13 * u, C.ink);
      this.flat.flush();
      // helpers join from behind, one at a time
      const spots = tall ? [[-2.62, 0], [-.35, 1], [-3.0, 1]] : [[-2.66, 0], [-5.32, 0], [-7.98, 0]];
      spots.forEach(([dx, r], n) => {
        const j = out3(seg(3.06 + n * .12, 3.42 + n * .12, T)), x = at.mx - M[0] * at.unit + dx * at.unit - (1 - j) * W * (tall ? 1.3 : .8);
        if (x < -1.7 * at.unit) return;
        const h = { st: st + n * .29 + .21, run, nod: .02 * idle, turn: smooth(.3 + n * .08, 1, idle) * .9 }, vp = place(x, (r ? row : line) + 2 * u, at.unit, W, L);
        this.gl.clear(this.gl.DEPTH_BUFFER_BIT); this.herd.draw(vp, [h], this.look({ bare: true }), 2); this.eyes(h, vp, this.look(), { open: 1 - s.blink });
      });
    }
    // the one in charge carries the block of its AI app on its back, like a rider
    if (light) this.rider('lead', place(at.mx, at.my, at.unit, W, L, { key: M }), bodyPoint(q, -.09, 1.255), seg(3.24, 3.42, T), tall ? [110, 82] : [148, 132]);
    let unit = at.unit, x = at.mx, y = at.my, gaze = [.35, -.45], grow = 1, more = {}, seen;
    if (T < 2.12) {                          // step back from the eye until the whole animal is there
      const [ex, ey, eu] = this.eyeSpot(q, A.mx, A.my, A.unit);
      unit = Math.exp(mix(Math.log(B[2] / EYE_UNIT), Math.log(eu), back)); x = mix(B[0], ex, back); y = mix(B[1], ey, back);
      more = { by: 'eye', roll: -tilt * (1 - back), square: 1 - back, from: [mix(x, A.mx, back), mix(y, A.my, back)] };
      grow = mix(2.4, 1, smooth(.06, .62, back)); gaze = [.35 * back, -.45 * back]; seen = [x, y];
    }
    if (T > 1.98) {
      const swing = run * (.20 + .10 * Math.sin(st * TAU)), up = 1 - out3(seg(2.10, 2.34, T)), px = at.mx, py = at.my;
      const k = mix(1, far.unit / A.unit * (tall ? 1.3 : 1.12), wide);
      this.paper('ask', px + up * W * .02, py + up * (H - py + A.h * .4) - 3 * u, A.w * k, A.h * k, swing + up * .22 + (tall ? 0 : -.02), { k, bend: run * 1.2 + up, edge: light ? 5 * u : 0, words: [seg(CUTS.lead.from, gone('lead'), T), 1] });
    }
    this.hero(q, x, y, unit, this.look({ grow }), { ...more, gaze: s.ptr.on ? this.gaze(...(seen || this.eyeSpot(q, x, y, unit).slice(0, 2)), mix(Math.min(W, H) * .5, H * .6, back), gaze) : gaze, open: Math.min(s.open, 1 - s.blink) });
  }

  // ---- 3. Four boxes, four helpers --------------------------------------------------------------
  boxRects(T) {
    const { W, H, L, tall } = this, top = 60, k = inOut(seg(4.66, 4.98, T)), m = (a, b) => a.map((v, i) => mix(v, b[i], k));
    if (tall) {
      const y0 = top + (H - top) * .285, h = (H - y0) / 4, t = (H - top) * .105, Y = H - 3 * t;
      return [m([0, y0, W, h], [0, top, W, Y - top]), ...[1, 2, 3].map((i) => m([0, y0 + i * h, W, h + (i > 2 ? L - H : 0)], [0, Y + (i - 1) * t, W, t + (i > 2 ? L - H : 0)]))];
    }
    const y0 = top + (H - top) * .325, h = (H - y0) / 2, X = W * .70, t = (H - top) / 3;
    return [m([0, y0, W / 2, h], [0, top, X, H - top]), m([W / 2, y0, W / 2, h], [X, top, W - X, t]), m([0, y0 + h, W / 2, h], [X, top + t, W - X, t]), m([W / 2, y0 + h, W / 2, h], [X, top + 2 * t, W - X, t])];
  }
  boxes(T) {
    const { W, H, L, D, u, tall, s, gl } = this, R = this.boxRects(T), k = inOut(seg(4.66, 4.98, T)), wait = seg(4.44, 4.62, T);
    this.ground(C.white); this.rects = R;
    const dark = tall ? [1, 0, 1, 0] : [1, 0, 0, 1];
    for (const i of [1, 2, 3, 0]) {
      const [x, y, w, h] = R[i], big = i === 0 ? k : 0;
      gl.disable(gl.SCISSOR_TEST); this.flat.rect(x, y, w, h, dark[i] ? C.ink : C.white);
      if (i === 0 && wait > 0) this.flat.rect(x, y, w * out3(wait), h, C.amber);
      if (i === 0 && k === 1) this.flat.rect(0, 0, w, y + 1, C.amber);          // behind the header
      this.flat.flush();
      gl.enable(gl.SCISSOR_TEST); gl.scissor(Math.round(x * D), Math.round((L - y - h) * D), Math.round(w * D), Math.round(h * D));
      const hs = Math.min(h, H - y), unit0 = tall ? hs * .47 : Math.min(hs * .455, w * .235), run = s.run * (i === 0 ? 1 - smooth(.1, .8, wait) : 1), idle = 1 - run;
      const st = T * 5.4 + i * .31, foot = y + hs * .955;
      if (i > 0) {
        const px = x + w * (tall ? .715 : mix(.70, .52, k)) + Math.sin(T * 5 + i * 2) * w * .02;
        const o = { st, run, turn: smooth(.35 + i * .06, .95, idle) * [0, 1.12, .25, .62][i], nod: idle * [0, .04, -.62, .12][i] }, vp = place(px, foot, unit0, W, L);
        gl.clear(gl.DEPTH_BUFFER_BIT); this.herd.draw(vp, [o], this.look({ bare: true }), 1); this.eyes(o, vp, this.look(), { open: 1 - s.blink });
        continue;
      }
      // the one with a question stops, turns and holds it up
      const unit = mix(unit0, tall ? 236 * u : 430 * u, big), brace = Math.sin(clamp(wait * 1.25) * Math.PI) * .9, face = smooth(.55, 1, wait) * mix(.75, 1, big);
      const q = { st, run, brace, turn: Math.max(face * 1.22, smooth(.35, .95, idle) * 1.05), nod: .05 };
      const M = headPoint(q, .605, -.036), x0 = x + w * (tall ? .715 : .70) + M[0] * unit0, y0 = foot - M[1] * unit0;
      const vp = place(mix(x0, tall ? x + w * .60 : x + w * .705, big), mix(y0, tall ? Math.max(y + h * .66, (s.low?.question ?? 0) + 164 * u) : y + h * .565, big), unit, W, L, { key: M, dist: mix(9, 6, big) });    // on a phone the ears keep clear of the words
      gl.clear(gl.DEPTH_BUFFER_BIT); this.herd.draw(vp, [q], this.look({ bare: true }), 2);
      this.eyes(q, vp, this.look(), { open: 1 - s.blink, gaze: [mix(0, clamp((s.ptr.x - W * .5) / W * 2, -1, 1), s.ptr.on), mix(-.1, clamp((H * .4 - s.ptr.y) / H * 2, -1, 1), s.ptr.on)] });
      if (big > .02) {
        const P = toPage(vp, M[0], M[1], M[2], W, L), z = mix(.3, 1, big);
        this.paper('question', P[0], P[1] - 2 * u, (tall ? 262 : 392) * u * z, (tall ? 104 : 172) * u * z, .02, { k: z, words: [seg(CUTS.check.from, gone('check'), T), seg(4.90, 5.0, T)] });
      }
    }
    gl.disable(gl.SCISSOR_TEST);
  }

  // ---- 4. A different one checks ----------------------------------------------------------------
  check(T) {
    const { W, H, L, u, tall, s, gl } = this; this.ground(C.ink);
    // the page that it checks. Long words push it down, so that the zebra and its block fit in between
    const low = s.low?.check ?? 0, top = tall ? Math.max(H * .665, low + 268 * u) : Math.max(H * .60, low + 198 * u), P = tall ? { x: W * .07, y: top, w: W * .86, h: H * .965 - top } : { x: W * .50, y: top, w: W * .45, h: H * .96 - top };
    const t = seg(5.84, 6.46, T) * 3, i = Math.min(2, Math.floor(t)), f = t - i, unit = tall ? 236 * u : 330 * u;
    const gap = P.w * .045, bw = (P.w - gap * 4) / 3, bx = (n) => P.x + gap + n * (bw + gap), by = P.y + P.h * .30, bh = P.h * .58;
    const slot = T < 5.84 ? 0 : i + (i < 2 ? inOut(seg(.62, 1, f)) : 0), nx = bx(0) + bw * .5 + slot * (bw + gap);
    const dip = Math.sin(clamp(f / .62) * Math.PI) * (T > 5.84 && T < 6.46 ? 1 : 0), walk = f > .62 && i < 2 ? 1 : 0;
    const neck = -.40 - dip * .10, q = { chk: 1, st: 0, run: 0, nod: -.34 - dip * .06, turn: 0 };
    // same head sums as the shader, with the neck bent down
    const M = headPoint({ ...q, neck }, .66, -.02), vp = place(nx, by - 4 * u + dip * 6 * u - (walk ? Math.abs(Math.sin(f * 14)) * 5 * u : 0), unit, W, L, { key: M });
    const look = this.look({ neck });
    gl.clear(gl.DEPTH_BUFFER_BIT); this.herd.draw(vp, [q], { ...look, bare: true }, 2);
    // it carries its own block, on its back. A phone only shows the front of the animal, so there the block balances on its head
    this.rider('check', vp, tall ? [...headPoint({ ...q, neck }, -.26, -.05).slice(0, 3), dip * .10 - .05] : bodyPoint(q, -.10, 1.255), 1, tall ? [100, 72] : [122, 92]);
    if (tall) this.flat.rect(0, P.y + P.h - 1, W, H * .05, C.ink);      // the hooves stay behind the page
    const sign = P.h * .20, bar = P.h * .055; this.tags.made = { x: P.x + gap, y: P.y + P.h * .05, w: sign, h: sign };   // who made the page, at its top
    this.flat.rect(P.x, P.y, P.w, P.h, C.white).rect(P.x + gap, P.y + P.h * .05, sign, sign, C.ink).rect(P.x + 2 * gap + sign, P.y + P.h * .075, P.w * .42, bar, C.ink).rect(P.x + 2 * gap + sign, P.y + P.h * .17, P.w * .27, bar, C.ink);
    for (let n = 0; n < 3; n++) {
      const ok = clamp((t - n - .18) / .28), x = bx(n), e = 4 * u;
      this.flat.rect(x, by, bw, bh, C.ink).rect(x + e, by + e, bw - 2 * e, bh - 2 * e, C.white);
      if (ok > 0) this.flat.rect(x, by + bh * (1 - out3(ok)), bw, bh * out3(ok), C.green);
      if (ok < .5) this.flat.rect(x + bw * .16, by + bh * .22, bw * .5, bh * .09, C.ink).rect(x + bw * .16, by + bh * .44, bw * .34, bh * .24, C.ink);
      else this.flat.tick(x + bw / 2, by + bh / 2, Math.min(bw, bh) * .56, 13 * u, C.ink);
    }
    this.flat.flush();
    // The head again, over the page. It keeps the depths of the whole zebra, so the far side of the neck stays hidden where it is cut.
    this.herd.draw(vp, [q], { ...look, only: .5, bare: true }, 2);
    this.eyes({ ...q, neck }, vp, look, { open: 1 - s.blink, gaze: s.ptr.on ? this.gaze(nx, by - unit * .5, H * .7, [.6, -.5]) : [.6, -.5] });
  }

  // ---- 5. The whole herd comes at you, and stops -------------------------------------------------
  makeCrew() {
    let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, crew = [], tall = this.tall, rows = tall ? 12 : 12;
    for (let r = 0; r < rows; r++) {
      const cols = (tall ? 5 : 11) + Math.floor(r * (tall ? .6 : 1.4));
      for (let c = 0; c < cols; c++) crew.push({ x: (c - (cols - 1) / 2 + (r % 2) * .5 - .25) * 1.02 + (rnd() - .5) * .34, z: -r * 1.42 - rnd() * .5, r, st: rnd(), size: .94 + rnd() * .16, late: rnd(), k: rnd(), t: 0, n: 0, y0: (rnd() - .5) * .16 });
    }
    return crew.sort((a, b) => b.z - a.z);
  }
  stop(T) {
    const { W, H, L, D, u, tall, s, gl } = this; this.crew ||= this.makeCrew();
    const yes = s.yes, bg = blend(C.amber, C.green, smooth(0, .22, yes)), d = inOut(seg(8.16, 8.62, T));
    const fov = tall ? .82 : .62, k = Math.tan(fov / 2);
    // the crane shot: up over the crossing, and a quarter turn, until its bars lie flat like lines on a page
    const pitch = 1.05, P = tall ? H * .128 : H * .118, ppu = P / pitch, high = L / 2 / (k * ppu), yc = tall ? H * .605 : H * .605;
    const x0 = tall ? W * .05 : W * .105, x1 = tall ? W * .95 : W * .955, edge = tall ? -W * .03 : W * .068, z0 = 1.25;
    const zc = z0 - (edge - W / 2) / ppu, xc = (yc - L / 2) / ppu;
    const e0 = tall ? [0, 3.1, 8.6] : [0, 2.35, 7.0], a0 = tall ? [0, 1.62, 0] : [0, 1.42, 0], push = (1 - smooth(7.3, 8.1, T)) * .6;
    const bz = [e0[0] - a0[0], e0[1] - a0[1], e0[2] + push - a0[2]], bl = Math.hypot(...bz), Z = bz.map((v) => v / bl), X = [1, 0, 0], Y = [0, Z[2], -Z[1]];
    const q0 = quat.of(X, Y, Z), q1 = quat.of([0, 0, 1], [1, 0, 0], [0, 1, 0]), q = quat.slerp(q0, q1, d);
    const e = [mix(0, xc, d), Math.exp(mix(Math.log(e0[1]), Math.log(high), smooth(0, .9, d))), mix(e0[2] + push, zc, d)];
    // the herd stands below the words. When they need more room it gets a little smaller, and the crossing stays where it is
    const top = (tall ? .352 : .316) * H, less = 1 - Math.max(0, (s.low?.stop ?? 0) + 14 * u - top) / (H - top) * (1 - d);
    const vp = mul([less, 0, 0, 0, 0, less, 0, 0, 0, 0, 1, 0, 0, (1 - 2 * H / L) * (1 - less), 0, 1], mul(perspective(fov, W / L, .1, 260), quat.view(q, e)));
    this.ground(bg);
    const slab = (xa, za, xb, zb, col) => {   // a flat box on the ground. Returns its corners on the page
      const c = [[xa, za], [xb, za], [xb, zb], [xa, zb]]; this.flat.poly(c, col);
      const on = c.map(([x, z]) => toPage(vp, x, 0, z, W, L)); return on.some((p) => p[2] < .05) ? null : on;
    };
    const w = mix(.56, pitch * .80, d), zEnd = mix(4.95, zc + (x1 - W / 2) / ppu, d), zA = mix(1.65, zc + (x0 - W / 2) / ppu, d), side = mix(40, 60, d);
    slab(-side, z0, side, mix(5.35, zc + W / ppu, d), C.ink);
    for (let i = 14; i >= -14; i--) {
      const far = Math.abs(i) > 2 ? d : 0; if (far > .98) continue;
      const x = i * pitch * (1 + far * 1.2), c = slab(x - w / 2, zA, x + w / 2, zEnd, C.white);
      if (Math.abs(i) <= 2 && c && d > .25) this.bars.push({ i: 2 - i, quad: [c[1], c[2], c[3], c[0]], w: x1 - x0, h: P * .80, on: clamp((d - .42 - (2 - i) * .07) / .3) });
    }
    this.flat.flush(vp); gl.clear(gl.DEPTH_BUFFER_BIT);
    const run = seg(6.60, 7.36, T), D0 = -62 * Math.pow(1 - run, 1.7), list = [], pt = s.ptr, dt = s.dt;
    for (const c of this.crew) {
      const lag = c.late * 3.2 + c.r * .10, left = -(D0 - (1 - run) * lag); let z = c.z - left;
      let R = smooth(.15, 5, left), B = smooth(3.4, 1, left) * smooth(-.02, .5, left), st = c.st + left / 3.1;
      if (yes > 0) {
        const g = smooth(c.late * .18, .22 + c.late * .18, yes), go = Math.max(0, yes - c.late * .15 - c.r * .012);
        R = Math.max(R, g); B *= 1 - g; z += go * go * 46; st += go * go * 13.5;
      }
      if (z > e[2] - 1.2 && d < .3 || z > 14) continue;
      const tx = pt.on * clamp((pt.x / W - .5) * 2 - c.x * .10, -1, 1) * .75, ty = -pt.on * clamp(pt.y / H - .5, -.5, .5) * .5, ease = dt > 1 ? 1 : 1 - Math.exp(-dt * (2 + c.k * 6));
      c.t += ((1 - R) * (-tx + c.y0) - c.t) * ease; c.n += ((1 - R) * ty - c.n) * ease;
      const fan = tall ? 1 + 1.1 * smooth(3, 50, left) : 1 + 2.3 * smooth(3, 50, left);
      list.push({ x: c.x * fan, z, yaw: -Math.PI / 2 + c.y0 * .6 - c.x * (fan - 1) * .012, size: c.size, st: ((st % 1) + 1) % 1, far: clamp(-z / 34) * .92, blink: s.blink > 0 && (c.k * 7 + .2) % 1 < .3 ? s.blink : 0, run: R, brace: B, turn: c.t, nod: c.n + (1 - R) * .06 });
    }
    // near ones get the finer model
    const near = list.filter((q) => q.z > -3.2), rest = list.filter((q) => q.z <= -3.2), look = this.look({ haze: bg, gaze: [pt.on * (pt.x / W - .5) * 2, 0], slant: [.55, -.35], shade: blend(bg, C.ink, .82) });
    this.herd.draw(vp, rest, look, 0); this.herd.draw(vp, near, look, 1);
  }

  // ---- 6. One comes back with one page, then the eye is all there is ------------------------------
  report(T) {
    const { W, H, L, u, tall, s } = this; this.ground(C.green);
    const A = tall ? { mx: W * .31, my: H * .60, unit: 290 * u, w: 216 * u, h: 160 * u } : { mx: W * .155, my: H * .56, unit: 520 * u, w: 330 * u, h: 240 * u };
    if (tall) Object.assign(A, this.under(s.low?.report ?? H * .3, H * .60, 290 * u, 160 * u));
    const come = out3(seg(9.30, 9.72, T)), walk = (1 - come) * s.run, zoom = inOut(seg(10.02, 10.48, T)), rise = s.rise || 0, calm = smooth(36, H * .42, s.next || 0);   // rise: how far the page has moved on
    const q = { yaw: Math.PI, st: T * 4.2, run: walk * .8, nod: .02 }, off = (1 - come) * W * .06;
    const big = tall ? W * .72 : Math.min(W * .40, H * .55), [ex, ey, eu] = this.eyeSpot(q, A.mx + off, A.my, A.unit), z = smooth(.8, 1, zoom);
    const unit = Math.exp(mix(Math.log(eu), Math.log(big / EYE_UNIT), zoom)), x = mix(ex, W / 2, zoom), y = mix(ey, tall ? H * .52 : H * .56, zoom) - rise;
    const from = [mix(A.mx + off, x, zoom), mix(A.my, y, zoom)], roll = headPoint(q, 0, 0)[3] * zoom;
    if (zoom < .62) {
      const m = headPoint(q, .605, -.036), at = toPage(place(x, y, unit, W, L, { roll, key: eyeOn(q, -1).at, from }), m[0], m[1], m[2], W, L), k = unit / eu;
      this.paper('report', at[0], at[1] - 3 * u * k, A.w * k, A.h * k, walk * -.14 + .015 - roll, { words: [zoom < .02 ? 0 : 1, seg(due('report'), CUTS.report.to, T)], bend: -walk, edge: 5 * u * k });
    }
    // the black round the eye swells until it is the whole page
    const swell = smooth(.50, .96, zoom) * Math.hypot(W, L);
    if (swell > 0) this.flat.poly(Array.from({ length: 48 }, (_, i) => [x + Math.cos(i / 48 * TAU) * swell, y + Math.sin(i / 48 * TAU) * swell]), C.ink).flush();
    // it looks at you, and as it goes up it looks down, at the words that come next
    const rest = [mix(-.4, -.7 * calm, zoom), mix(-.4, -1.3 * calm, zoom)], g = s.ptr.on ? this.gaze(x, y, Math.min(W, H) * .7, rest) : rest;
    // the pupil is the button: as big as its words need, and wider when you point at it. Without the words it is a pupil again
    const need = tall ? [Math.min(W * .41, 176 * u) / (big * .42), 50 * u / (big * .155)] : [300 * u / (big * .42), 88 * u / (big * .155)], as = z * (1 - calm);
    const p = [mix(1, need[0] * (1 + s.hot * .10), as), mix(1, need[1] * (1 + s.hot * .22), as)], gz = [-mix(g[0], g[0] * .5, z), mix(g[1], g[1] * .5, z)];
    this.hero(q, x, y, unit, this.look({ grow: mix(1, 2.4, smooth(.45, .9, zoom)) }), {
      by: 'eye', roll, square: zoom, from, gaze: gz, pupil: p,
      open: Math.min(s.open, 1 - s.blink * (1 - z)),
    });
    this.pupil = { x: x - gz[0] * .20 * big, y: y - gz[1] * .11 * big + rise, w: .84 * p[0] * big, h: .31 * p[1] * big, on: z };
  }

  // ---- 7. The star on the forehead --------------------------------------------------------------
  // A zebra looks straight at you, until it sees the star on its own forehead. o.lift: where the edge of the part above it is.
  // o.rise: how far the page has moved on. o.ping: how long ago the hand came to the star, 0 to 1
  star(o) {
    const { W, H, L, D, tall, gl } = this, s = o.s, p = s.ptr, F = this.features(s.rects.star), mid = W / 2;
    gl.viewport(0, 0, Math.round(W * D), Math.round(L * D)); gl.disable(gl.STENCIL_TEST);
    // while the page above goes up, the eyes follow its edge. Then they stay with the star, or with your hand
    const edge = Math.max(F.star[0], o.lift), hand = p.on, at = [mix(mid, p.x, hand), mix(edge, p.y + o.rise, hand)], wide = 1 + s.hot * .07;
    const gazes = [-1, 1].map((side) => {
      const dx = (at[0] - mid - side * F.eyes[0]) * side, dy = F.eyes[1] - at[1], l = Math.hypot(dx, dy) || 1, k = Math.min(1, l / (F.eyes[2] * 1.2)); return [dx / l * k * 1.95, dy / l * k * 2.1];
    });
    const up = (v) => v - o.rise;
    this.field.face({ w: W, h: L, dpr: D, eyes: [F.eyes[0], up(F.eyes[1]), F.eyes[2], .10], star: [up(F.star[0]), F.star[1]], nose: [up(F.nose[0]), F.nose[1], F.nose[2]], curl: [F.curl[0], up(F.curl[1]), F.curl[2]], rays: tall ? 10 : 12, ping: o.ping > 0 && o.ping < 1 ? 1 - o.ping : 0, gazes, open: wide * (1 - s.blink * (1 - s.hot)), pupil: [1.05 - s.hot * .15, 1.7 + s.hot * .45], ink: C.ink, paper: C.white, iris: C.amber });
    return { x: mid, y: F.star[0], r: F.star[1] };
  }
  // Where the star, the eyes and the nose go. The words sit on the nose, so it is as big as they need, and the rest of the face takes the room above
  features([, cy, hw, hh]) {
    const { W, H, u, tall } = this, top = cy - hh - (tall ? 74 : 58) * u, room = top - 60, k = tall ? Math.min(W / 390, room / 408) : Math.min(W / 1440, room / 470);
    const low = 60 + room, high = (v) => low - (tall ? 408 : 470) * k + v * k, base = H + (H - top) * .16, mid = (top + base) / 2, half = (base - top) / 2, wide = Math.max(hw * 1.34, (tall ? 188 : 430) * k);
    return { star: [high(tall ? 112 : 160), (tall ? 64 : 104) * k], eyes: [(tall ? 101 : 352) * k, high(tall ? 278 : 330), (tall ? 70 : 186) * k], nose: [mid, wide, half],
      curl: tall ? [120 * k, cy - hh - 32 * u, 17 * u] : [wide * .72, mid - half * .70, half * .15] };   // on an upright screen the nostrils sit above the words, not beside them
  }
}
