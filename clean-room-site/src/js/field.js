// The stripes and the eye. The stripes are the paths that water takes round two stones.
// One stone is the eye. The other is the plain white island that the words sit on.
// Below them is the face with the star: there every stripe starts at the star.
import { program } from './gl.js';

const EYE = `
uniform vec3 uInk, uPaper, uIris; uniform vec2 uGaze, uPupil; uniform float uOpen, uLight;
// q: the eye in its own units. 1 is half its width, y goes up. px: one screen pixel in those units.
vec4 eye(vec2 q, float px){
  float r = length(q/vec2(1.34,.94));
  float on = smoothstep(1.+px,1.-px,r);
  vec3 col = uInk;
  float ax = clamp(1.-q.x*q.x,0.,1.), sk = q.x*.10;
  float up = .66*pow(ax,.92)*(1.-sk) , lo = -.52*pow(ax,1.02)*(1.+sk);
  float top = mix(lo, up, uOpen);
  float cy = mix(-.30,.84,uOpen)*pow(clamp(1.-q.x*q.x*.76,0.,1.),.78), e = smoothstep(1.06,.40,abs(q.x));
  col = mix(col, uPaper, smoothstep(.036*e+px,.036*e-px,abs(q.y-cy))*step(.02,e));
  vec2 g = q - uGaze*vec2(.20,.11);
  float rad = length(g), aw = max(fwidth(rad)*1.2,1e-4);
  float a = atan(g.y,g.x)*44./6.2831853, ray = abs(fract(a)-.5)*2.;
  vec3 iris = mix(uIris, mix(uIris,uInk,.32), smoothstep(-aw,aw, rad-(.80-.17*ray)));
  vec2 pb = vec2(.42,.155)*uPupil; float pr = min(pb.y,.11*uPupil.y); vec2 dq = abs(g)-pb+pr;
  float pd = length(max(dq,0.))+min(max(dq.x,dq.y),0.)-pr;
  iris = mix(iris, uInk, smoothstep(px,-px,pd));
  // the light in the eye is three small blocks in a row
  for (int i=0;i<3;i++){ vec2 h = abs(g-vec2(.20+.145*float(i),.335)); iris = mix(iris, uPaper, smoothstep(.050+px,.050-px,max(h.x,h.y))*uLight); }
  float inside = min(top-q.y, q.y-lo);
  col = mix(col, iris, smoothstep(-px,px,inside)*step(.004,uOpen)*step(abs(q.x),1.));
  return vec4(col,on);
}`;

const FULL = `#version 300 es
layout(location=0) in vec2 a; void main(){ gl_Position=vec4(a*4.-1.,0.,1.); }`;

const FIELD = `#version 300 es
precision highp float;
uniform vec2 uRes; uniform float uDpr;
uniform vec3 uEyeAt;                       // x, y, half width
uniform vec4 uRect;                        // the island for the words: middle x, y, half width, half height
uniform float uLevel, uHold;               // which white stripe swells up to make that island, and how far it has got
uniform vec3 uDent;                        // pointer x, y, strength
uniform float uPeriod, uTilt, uSwell, uShift, uDuty, uTurn;
uniform float uSpill;                      // how far the amber has run out of the eye, over the white
out vec4 o;
${EYE}
mat2 R(float a){ float c=cos(a), s=sin(a); return mat2(c,s,-s,c); }
void main(){
  vec2 p = vec2(gl_FragCoord.x, uRes.y*uDpr-gl_FragCoord.y)/uDpr;
  vec2 P = R(uTilt)*(p-uEyeAt.xy);
  float r = max(length(P/(uEyeAt.z*vec2(1.34,.94))),1.), far = 1.-1./(r*r);
  float u = uEyeAt.z;
  float psi = P.y*far;
  psi += uSwell*far*far*uPeriod*(.62*sin(P.x/u*.83+1.3+uShift)+.24*sin(P.x/u*1.9-.4-uShift*1.6+P.y/u*.5));
  vec2 Q = R(uTilt)*(p-uDent.xy); float rq = length(Q)/(uPeriod*1.15);
  psi -= uDent.z*far*Q.y*.62*exp(-rq*rq);
  vec2 b = abs(p-uRect.xy)/max(uRect.zw,vec2(.01)); float rt = max(pow(pow(b.x,6.)+pow(b.y,6.),1./6.),1.);
  psi = mix(psi, uLevel*uPeriod, uHold*pow(rt,-3.)*smoothstep(1.,1.20,r));
  float s = psi/uPeriod, k = floor(s+.5), d = abs(s-k)*2.;
  float w = fwidth(s)*1.7+1e-4;
  float ink = smoothstep(uDuty+w,uDuty-w,d)*smoothstep(0.,w*1.4,uDuty);
  float far2 = length(p-uEyeAt.xy);
  vec3 col = mix(mix(uPaper,uIris,smoothstep(uSpill+.7,uSpill-.7,far2)),uInk,ink);
  vec2 q = (p-uEyeAt.xy)/uEyeAt.z; q.y=-q.y; q = R(uTurn)*q;
  vec4 e = eye(q, .75/uEyeAt.z);
  o = vec4(mix(col,e.rgb,e.a),1.);
}`;

