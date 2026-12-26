// Draws any one moment of the story at any size. Used to make the still pictures and to look at scenes one by one.
import { Show } from './scenes.js';
window.still = (o) => {
  const c = document.createElement('canvas'), gl = c.getContext('webgl2', { antialias: true, alpha: false, stencil: true, preserveDrawingBuffer: true });
  c.width = o.w * o.dpr; c.height = o.h * o.dpr; c.style.cssText = `width:${o.w}px;height:${o.h}px;display:block`; document.body.replaceChildren(c);
  const show = new Show(gl); show.size(o.w, o.stage || o.h, o.h, o.dpr); for (let i = 0; show.build(i); i++);
  const w = o.w, h = o.stage || o.h, tall = show.tall;
  const rects = o.rects || (tall ? { open: [w * .5, h * .74, w * .47, h * .20], star: [w * .5, h * .80, w * .40, h * .14] } : { open: [w * .31, h * .53, w * .26, h * .30], star: [w * .5, h * .81, w * .24, h * .13] });
  const s = { T: o.T, run: o.run ?? 1, t: 0, dt: 9, drift: 0, open: 1, grow: 1, blink: 0, yes: o.yes || 0, hot: 0, ptr: { x: 0, y: 0, on: 0, ...(o.ptr || {}) }, rects, low: o.low || {} }; let big = null;
  if (o.star) { show.s = s; big = show.star({ s, lift: 0, rise: 0, ping: 0 }); } else show.draw(s);
  const label = document.createElement('div'); label.style.cssText = 'position:absolute;left:0;top:0;font:700 20px Geist,sans-serif'; 
  if (o.words !== false) for (const [id, s] of Object.entries(show.sheets)) {
    const d = document.createElement('div'); d.textContent = (o.text || {})[id] || id; d.style.cssText = `position:absolute;left:0;top:0;width:${s.w}px;height:${s.h}px;padding:${s.h * .1}px;box-sizing:border-box;font:800 ${s.h * .2}px/1.05 Geist,sans-serif;letter-spacing:-.03em;transform-origin:50% 0;transform:translate(${s.x - s.w / 2}px,${s.y}px) rotate(${s.a}rad);opacity:${+s.show}`; document.body.append(d);
  }
  return { big, grid: show.grid(), tags: show.tags, sheets: show.sheets, bars: show.bars, pupil: show.pupil, renderer: gl.getParameter(gl.RENDERER) };
};
