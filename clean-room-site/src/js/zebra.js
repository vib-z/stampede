// A zebra built from numbers. No model file, no picture.
// Bind pose: x is forward, y is up, z is to the side. About 1.3 units tall at the shoulder.
const TAU = Math.PI * 2;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
const pow = (v, e) => Math.sign(v) * Math.pow(Math.abs(v), e);

function spline(rows, t) {
  const i = Math.min(Math.floor(t), rows.length - 2), f = t - i;
  const p = (k) => rows[clamp(k, 0, rows.length - 1)];
  const [a, b, c, d] = [p(i - 1), p(i), p(i + 1), p(i + 2)];
  return b.map((_, j) => 0.5 * (2 * b[j] + (c[j] - a[j]) * f + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * f * f
    + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * f * f * f));
}

export const KIND = { spine: 0, front: 1, rear: 2, tail: 3, ear: 4 };
export const JOINTS = {
  front: [[0.46, 0.98], [0.42, 0.70], [0.452, 0.41], [0.436, 0.13]],
  rear: [[-0.50, 1.02], [-0.40, 0.75], [-0.645, 0.47], [-0.613, 0.13]],
  spine: [-0.10, 1.0], neck: [0.55, 1.10], poll: [0.98, 1.64],
};

// Body and neck, tail end first: x, y, half height up, half height down, half width, tilt in degrees
const BODY = [
  [-0.815, 1.065, .010, .010, .010, 0], [-0.800, 1.065, .120, .130, .105, 0], [-0.735, 1.055, .210, .235, .190, 0],
  [-0.570, 1.030, .275, .285, .240, 0], [-0.350, 1.000, .295, .295, .255, 0], [-0.100, 0.975, .302, .300, .262, 0],
  [0.150, 0.980, .300, .312, .258, 0], [0.350, 1.005, .310, .325, .235, 6], [0.520, 1.065, .290, .310, .198, 20],
  [0.655, 1.170, .252, .258, .156, 36], [0.765, 1.305, .208, .212, .124, 48], [0.850, 1.435, .176, .180, .108, 55],
  [0.920, 1.550, .152, .160, .098, 55], [0.980, 1.645, .120, .138, .088, 50], [1.000, 1.685, .02, .02, .02, 50],
];
// Head, along its own line: distance, up, down, half width
const HEAD = [
  [-.075, .01, .01, .01], [-.055, .072, .075, .058], [.030, .110, .125, .092], [.120, .120, .162, .110], [.210, .114, .160, .108],
  [.300, .100, .132, .094], [.390, .086, .104, .080], [.480, .080, .090, .074], [.560, .082, .090, .079], [.630, .076, .086, .077],
  [.675, .054, .066, .058], [.692, .010, .012, .012],
];
export const HEAD_AT = [0.985, 1.655], HEAD_TILT = -43 * Math.PI / 180;
export const EYE = { u: 0.170, a: 0.315 };
// Legs, top first: x, y, half length, half width
const FRONT = [
  [.440, .99, .02, .02], [.440, .97, .120, .070], [.436, .84, .128, .082], [.430, .70, .100, .074], [.440, .56, .070, .058], [.453, .44, .060, .055],
  [.452, .38, .052, .047], [.446, .29, .039, .037], [.440, .20, .037, .035], [.436, .135, .046, .043], [.450, .085, .039, .039],
  [.464, .055, .053, .050], [.476, .000, .068, .061], [.476, -.001, .01, .01],
];
const REAR = [
  [-.560, 1.16, .02, .02], [-.560, 1.14, .180, .090], [-.550, .98, .225, .122], [-.505, .83, .200, .120], [-.495, .70, .138, .094], [-.560, .58, .086, .066],
  [-.635, .49, .066, .052], [-.645, .42, .053, .047], [-.633, .31, .041, .039], [-.621, .21, .038, .036], [-.613, .135, .047, .043],
  [-.594, .085, .039, .039], [-.580, .055, .053, .050], [-.568, .000, .068, .061], [-.568, -.001, .01, .01],
];

const SPINE_F = 6.6;        // pairs of stripes for each unit along the back
const PIVOT = [-0.18, 1.52]; // the stripes on the haunch fan out from here