const LONE = `#version 300 es
layout(location=0) in vec2 a; uniform vec2 uRes, uAt; uniform vec4 uAxes; out vec2 q;   // uAxes: where one step right and one step up in the eye lead on the page
void main(){ q=(a*2.-1.)*vec2(1.36,.96); vec2 p=uAt+uAxes.xy*q.x+uAxes.zw*q.y;
  gl_Position=vec4(p.x/uRes.x*2.-1.,1.-p.y/uRes.y*2.,0.,1.); }`;
const LONE_F = `#version 300 es
precision highp float; in vec2 q; out vec4 o;
${EYE}
void main(){ vec4 e=eye(q,.6*max(length(vec2(dFdx(q.x),dFdy(q.x))),length(vec2(dFdx(q.y),dFdy(q.y))))); o=e; }`;

// A zebra looks straight at you. uEyes: how far each eye is from the middle, how high, half its width, and its lean. uStar: height, size.
// uNose: middle height, half width, half height. uCurl, the nostrils: how far from the middle, height, size. uRays: how many pairs of stripes leave the star on each side.
export const POINT = .5;                     // the inner corners of the star, in parts of the outer ones
const FACE = `#version 300 es
precision highp float;
uniform vec2 uRes; uniform float uDpr, uRays, uPing;
uniform vec4 uEyes; uniform vec3 uNose, uCurl; uniform vec2 uStar; out vec4 o;
${EYE}
float starAt(vec2 p){                        // 1 on the edge of a star with five points
  float a=atan(p.x,p.y), s=.62831853, l=length(p); a=abs(mod(a+s,2.*s)-s);
  vec2 q=l*vec2(cos(a),sin(a)), b=${POINT.toFixed(2)}*vec2(cos(s),sin(s)), e=b-vec2(1.,0.), n=normalize(vec2(e.y,-e.x)); return dot(q,n)/dot(vec2(1.,0.),n);
}
void main(){
  vec2 p = vec2(gl_FragCoord.x, uRes.y*uDpr-gl_FragCoord.y)/uDpr, c = vec2(abs(p.x-uRes.x*.5), p.y-uStar.x);
  float l = length(c)/uStar.y, th = atan(c.x,c.y)/3.14159265*uRays;      // 0 straight down, uRays straight up
  float psi = th + .30*sin(l*.95+1.2)*smoothstep(1.2,3.5,l)*sin(th*3.14159265/uRays);
  vec2 E = vec2(uEyes.x, uEyes.y-uStar.x), e = (c-E)/uEyes.z; float k = cos(uEyes.w), j = sin(uEyes.w); e = mat2(k,-j,j,k)*e;
  float home = floor(atan(E.x,E.y)/3.14159265*uRays+.5), r = max(length(e/vec2(1.34,.94)),1.);
  psi = mix(psi, home, smoothstep(4.,1.,r)/(r*r*r));                       // they flow round the eyes
  vec2 n = abs(vec2(c.x, p.y-uNose.x))/uNose.yz; float rn = pow(pow(n.x,2.8)+pow(n.y,2.8), 1./2.8);
  psi = mix(psi, 0., pow(max(rn,1.),-4.));                                 // and round the nose
  psi += uPing*.55*sin(l*4.-uPing*9.)*exp(-l*.35);
  float d = abs(psi-floor(psi+.5))*2., w = fwidth(psi)*1.7+1e-4, ink = smoothstep(.5+w,.5-w,d);
  float rs = starAt(vec2(c.x,-c.y)/uStar.y)/1.32, ws = fwidth(rs);
  ink = max(ink, max(smoothstep(1.+ws,1.-ws,rs), smoothstep(1.01,.995,rn)));
  // two nostrils, bright curls on the black nose
  vec2 h = (vec2(c.x, p.y)-uCurl.xy)/uCurl.z; h = mat2(.88,.47,-.47,.88)*h;
  float n1 = length(h*vec2(1.,.72)), hw = fwidth(n1); ink = min(ink, 1.-smoothstep(1.+hw,1.-hw,n1)*smoothstep(.93-hw,.93+hw,length((h-vec2(-.20,-.16))*vec2(1.06,.76))));
  e.y = -e.y; vec4 y = eye(e, .75/uEyes.z); o = vec4(mix(mix(uPaper,uInk,ink),y.rgb,y.a),1.);
}`;

