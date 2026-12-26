// Draws zebras. The gallop, the hard stop and the look towards you all happen on the graphics chip.
import { program, TAU } from './gl.js';
import { buildZebra, JOINTS, HEAD_AT, HEAD_TILT, EYE } from './zebra.js';

const f = (v) => { const s = String(+v.toFixed(5)); return /[.e]/.test(s) ? s : s + '.0'; };
const v2 = (a) => `vec2(${f(a[0])},${f(a[1])})`;
const J = JOINTS;

const VERT = `#version 300 es
precision highp float;
layout(location=0) in vec4 aP;   // where, and which stripe
layout(location=1) in vec4 aQ;   // around, how black, kind, side
layout(location=2) in vec4 aW;   // bone weights
layout(location=3) in vec4 iA;   // x, z, heading, size
layout(location=4) in vec4 iB;   // stride 0..1, chequered 0..1, far 0..1, blink 0..1
layout(location=5) in vec4 iC;   // run 0..1, brace 0..1, turn, nod
uniform mat4 uVP; uniform float uNeck;
uniform vec4 uFlat;              // ground shadow: x and z slant, on
out vec3 vB; out vec4 vS; flat out vec4 vI; out vec3 vHead; out float vNeck;
const float TAU = 6.2831853;
vec2 rot(vec2 p, float a){ float c=cos(a), s=sin(a); return vec2(c*p.x-s*p.y, s*p.x+c*p.y); }
vec2 rotAt(vec2 p, vec2 o, float a){ return rot(p-o,a)+o; }
float bump(float t, float c, float w){ float d=abs(fract(t-c+.5)-.5)/w; return d<1. ? .5+.5*cos(d*3.14159) : 0.; }
void main(){
  vec3 p = aP.xyz;
  float kind = aQ.z, side = aQ.w, st = iB.x, run = iC.x, brace = iC.y;
  float still = 1. - max(run, brace);
  // spine: the back bends and stretches with each stride
  float flex = run * .20 * sin(TAU*(st+.02));
  if (kind == 1.) {
    float t = st + (side > 0. ? .40 : .52);
    float w = cos(TAU*t);
    float sh = run*(.42*w + .02) + brace*.62;
    float el = run*(.16*w + .62*bump(t,.74,.27)) + brace*.10;
    float kn = -run*1.75*bump(t,.66,.30) - brace*.04;
    float fe = run*(-1.05*bump(t,.62,.32) + .25*bump(t,.20,.22)) + brace*.30;
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.front[3])}, fe), aW.w);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.front[2])}, kn), aW.z);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.front[1])}, el), aW.y);
    float in0 = smoothstep(1.02,.80,aP.y);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.front[0])}, sh), in0);
  } else if (kind == 2.) {
    float t = st + (side > 0. ? .0 : .11);
    float w = cos(TAU*t);
    float hi = run*(.52*w + .10) + brace*.50;
    float sf = -run*(.10 + .72*bump(t,.70,.30)) - brace*.55;
    float ho = run*(.05 + 1.05*bump(t,.68,.30)) + brace*.45;
    float fe = run*(-.95*bump(t,.62,.30) + .2*bump(t,.2,.2)) + brace*.1;
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.rear[3])}, fe), aW.w);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.rear[2])}, ho), aW.z);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.rear[1])}, sf), aW.y);
    float in0 = smoothstep(1.12,.78,aP.y);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.rear[0])}, hi), in0);
    p.xy = rotAt(p.xy, ${v2(J.spine)}, flex);
  } else if (kind == 3.) {
    float a = -run*(1.05+.25*sin(TAU*st)) - .12 + brace*-.5;
    p.xy = mix(p.xy, rotAt(p.xy, vec2(-.775,1.16), a*(1.-.45*aW.x)), smoothstep(0.,.35,aW.x));
    p.xy = rotAt(p.xy, ${v2(J.spine)}, flex);
  } else {
    float wn = aW.y, wh = aW.z;
    if (kind == 4.) {                              // ears prick up, or fold back in a run
      p.xy = rotAt(p.xy, ${v2([HEAD_AT[0], HEAD_AT[1] + .09])}, run*.55 + .06*sin(st*40.)*0. - .12*(1.-run));
    }
    // head first, then neck
    float nod = iC.w + run*(-.10+.10*sin(TAU*(st+.30))) + brace*.30;
    float neckA = run*(-.30+.10*sin(TAU*(st+.20))) + brace*.16 + uNeck;
    vec2 P = ${v2(J.poll)};
    p.xy = mix(p.xy, rotAt(p.xy, P, nod), wh);
    float ty = iC.z*.55*wh;
    vec2 q = rot(vec2(p.x-P.x, p.z), ty); p.x = mix(p.x, P.x+q.x, wh); p.z = mix(p.z, q.y, wh);
    vec2 N = ${v2(J.neck)};
    p.xy = mix(p.xy, rotAt(p.xy, N, neckA), wn);
    float ny = iC.z*.60*wn;
    q = rot(vec2(p.x-N.x+.06, p.z), ny); p.x = mix(p.x, N.x-.06+q.x, wn); p.z = mix(p.z, q.y, wn);
    p.xy = mix(p.xy, rotAt(p.xy, ${v2(J.spine)}, flex), aW.x);
  }
  // whole body: pitch, bounce, sit back when it brakes
  float pitch = run*.085*sin(TAU*(st+.72)) + brace*.12;
  p.xy = rotAt(p.xy, vec2(0.,1.), pitch);
  p.y += run*(.055*sin(TAU*(st+.86)) + .035) - brace*.10;
  p *= iA.w;
  float c = cos(iA.z), s = sin(iA.z);
  vec3 w = vec3(c*p.x + s*p.z, p.y, -s*p.x + c*p.z);
  if (uFlat.z > .5) { float h = max(w.y, 0.); w.x += uFlat.x*h; w.z += uFlat.y*h; w.y = 0.; }
  w.x += iA.x; w.z += iA.y;
  gl_Position = uVP * vec4(w,1.);
  vB = aP.xyz; vS = vec4(aP.w, aQ.x, aQ.y, kind); vI = vec4(iB.y, iB.z, iB.w, iC.z);
  vNeck = (kind==0. || kind==4.) ? .5*(aW.y+aW.z) : 0.;
  vec2 h = aP.xy - ${v2(HEAD_AT)};
  float hc = ${f(Math.cos(HEAD_TILT))}, hs = ${f(Math.sin(HEAD_TILT))};
  vHead = vec3(hc*h.x + hs*h.y, -hs*h.x + hc*h.y, (kind==0. && aW.z > .99) ? 1. : 0.);
}`;

