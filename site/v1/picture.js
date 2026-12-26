// What the number means here: how far one job has come. The ask is 0, the report is 1.
// A plain from low down. Still air, a herd of cells in red dust, everything held at the gate, clear air.

/** Every look has the same names. Each name is a uniform in the picture. ground.js reads `pace` as the speed of its clock. */
export const looks = [
  // the ask: still air, one cell
  { at: 0, top: '#dfe4e4', mid: '#eceae3', low: '#ddd6c6', plain: '#b9ad94', dust: '#d9c7ac', lamp: '#ffffff', herd: 0, lone: 1, haze: 0.05, glare: 0.5, pace: 0.25 },
  // the plan: dust on the horizon
  { at: 0.12, top: '#dcdcd7', mid: '#ecdfd0', low: '#dcc7ac', plain: '#b39a78', dust: '#cf9d78', lamp: '#fff6e6', herd: 0.18, lone: 1, haze: 0.45, glare: 0.5, pace: 0.6 },
  // the run
  { at: 0.42, top: '#7d3520', mid: '#8f3f24', low: '#6b2a17', plain: '#5a2415', dust: '#96452a', lamp: '#d99a74', herd: 1, lone: 0, haze: 1, glare: 0.3, pace: 1 },
  // the gate: nothing moves
  { at: 0.7, top: '#120d0c', mid: '#2a1610', low: '#150d0a', plain: '#1c100b', dust: '#4a2214', lamp: '#e0a27a', herd: 1, lone: 0, haze: 0.8, glare: 0.34, pace: 0 },
  // what waits: the dust sinks
  { at: 0.82, top: '#1b1a1b', mid: '#33241e', low: '#1d1512', plain: '#241812', dust: '#4e2d20', lamp: '#c9a68c', herd: 1, lone: 0, haze: 0.45, glare: 0.22, pace: 0.12 },
  // a pale look in between, or dark and light meet in grey
  { at: 0.91, top: '#c0b3a6', mid: '#dccbb6', low: '#bfab92', plain: '#a38d72', dust: '#cbb294', lamp: '#fff3e2', herd: 0.6, lone: 0, haze: 0.45, glare: 0.4, pace: 0.2 },
  // the report: clear air
  { at: 1, top: '#c3dae2', mid: '#eaf0ea', low: '#dde2d2', plain: '#98a17c', dust: '#e2e5d6', lamp: '#ffffff', herd: 0, lone: 0, haze: 0.04, glare: 0.55, pace: 0.25 },
];
/** The colours that words can sit on, and the two inks. */
export const behind = ['top', 'mid', 'low'];
export const inks = { dark: '#0a0a0a', light: '#ffffff' };