export class Field {
  constructor(gl) {
    this.gl = gl; this.full = program(gl, FULL, FIELD); this.vao = gl.createVertexArray();
    gl.bindVertexArray(this.vao); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0); gl.bindVertexArray(null);   // the four corners of a square
  }
  look(U, o) {
    const gl = this.gl;
    gl.uniform3fv(U.uInk, o.ink); gl.uniform3fv(U.uPaper, o.paper); gl.uniform3fv(U.uIris, o.iris);
    gl.uniform2f(U.uGaze, o.gaze[0], o.gaze[1]); gl.uniform1f(U.uOpen, o.open); gl.uniform1f(U.uLight, o.light ?? 1);
    const p = o.pupil ?? 1; gl.uniform2f(U.uPupil, p[0] ?? p, p[1] ?? p);
  }
  draw(o) {
    const gl = this.gl, U = this.full.u; gl.useProgram(this.full.p); gl.bindVertexArray(this.vao); gl.disable(gl.DEPTH_TEST);
    gl.uniform2f(U.uRes, o.w, o.h); gl.uniform1f(U.uDpr, o.dpr);
    gl.uniform3f(U.uEyeAt, ...o.eye); gl.uniform4f(U.uRect, ...o.rect); gl.uniform3f(U.uDent, ...o.dent);
    gl.uniform1f(U.uPeriod, o.period); gl.uniform1f(U.uTilt, o.tilt); gl.uniform1f(U.uSwell, o.swell); gl.uniform1f(U.uShift, o.shift);
    gl.uniform1f(U.uLevel, o.level); gl.uniform1f(U.uHold, o.hold ?? 1); gl.uniform1f(U.uDuty, o.duty); gl.uniform1f(U.uTurn, o.turn); gl.uniform1f(U.uSpill, o.spill || -9);
    this.look(U, o);
    gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindVertexArray(null); gl.enable(gl.DEPTH_TEST);
  }
  // The face with the star. Each eye looks its own way, so it is drawn in two halves
  face(o) {
    this.two ||= program(this.gl, FULL, FACE);
    const gl = this.gl, U = this.two.u, mid = Math.round(o.w * o.dpr / 2), high = Math.round(o.h * o.dpr); gl.useProgram(this.two.p); gl.bindVertexArray(this.vao); gl.disable(gl.DEPTH_TEST);
    gl.uniform2f(U.uRes, o.w, o.h); gl.uniform1f(U.uDpr, o.dpr); gl.uniform4f(U.uEyes, ...o.eyes); gl.uniform2f(U.uStar, ...o.star); gl.uniform3f(U.uNose, ...o.nose); gl.uniform3f(U.uCurl, ...o.curl); gl.uniform1f(U.uRays, o.rays); gl.uniform1f(U.uPing, o.ping);
    gl.enable(gl.SCISSOR_TEST);
    for (const [k, x, w] of [[0, 0, mid], [1, mid, mid + 2]]) { gl.scissor(x, 0, w, high); this.look(U, { ...o, gaze: o.gazes[k] }); gl.drawArrays(gl.TRIANGLES, 0, 3); }
    gl.disable(gl.SCISSOR_TEST); gl.bindVertexArray(null); gl.enable(gl.DEPTH_TEST);
  }
  // The same eye on its own, placed on a face
  lone(o) {
    this.one ||= program(this.gl, LONE, LONE_F);
    const gl = this.gl, U = this.one.u; gl.useProgram(this.one.p); gl.bindVertexArray(this.vao); gl.disable(gl.DEPTH_TEST);
    gl.uniform2f(U.uRes, o.w, o.h); gl.uniform2f(U.uAt, o.at[0], o.at[1]); gl.uniform4f(U.uAxes, ...o.axes);
    this.look(U, o);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.disable(gl.BLEND); gl.bindVertexArray(null); gl.enable(gl.DEPTH_TEST);
  }
}