const FRAG = `#version 300 es
precision highp float;
in vec3 vB; in vec4 vS; flat in vec4 vI; in vec3 vHead; in float vNeck;
uniform vec3 uInk, uPaper, uHaze, uEye; uniform vec4 uFlat; uniform vec3 uShade; uniform vec2 uGaze; uniform float uGrow, uOnly, uBare;
out vec4 o;
float band(float s, float duty){           // 1 = black
  float d = abs(fract(s)-.5)*2.;           // 0 mid black, 1 mid white
  float w = fwidth(s)*2.;
  float k = smoothstep(duty+w, duty-w, d);
  return mix(k, duty, smoothstep(.6, 1.6, w));
}
void main(){
  if (uFlat.z > .5) { o = vec4(uShade,1.); return; }
  float duty = vS.z, k;
  float s = vS.x + .10*sin(vB.x*9.+vB.y*7.)*(vS.w<.5 ? 1. : vS.w<2.5 ? smoothstep(.62,.86,vB.y) : 0.);
  vec2 e = vec2(1e3);
  if (vHead.z > .5) {
    float round_ = 1. - abs(vS.y/5. - 1.);          // 0 on the brow, 1 under the jaw
    e = vec2(vHead.x - ${f(EYE.u)}, (${f(EYE.a)} - round_)*.36);
    s += .6*smoothstep(.15,.03,length(e));
  }
  if (duty > 1.5) k = 1.; else k = band(s, clamp(duty*uGrow,0.,1.2));
  if (vI.x > .5 && duty < 1.5) {           // the one that checks is chequered
    float a = band(s, .5), b = band(vS.y, .5), w = fwidth(s)*2.;
    k = a + b - 2.*a*b;
    if (abs(vS.w-1.5) < 1.) {              // on a leg, the row that the hoof would cut short stays black
      float row = floor((s + (vB.y-.056)*(vS.w > 1.5 ? 9.2 : 8.464))*2. - .5);
      k = max(k, smoothstep(-w, w, s*2. - .5 - row));
    }
  }
  if (vHead.z > .5) {
    float w = fwidth(vHead.x) + fwidth(vHead.y);
    // black nose
    k = max(k, smoothstep(.500-w,.500+w, vHead.x + .30*max(0.,-vHead.y)));
    // nostril
    float n = length((vHead.xy-vec2(.615,.020))*vec2(1.,1.5));
    k = min(k, 1.-smoothstep(.021+w*.6,.021-w*.6,n)*step(.02,abs(vB.z)));
    // mouth
    float m = abs(vHead.y + .040 - .10*(vHead.x-.55));
    k = min(k, 1.-smoothstep(.004+w,.004-w,m)*step(.53,vHead.x)*step(.02,abs(vB.z)));
  }
  vec3 paper = mix(uPaper, uHaze, vI.y), col = mix(paper, uInk, k);
  if (vHead.z > .5 && uBare < .5) {
    // eye: black almond, amber iris, level pupil, one white glint
    vec2 q = e/vec2(.066,.052); q.y += .20*q.x*q.x - .06;
    float lid = 1. - vI.z*1.9;
    float al = length(q), W = clamp(fwidth(al)*.75, .0005, .5);
    float ring = smoothstep(1.5+W,1.5-W,al);
    col = mix(col, uInk, ring);
    float open = smoothstep(.98+W,.98-W,al) * smoothstep(lid+W, lid-W, q.y);
    vec2 g = q - uGaze*.28;
    vec3 iris = uEye;
    iris = mix(iris, uInk, smoothstep(1.+W,1.-W, max(abs(g.x)/.52, abs(g.y)/.30)));
    vec2 hl = abs(g - vec2(.30,.34)); iris = mix(iris, vec3(1.), smoothstep(.13+W,.13-W, max(hl.x,hl.y)));
    col = mix(col, iris, open);
  }
  o = vec4(col,1.);
  if (vNeck < uOnly-.01) discard;
}`;