function bodyStripe(x, y, sigma) {
  if (x >= PIVOT[0]) return sigma;
  const a = Math.atan2(PIVOT[0] - x, Math.max(PIVOT[1] - y, 0.02));
  return SIGMA0 - a * 0.60 * SPINE_F;
}
let SIGMA0 = 0;

export function buildZebra(detail = 1) {
  const pos = [], att = [], wgt = [], idx = [];
  const vert = (x, y, z, s, t, duty, kind, side, w) => {
    pos.push(x, y, z, s); att.push(t, duty, kind, side); wgt.push(...w); return pos.length / 4 - 1;
  };
  const skin = (rows, cols, at) => {
    const base = pos.length / 4;
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) at(j / rows, i / cols);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const a = base + j * (cols + 1) + i, b = a + cols + 1;
      idx.push(a, b, a + 1, a + 1, b, b + 1);
    }
  };
  const n = (v) => Math.max(3, Math.round(v * detail));

  // The stripe count along the back, measured once
  const dense = 200, sigmaAt = [0];
  for (let k = 1; k <= dense; k++) {
    const a = spline(BODY, (k - 1) / dense * (BODY.length - 1)), b = spline(BODY, k / dense * (BODY.length - 1));
    sigmaAt.push(sigmaAt[k - 1] + Math.hypot(b[0] - a[0], b[1] - a[1]) * SPINE_F);
  }
  const sigma = (v) => { const f = clamp(v, 0, 1) * dense, i = Math.min(Math.floor(f), dense - 1); return mix(sigmaAt[i], sigmaAt[i + 1], f - i); };
  for (let k = 0; k <= dense; k++) if (spline(BODY, k / dense * (BODY.length - 1))[0] >= PIVOT[0]) { SIGMA0 = sigmaAt[k]; break; }
  const SIGMA_END = sigma(0.93);
  const sigmaX = (x) => { let v = 0; for (let k = 0; k <= dense; k++) if (spline(BODY, k / dense * (BODY.length - 1))[0] <= x) v = k / dense; return sigma(v); };
  const S_FRONT = sigmaX(.44);
  const rows = Array.from({ length: dense + 1 }, (_, k) => spline(BODY, k / dense * (BODY.length - 1)));
  const sigmaAtPoint = (x, y) => {           // the body stripe that passes through a point
    let best = 1e9, at = 0;
    for (let k = 60; k <= dense; k++) { const r = rows[k][5] * Math.PI / 180, d = (x - rows[k][0]) * Math.cos(r) + (y - rows[k][1]) * Math.sin(r); if (Math.abs(d) < best) { best = Math.abs(d); at = k; } if (d < 0) break; }
    return sigmaAt[at];
  };

  // Body and neck
  skin(n(26), n(16), (v, u) => {
    const [cx, cy, up, down, wid, tilt] = spline(BODY, v * (BODY.length - 1));
    const a = u * TAU, r = tilt * Math.PI / 180, e = 2 / 2.25;
    const ny = pow(Math.cos(a), e) * (Math.cos(a) > 0 ? up : down), nz = pow(Math.sin(a), e) * wid;
    const x = cx - Math.sin(r) * ny, y = cy + Math.cos(r) * ny;
    const under = (1 - Math.cos(a)) / 2;                       // 0 on the back, 1 on the belly
    const neck = smooth(0.52, 0.95, v * 1.0 > 0 ? cx : 0);
    const duty = 0.55 - 0.42 * smooth(0.72, 1.0, under) * (1 - neck);
    vert(x, y, nz, bodyStripe(x, y, sigma(v)), u * 14, duty, KIND.spine, Math.sign(nz) || 1,
      [smooth(0.15, -0.45, x), smooth(0.45, 0.86, cx + (y - cy) * 0.1), smooth(0.93, 1.0, v), 0]);
  });

  // Head
  const hx = Math.cos(HEAD_TILT), hy = Math.sin(HEAD_TILT);
  skin(n(20), n(16), (v, u) => {
    const [d, up, down, wid] = spline(HEAD, v * (HEAD.length - 1));
    const a = u * TAU, e = 2 / 2.3;
    const ny = pow(Math.cos(a), e) * (Math.cos(a) > 0 ? up : down), nz = pow(Math.sin(a), e) * wid;
    const x = HEAD_AT[0] + hx * d - hy * ny, y = HEAD_AT[1] + hy * d + hx * ny;
    const around = Math.abs(u < .5 ? u * 2 : 2 - u * 2);       // 0 on the brow, 1 under the jaw
    const s = SIGMA_END + d * 9.5 - around * 2.6 * smooth(-.05, .25, d) + 0.5;
    vert(x, y, nz, s, u * 10, mix(0.52, 0.62, smooth(.3, .5, d)), KIND.spine, Math.sign(nz) || 1, [0, 1, 1, d]);
  });

  // Mane: a stiff brush that carries the stripes of the neck
  for (const z of [-1, 1]) skin(n(18), 2, (v, u) => {
    const q = mix(0.50, 0.975, v), [cx, cy, up, , , tilt] = spline(BODY, q * (BODY.length - 1)), r = tilt * Math.PI / 180;
    const tall = 0.120 * smooth(0, .22, v) * mix(1, .85, smooth(.85, 1, v));
    const ny = up * 0.9 + u * tall + 0.01;
    const lean = smooth(.8, 1, v) * .07 * u;
    vert(cx - Math.sin(r) * ny + lean, cy + Math.cos(r) * ny, z * mix(.034, .010, u), sigma(q), 0, u > .75 ? 2 : .55, KIND.spine, z,
      [0, smooth(0.45, 0.86, cx), smooth(.93, 1, q), 0]);
  });

  // Ears
  for (const z of [-1, 1]) skin(n(8), n(9), (v, u) => {
    const a = u * TAU, len = .215 * v, w = .064 * Math.pow(Math.sin(Math.min(1, v * .93 + .07) * Math.PI), .62) + .001;
    const bx = HEAD_AT[0] - .038, by = HEAD_AT[1] + .050;
    vert(bx - .055 * v + Math.cos(a) * w * .74, by + len, z * (.050 + len * .40) + Math.sin(a) * w, v * 2.1 + .32, 0, v > .80 ? 2 : .40, KIND.ear, z, [0, 1, 1, v]);
  });

  // Legs
  const leg = (rows, joints, kind, z0, z1, side) => {
    const col = n(9);
    skin(n(24), col, (v, u) => {
      const [cx, cy, rx, rz] = spline(rows, v * (rows.length - 1)), a = u * TAU, e = 2 / 2.2;
      const x = cx + pow(Math.cos(a), e) * rx, z = side * mix(z1, z0, smooth(0, .9, cy)) + pow(Math.sin(a), e) * rz;
      const own = (J, soft) => 1 - smooth(J[1] - soft, J[1] + soft, cy + (x - cx) * (kind === KIND.rear ? 0 : 0));
      let s, lam = 9.2;
      if (kind === KIND.front) {
        s = mix(sigmaAtPoint(x, cy), S_FRONT + (0.86 - cy) * lam * .92, smooth(.88, .66, cy));
      } else {
        const fan = bodyStripe(Math.min(x, PIVOT[0] - .001), cy, 0);
        const join = bodyStripe(-.50, .72, 0);
        s = mix(fan, join + (.72 - cy) * lam, smooth(.84, .64, cy));
      }
      const duty = cy < (kind === KIND.rear ? .074 : .056) ? 2 : mix(.55, .5, smooth(.85, .45, cy));   // black hooves, from a whole stripe down
      vert(x, cy, z, s, u * 6, duty, kind, side,
        [1, own(joints[1], .07), own(joints[2], .045), own(joints[3], .03)]);
    });
  };
  for (const s of [-1, 1]) { leg(FRONT, JOINTS.front, KIND.front, .125, .105, s); leg(REAR, JOINTS.rear, KIND.rear, .135, .115, s); }

  // Tail
  skin(n(12), n(6), (v, u) => {
    const a = u * TAU, r = v < .55 ? mix(.030, .020, v / .55) : .020 + .040 * Math.sin(smooth(.55, 1.0, v) * Math.PI) ;
    const y = mix(1.17, .50, v), x = -.775 - .07 * smooth(0, .3, v);
    vert(x + Math.cos(a) * r, y, Math.sin(a) * r, v * 9, 0, v > .56 ? 2 : .5, KIND.tail, 1, [v, 0, 0, 0]);
  });

  return { pos: new Float32Array(pos), att: new Float32Array(att), wgt: new Float32Array(wgt), idx: new Uint16Array(idx), count: idx.length };
}
