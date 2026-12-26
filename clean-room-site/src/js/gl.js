// Small WebGL2 kit: programs, matrices, colours and flat shapes. No library.
export const TAU = Math.PI * 2;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
export const seg = (a, b, x) => clamp((x - a) / (b - a));
export const out3 = (x) => 1 - Math.pow(1 - clamp(x), 3);
export const inOut = (x) => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
export const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
export const blend = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
export const C = { ink: rgb('#0a0a0a'), white: rgb('#ffffff'), amber: rgb('#ffb547'), green: rgb('#3ccf8e') };

export function program(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [t, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  let u = null;
  return {
    p,
    // Asking for a uniform waits for the driver, so it happens at first use, not at start
    get u() {
      if (u) return u;
      if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) {
        throw new Error((gl.getProgramInfoLog(p) || '') + gl.getAttachedShaders(p).map((s) => gl.getShaderInfoLog(s) || '').join('\n'));
      }
      u = {};
      const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) || 0;
      for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
      return u;
    },
  };
}

export function perspective(fovy, aspect, near, far) {
  const t = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return new Float32Array([t / aspect, 0, 0, 0, 0, t, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0]);
}
export function lookAt(eye, at, up = [0, 1, 0]) {
  const unit = (v) => { const l = Math.hypot(...v) || 1; return v.map((k) => k / l); };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const z = unit([eye[0] - at[0], eye[1] - at[1], eye[2] - at[2]]), x = unit(cross(up, z)), y = cross(z, x);
  const d = (a) => -(a[0] * eye[0] + a[1] * eye[1] + a[2] * eye[2]);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, d(x), d(y), d(z), 1]);
}
export function mul(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  return o;
}
// Where a point in the 3D world lands on the page, in css pixels
export function toPage(m, x, y, z, W, H) {
  const w = m[3] * x + m[7] * y + m[11] * z + m[15];
  return [((m[0] * x + m[4] * y + m[8] * z + m[12]) / w * .5 + .5) * W, (.5 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / w * .5) * H, w];
}

// Flat shapes in css pixels. Everything is a list of triangles, sent in one go.
export class Flat {
  constructor(gl) {
    this.gl = gl; this.max = 6000; this.a = new Float32Array(this.max * 5); this.n = 0;
    this.prog = program(gl, `#version 300 es
layout(location=0) in vec2 p; layout(location=1) in vec3 c; uniform mat4 uM; out vec3 v;
void main(){ v=c; gl_Position=uM*vec4(p.x,0.,p.y,1.); }`, `#version 300 es
precision mediump float; in vec3 v; out vec4 o; void main(){ o=vec4(v,1.); }`);
    this.vao = gl.createVertexArray(); this.buf = gl.createBuffer();
    gl.bindVertexArray(this.vao); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); gl.bufferData(gl.ARRAY_BUFFER, this.a.byteLength, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 20, 8);
    gl.bindVertexArray(null);
  }
  size(w, h) { this.page = new Float32Array([2 / w, 0, 0, 0, 0, 0, 0, 0, 0, -2 / h, 0, 0, -1, 1, 0, 1]); }
  tri(a, b, c, col) { if (this.n + 3 > this.max) this.flush(); for (const q of [a, b, c]) this.a.set([q[0], q[1], col[0], col[1], col[2]], this.n++ * 5); }
  poly(pts, col) { for (let i = 1; i < pts.length - 1; i++) this.tri(pts[0], pts[i], pts[i + 1], col); return this; }
  rect(x, y, w, h, col) { return this.poly([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], col); }
  line(pts, wide, col) {
    for (let i = 0; i < pts.length - 1; i++) {
      const [a, b] = [pts[i], pts[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, e = wide / 2;
      const dx = (b[0] - a[0]) / l * e, dy = (b[1] - a[1]) / l * e;
      this.poly([[a[0] - dx - dy, a[1] - dy + dx], [b[0] + dx - dy, b[1] + dy + dx], [b[0] + dx + dy, b[1] + dy - dx], [a[0] - dx + dy, a[1] - dy - dx]], col);
    }
    return this;
  }
  tick(x, y, s, wide, col) { return this.line([[x - s * .5, y + s * .02], [x - s * .12, y + s * .38], [x + s * .5, y - s * .36]], wide, col); }
  // With a camera, the shapes lie flat on the ground: x and z in place of x and y
  flush(camera) {
    if (!this.n) return this;
    const gl = this.gl; gl.useProgram(this.prog.p); gl.bindVertexArray(this.vao); gl.disable(gl.DEPTH_TEST);
    gl.uniformMatrix4fv(this.prog.u.uM, false, camera || this.page);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.a.subarray(0, this.n * 5));
    gl.drawArrays(gl.TRIANGLES, 0, this.n); gl.bindVertexArray(null); gl.enable(gl.DEPTH_TEST); this.n = 0; return this;
  }
}