export const picture = `
const float ROWS = 22.;

// A cell of the mark: a square with corners of 8%, 1 inside.
float cell(vec2 q, vec2 side, float soft) {
  vec2 d = abs(q) - side * .92;
  return smoothstep(soft, -soft, length(max(d, 0.)) + min(max(d.x, d.y), 0.) - side.x * .08);
}

vec3 picture(vec2 at, float wide) {
  float h = wide < 1. ? .36 : .37;                   // the horizon
  vec2 p = vec2((at.x - .5) * wide, at.y);
  float below = h - at.y, above = -below;
  float shine = glow(p * vec2(.5, 1.), vec2(pointer.x * .02, h + .10), .24) * glare;

  // Air. The light is always in one place: it is the dust that changes, not the hour.
  vec3 c = mix(mix(mid, top, smoothstep(0., .6, above)), lamp, shine);

  // Two far ridges give the plain its size.
  for (int i = 0; i < 2; i++) {
    float n = float(i), line = h + (.028 - n * .016) + (.024 - n * .010) * layers(vec2(p.x * (1.7 + n * 1.6) + n * 9. + 3., n * 4.), 4);
    c = mix(c, mix(mix(mid, plain, .3 + n * .25), lamp, shine * .5), smoothstep(line + .002, line - .002, at.y));
  }

  // The wall of dust that the herd pushes up behind it. It rises as the herd grows.
  vec2 w = vec2(p.x * 1.5 - clock * .05, at.y * 2.6 - clock * .09);
  float fold = layers(w + .55 * layers(w * 1.8 + 5., 2), 4);
  float wall = haze * (.30 + .34 * layers(vec2(p.x * 1.1 + 2., clock * .03), 2)) * (wide < 1. ? 1.25 : 1.);
  float inside = smoothstep(wall + .10, wall - .20, above + fold * .16) * smoothstep(0., .25, haze);
  vec3 cloud = mix(dust * .74, mix(dust, lamp, .22 + .5 * shine), clamp(.5 + fold * 1.25 + above * .7, 0., 1.));
  c = mix(c, cloud, inside * .82);

  // The plain. Depth is one over the distance below the horizon.
  float far = .1 / max(below, .002);
  vec2 soil = vec2((p.x - pointer.x * .008) * far, far) * 30.;
  float blades = noise(vec2(soil.x * 5., soil.y * .8)) * smoothstep(1.2, .25, far);
  float patches = layers(soil * vec2(.35, .5), 3);
  vec3 land = mix(mix(low, plain, .45 + .55 * smoothstep(0., .3, below)), mid, .8 * smoothstep(.07, 0., below));
  land *= 1. + .13 * blades + .22 * patches * smoothstep(2.5, .3, far);
  land = mix(land, lamp, .5 * shine * smoothstep(.2, 0., below));
  c = mix(c, land, smoothstep(-.001, .002, below));

  // The herd, from the far rows to the near ones. Row and cell keep their numbers as they come closer.
  float run = clock * .9, t = fract(run), first = floor(run);
  for (float i = 0.; i < ROWS; i++) {
    if (herd < .01) break;
    float away = ROWS - i - t;                       // rows from the visitor
    float size = .33 * exp(-.168 * away);            // the height of a cell on the screen
    float feet = h - size * 2.15;
    float near = 1. - away / ROWS;
    float row = mod(first + i, 4096.);
    float gap = size * 1.75;
    float x = p.x / gap + rnd(vec2(row, 7.), 3.).x * 7. + 400.;
    vec3 r = rnd(vec2(floor(x), row), 5.);
    float leap = abs(sin(clock * (8. + 4. * r.y) + r.z * 6.28));
    float up = leap * .42 * size * stride;
    float wide_ = 1. + .16 * stride * smoothstep(.25, 0., leap);
    // A small herd is only the far rows. It comes nearer as it grows, and a new cell grows out of the plain.
    float edge = herd * 1.5 - near - .2 * r.y;
    float own = size * (.40 + .10 * r.z) * smoothstep(0., .05, edge);
    vec2 q = vec2((fract(x) - .5 - (r.y - .5) * .3) * gap, at.y - feet - up - own / wide_);
    float there = step(r.x, .30 + herd * .5) * smoothstep(ROWS, ROWS - 3., away) * step(.004, edge);
    float soft = .0018 + size * (.012 + .03 * stride * near);
    vec3 body = mix(mix(dust, mid, .3) * .8, vec3(.043, .030, .026), smoothstep(-.05, .5, near));
    float lip = smoothstep(own * .82, own, q.y) * (.25 + shine) * .5;
    float shade = there * .42 * smoothstep(1.3, .2, length(vec2(q.x, (at.y - feet) * 4.) / own));
    c = mix(c, c * .4, shade);
    c = mix(c, mix(body, mix(dust, lamp, .6), lip), cell(q, vec2(own * wide_, own / wide_), soft) * there);
    // Dust from the feet of this row lies in front of it and behind the next.
    float high = (at.y - feet) / size;
    float puff = noise(vec2(p.x / size * .5 + row * 3.7 - clock * .4, high * .8 - clock * .5 + row));
    float rise = smoothstep(1.3, -.2, high) * smoothstep(-1.6, -.2, high);
    c = mix(c, mix(dust, lamp, .5 * shine), clamp(haze * rise * smoothstep(ROWS, ROWS - 3., away) * (.24 + .6 * puff) * smoothstep(herd * 1.5 + .15, herd * 1.5, near), 0., .75));
  }

  // One ask is one cell. When the work begins it runs to the horizon and joins the others.
  if (lone > .01) {
    float side = (wide < 1. ? .036 : .042) * lone;
    vec2 q = p - vec2(wide < 1. ? .09 : .46, h - (wide < 1. ? .27 : .17) * lone + side);
    float shadow = smoothstep(side * 1.04, side * .9, abs(q.x + (q.y + side) * .45)) * smoothstep(-side * 5.5, -side, q.y) * step(q.y, -side + .002);
    c = mix(c, c * .6, shadow * .7);
    c = mix(c, vec3(.039), cell(q, vec2(side), .0015));
  }

  // Loose dust in front of everything, thin where the words are.
  float veil = haze * smoothstep(.35, -.2, above) * clamp(.25 + fold, 0., 1.);
  return mix(c, mix(dust, lamp, .5 * shine), clamp(veil * .5, 0., .6));
}`;