const turnAt = (p, o, a) => { const c = Math.cos(a), s = Math.sin(a), x = p[0] - o[0], y = p[1] - o[1]; p[0] = o[0] + c * x - s * y; p[1] = o[1] + s * x + c * y; };
const spin = (p, x0, a) => { const c = Math.cos(a), s = Math.sin(a), x = p[0] - x0, z = p[2]; p[0] = x0 + c * x - s * z; p[2] = s * x + c * z; };

// The same head movement as in the shader, for one point. d and n run along and across the head.
export function headPoint(q, d, n, z = 0) {
  const c = Math.cos(HEAD_TILT), s = Math.sin(HEAD_TILT), run = q.run || 0, brace = q.brace || 0, st = q.st || 0, turn = q.turn || 0;
  const p = [HEAD_AT[0] + c * d - s * n, HEAD_AT[1] + s * d + c * n, z];
  const nod = (q.nod || 0) + run * (-.10 + .10 * Math.sin(TAU * (st + .30))) + brace * .30;
  const neck = run * (-.30 + .10 * Math.sin(TAU * (st + .20))) + brace * .16 + (q.neck || 0);
  turnAt(p, J.poll, nod); spin(p, J.poll[0], turn * .55); turnAt(p, J.neck, neck); spin(p, J.neck[0] - .06, turn * .60);
  const pitch = run * .085 * Math.sin(TAU * (st + .72)) + brace * .12;
  turnAt(p, [0, 1], pitch); p[1] += run * (.055 * Math.sin(TAU * (st + .86)) + .035) - brace * .10;
  const k = q.size || 1, yc = Math.cos(q.yaw || 0), ys = Math.sin(q.yaw || 0);
  return [k * (yc * p[0] + ys * p[2]), k * p[1], k * (-ys * p[0] + yc * p[2]), HEAD_TILT + nod + neck + pitch];
}

// A point on the body of a zebra that is seen from its side, and how far the body leans there. The same movement as in the shader
export function bodyPoint(q, x, y) {
  const run = q.run || 0, brace = q.brace || 0, st = q.st || 0, pitch = run * .085 * Math.sin(TAU * (st + .72)) + brace * .12, p = [x, y, 0];
  turnAt(p, [0, 1], pitch); return [p[0], p[1] + run * (.055 * Math.sin(TAU * (st + .86)) + .035) - brace * .10, 0, pitch];
}

// Where an eye sits on the head: its middle, one step towards the nose, one step up. side: 1 or -1
export function eyeOn(q, side) {
  const at = (d, around) => { const a = around / 2 * TAU, e = 2 / 2.3; return headPoint(q, d, Math.pow(Math.max(Math.cos(a), 0), e) * .117, side * Math.pow(Math.sin(a), e) * .111); };
  const m = at(EYE.u, EYE.a), f0 = at(EYE.u + .066, EYE.a), u0 = at(EYE.u, EYE.a - .144);
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], len = (v) => Math.hypot(...v), f1 = sub(f0, m), u1 = sub(u0, m), k = .066 / len(f1), j = .066 / len(u1);
  return { at: m.slice(0, 3), nose: f1.map((v) => v * k), up: u1.map((v) => v * j) };
}

// A camera for one zebra. The point `key` of the zebra lands exactly at (x, y) on the page.
// unit: css pixels for one unit of zebra. from: the spot on the page that we look at straight on.
export function place(x, y, unit, W, H, { dist = 9, roll = 0, key = [0, 0, 0], from = [x, y] } = {}) {
  const c = Math.cos(roll), s = Math.sin(roll), kx = 2 * unit / W, ky = 2 * unit / H, A = 2 * from[0] / W - 1, B = 1 - 2 * from[1] / H;
  const w = 1 + key[2] / dist, dx = 2 * (x - from[0]) / W, dy = -2 * (y - from[1]) / H;
  return new Float32Array([kx * c, ky * s, 0, 0, -kx * s, ky * c, 0, 0, -A / dist, -B / dist, -.12, -1 / dist,
    A * w + dx + kx * (s * key[1] - c * key[0]), B * w + dy - ky * (s * key[0] + c * key[1]), 0, w]);
}

export class Herd {
  constructor(gl, max) { this.gl = gl; this.max = max; this.prog = program(gl, VERT, FRAG); this.lods = []; this.data = new Float32Array(max * 12); }
  add(detail) { this.lods.push(this.upload(buildZebra(detail))); }
  upload(m) {
    const gl = this.gl, vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    [m.pos, m.att, m.wgt].forEach((d, i) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 0, 0);
    });
    const inst = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, inst); gl.bufferData(gl.ARRAY_BUFFER, this.max * 48, gl.DYNAMIC_DRAW);
    for (let i = 0; i < 3; i++) { gl.enableVertexAttribArray(3 + i); gl.vertexAttribPointer(3 + i, 4, gl.FLOAT, false, 48, i * 16); gl.vertexAttribDivisor(3 + i, 1); }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, m.idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, inst, count: m.count };
  }
  // list: rows of { x, z, yaw, size, st, chk, far, blink, run, brace, turn, nod }
  draw(vp, list, look, lod = 0) {
    const gl = this.gl, L = this.lods[Math.min(lod, this.lods.length - 1)], d = this.data; let n = 0;
    if (!L) return;
    for (const q of list) {
      if (n >= this.max) break;
      const o = n++ * 12;
      d[o] = q.x || 0; d[o + 1] = q.z || 0; d[o + 2] = q.yaw || 0; d[o + 3] = q.size || 1; d[o + 4] = q.st || 0; d[o + 5] = q.chk || 0;
      d[o + 6] = q.far || 0; d[o + 7] = q.blink || 0; d[o + 8] = q.run || 0; d[o + 9] = q.brace || 0; d[o + 10] = q.turn || 0; d[o + 11] = q.nod || 0;
    }
    if (!n) return;
    const U = this.prog.u;
    gl.useProgram(this.prog.p); gl.bindVertexArray(L.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, L.inst); gl.bufferSubData(gl.ARRAY_BUFFER, 0, d.subarray(0, n * 12));
    gl.uniformMatrix4fv(U.uVP, false, vp);
    gl.uniform3fv(U.uInk, look.ink); gl.uniform3fv(U.uPaper, look.paper); gl.uniform3fv(U.uHaze, look.haze || look.paper); gl.uniform3fv(U.uEye, look.eye);
    gl.uniform2f(U.uGaze, look.gaze?.[0] || 0, look.gaze?.[1] || 0); gl.uniform1f(U.uGrow, look.grow ?? 1); gl.uniform1f(U.uNeck, look.neck || 0); gl.uniform1f(U.uOnly, look.only || 0); gl.uniform1f(U.uBare, look.bare ? 1 : 0);
    gl.enable(gl.DEPTH_TEST);
    if (look.shade) {
      gl.uniform4f(U.uFlat, look.slant[0], look.slant[1], 1, 0); gl.uniform3fv(U.uShade, look.shade);
      gl.disable(gl.DEPTH_TEST); gl.drawElementsInstanced(gl.TRIANGLES, L.count, gl.UNSIGNED_SHORT, 0, n); gl.enable(gl.DEPTH_TEST);
    }
    gl.uniform4f(U.uFlat, 0, 0, 0, 0); gl.uniform3f(U.uShade, 0, 0, 0);
    gl.drawElementsInstanced(gl.TRIANGLES, L.count, gl.UNSIGNED_SHORT, 0, n);
    gl.bindVertexArray(null);
  }
}
