// Stampede. ScrollCraft pins the story and says how far the reader is. This file draws that moment,
// and keeps every word on its own ground. Nothing here moves the page by itself.
import { Show, CUTS, NEEDS, due, gone, setPace, slats, toT, toP } from './scenes.js';
import { clamp, mix, seg, out3 } from './gl.js';
import { here, look } from './bar.js';

const root = document.documentElement, pick = (s) => document.querySelector(s), all = (s) => [...document.querySelectorAll(s)];
const told = pick('.told'), key = /Mac/.test(navigator.platform) ? 'Command' : 'Control';

// ---- the one line to copy ----
for (const b of all('.copy')) {
  const code = b.parentNode.querySelector('code'), line = code.textContent; let back;
  b.setAttribute('aria-label', 'Copy ' + line);
  b.addEventListener('click', async () => {
    let ok = true;
    try { await navigator.clipboard.writeText(line); } catch {
      getSelection().selectAllChildren(code); try { ok = document.execCommand('copy'); } catch { ok = false; }
    }
    clearTimeout(back); b.textContent = ok ? 'Copied' : 'Selected'; b.parentNode.classList.toggle('done', ok); told.textContent = ok ? 'Copied. Now paste it into your AI app.' : `Selected. Press ${key} C to copy.`;
    back = setTimeout(() => { b.textContent = 'Copy'; b.parentNode.classList.remove('done'); told.textContent = ''; }, 2600);
  });
}

// ---- the hoof on Stompy's button stamps each time the reader gets there ----
const hoof = pick('.stomp');
if (matchMedia('(prefers-reduced-motion: no-preference)').matches) new IntersectionObserver(([e]) => hoof.classList.toggle('up', !e.isIntersecting), { rootMargin: '0px 0px -14%' }).observe(hoof);

// ---- the switch to the other version of this website ----
// The link opens at once. While that page loads, this one shuts its eye. When the reader comes back, or the page does not come, it opens again.
const other = pick('.switch a');
if (other) {
  let late; const away = (on) => { clearTimeout(late); root.classList.toggle('away', on); };
  other.addEventListener('click', (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; away(true); late = setTimeout(away, 6000, false); });
  addEventListener('pagehide', () => away(false)); addEventListener('pageshow', () => away(false));
}

// ---- yes ----
const yes = { button: pick('.yes'), went: pick('.went'), on: false, change() {} };
yes.set = (on) => {
  yes.on = on; yes.button.setAttribute('aria-pressed', on); yes.went.hidden = !on; pick('#stop').classList.toggle('said', on); told.textContent = on ? yes.went.textContent : ''; yes.change();
  if (on && !root.classList.contains('live')) scrollBy({ top: Math.min(0, yes.went.firstElementChild.getBoundingClientRect().top - 72), behavior: 'instant' });   // when the header would cover the answer
  clearTimeout(yes.told); yes.told = setTimeout(() => { told.textContent = ''; }, 2600);
};
yes.button.disabled = false; yes.button.addEventListener('click', () => yes.set(!yes.on));

// ---- a reader with spacing or a font of their own, whose browser translates the page, or with a window too small for words on pictures, gets a roomy page that stands still ----
const title = pick('h1'), original = title.textContent, tiny = matchMedia('(max-width: 579px) and (orientation: landscape)'); let change = (f) => f();
function roomy() {
  const css = getComputedStyle(title), part = (name) => (parseFloat(css[name]) || 0) / parseFloat(css.fontSize), on = part('letterSpacing') > .02 || part('wordSpacing') > .05 || part('lineHeight') > 1.2 || !/^"?Geist/.test(css.fontFamily) || title.textContent !== original || tiny.matches;
  if (on !== root.classList.contains('roomy')) change(() => root.classList.toggle('roomy', on));
}
roomy(); new ResizeObserver(roomy).observe(pick('.skip'));   // new spacing or a new font also changes the size of these few words
new MutationObserver(roomy).observe(title, { childList: true, characterData: true, subtree: true }); tiny.addEventListener('change', roomy);

if (window.stage && window.ScrollCraft) live(window.stage);
look();

function live({ canvas, gl }) {
  const story = pick('#story'), box = story.querySelector('.stage'), pupil = pick('.pupil'), pupilText = pupil.firstElementChild, apps = pick('.apps'), start = pick('#start'), star = pick('#star'), face = pick('.face'), big = pick('.big');
  canvas.id = 'stage'; canvas.setAttribute('role', 'img'); canvas.setAttribute('aria-label', 'Drawings of striped zebras act out each step.');
  story.before(canvas);

  const show = new Show(gl), s = { T: 0, run: 0, dt: 0, drift: 0, open: 0, grow: 0, blink: 0, yes: 0, hot: 0, ptr: { x: 0, y: 0, on: 0, tx: 0, ty: 0, to: 0 }, rects: {}, low: {} };
  show.s = s; let W = 0, H = 0, L = 0, D = 0, sharp = 1, tail = 0, act, engine;

  // ---- the parts that carry words ----
  const parts = [];
  const part = (sel, from, to, o = {}) => { const el = pick(sel); parts.push({ el, from, to, ...o, css: {} }); return parts[parts.length - 1]; };
  const say = {
    open: part('.open .say', -1, .86), who: part('.who .say', .92, 1.56, { wipe: 1.10, leave: 1.46 }), ask: part('.ask .say', 2.0, gone('lead'), { wipe: 2.14, cutOut: 'lead' }),
    lead: part('.lead .say', due('lead'), gone('boxes'), { cutIn: 'lead', cutOut: 'boxes' }), boxes: part('.boxes .say', due('boxes'), 4.96, { cutIn: 'boxes' }), jobs: part('.jobs', due('boxes'), 4.62, { cutIn: 'boxes' }),
    question: part('.question .say', 4.98, gone('check'), { wipe: 5.08, cutOut: 'check' }), check: part('.check .say', due('check'), gone('stop'), { cutIn: 'check', cutOut: 'stop' }),
    when: part('.stop .when', due('stop'), 8.24, { cutIn: 'stop', leave: 8.14, asks: true }), then: part('.stop .then', 7.18, 8.24, { wipe: 7.32, leave: 8.14, asks: true }), main: part('.stop .say p', 7.24, 8.24, { wipe: 7.36, leave: 8.14, asks: true }),
    press: part('.press', 7.30, 8.24, { wipe: 7.40, leave: 8.14 }), went: part('.went', 6.9, 8.24, { leave: 8.14, answers: true }),
    first: part('.first .say', 8.52, gone('report'), { wipe: 8.66, cutOut: 'report' }), bars: part('.bars', 8.30, gone('report'), { cutOut: 'report' }), note: part('.first .note', 8.62, gone('report'), { wipe: 8.70, cutOut: 'report' }),
    report: part('.report .say', due('report'), 10.08, { cutIn: 'report', leave: 10.0 }),
  };
  const jobs = all('.jobs li'), bars = all('.bars li'), sheets = all('.sheet').map((el) => ({ el, id: el.dataset.sheet, mark: el.querySelector('small') })), blocks = all('.apps li').map((el) => ({ el, mark: el })), tags = all('[data-tag]').map((el) => ({ el, mark: el, id: el.dataset.tag })), thanks = pick('.face .say'), kept = new Map();
  const set = (el, name, value) => { let c = kept.get(el); if (!c) kept.set(el, c = {}); if (c[name] !== value) { c[name] = value; el.style.setProperty(name, value); } };
  const mask = (el, value) => { set(el, '-webkit-mask-image', value); set(el, 'mask-image', value); };

  // The stripes of a cut, seen from inside one element. Words go before the picture does, and come after it
  function stripes(name, r, inside, pace) {
    const c = CUTS[name], cut = slats(c, pace ?? (inside ? seg(due(name), c.to, s.T) : seg(c.from, gone(name), s.T)), W, H), si = Math.sin(cut.r), co = Math.cos(cut.r), turn = cut.r - (r.a || 0);
    const long = Math.abs(r.w * Math.sin(turn)) + Math.abs(r.h * Math.cos(turn)), cx = r.cx ?? r.x + r.w / 2, cy = r.cy ?? r.y + r.h / 2;
    const shift = (W / 2 - cx) * si - (H / 2 - cy) * co + long / 2 - cut.long / 2, hair = inside ? 1.3 : -1.3;   // a letter never touches the other ground
    const A = inside ? 'transparent' : '#000', B = inside ? '#000' : 'transparent', list = [], stops = []; let at = -1e4;
    for (const [a, b] of cut.list) { const p = a + shift + hair, q = b + shift - hair, last = list[list.length - 1]; if (q <= p) continue; if (last && p - last[1] < .6) last[1] = q; else list.push([p, q]); }
    for (const [p, q] of list) { stops.push(`${A} ${at.toFixed(1)}px ${p.toFixed(1)}px`, `${B} ${p.toFixed(1)}px ${q.toFixed(1)}px`); at = q; }
    stops.push(`${A} ${at.toFixed(1)}px 10000px`);
    return `linear-gradient(${turn}rad,${stops.join(',')})`;
  }

  // ---- sizes ----
  // The story is as long as the whole page allows: about 14 screens from top to bottom.
  // On an upright screen each idea stays for 402 pixels or more, so that one flick does not skip it.
  function room() {
    const h = innerHeight, rest = (document.documentElement.scrollHeight - story.offsetHeight) / h, least = box.clientWidth / box.clientHeight < .9 ? 402 : 0;
    const span = +clamp(Math.max(13.9 - rest, least && 1 + NEEDS(least) / h), 9.6, 12.4).toFixed(2); setPace((span - 1) * h, least); return span;
  }
  function lines(el, within = box) {         // the room that the words really take
    const r = document.createRange(); r.selectNodeContents(el); const b = within.getBoundingClientRect(), o = [1e9, 1e9, -1e9, -1e9];
    for (const q of r.getClientRects()) if (q.width > 2) { o[0] = Math.min(o[0], q.left - b.left); o[1] = Math.min(o[1], q.top - b.top); o[2] = Math.max(o[2], q.right - b.left); o[3] = Math.max(o[3], q.bottom - b.top); }
    return o;
  }
  function measure() {
    W = box.clientWidth; H = box.clientHeight; L = canvas.clientHeight; const dpr = Math.min(devicePixelRatio || 1, 2) * sharp;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(L * dpr); D = dpr; show.size(W, H, L, D);
    const b = box.getBoundingClientRect(), tall = show.tall, u = show.u;
    for (const p of parts) { const r = p.el.getBoundingClientRect(); p.box = { x: r.left - b.left, y: r.top - b.top, w: r.width, h: r.height }; }
    const rect = ([x0, y0, x1, y1], px, py) => [(x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + px * u, (y1 - y0) / 2 + py * u];
    s.rects.open = rect(lines(say.open.el), tall ? 22 : 52, tall ? 26 : 44); s.rects.star = rect(lines(thanks, face), 0, 0);
    for (const id of ['who', 'ask', 'lead', 'question', 'check', 'stop', 'report']) s.low[id] = lines(pick(`.${id} .say`))[3];
    const G = show.grid(); set(apps, 'padding', [G.y, W - G.x - G.w, H - G.y - G.h, G.x].map((v) => (v + G.gap / 2).toFixed(1) + 'px').join(' ')); set(apps, 'gap', G.gap.toFixed(1) + 'px');
    tail = start.getBoundingClientRect().bottom - box.getBoundingClientRect().top - lines(start)[3];   // the empty end of the part above the star
    for (const p of [...sheets, ...blocks, ...tags]) p.size = p.mark && parseFloat(getComputedStyle(p.mark).fontSize);
    for (const el of bars) set(el, 'transform', 'none');
    say.bars.rest = bars.map((el) => { const r = el.getBoundingClientRect(); return { x: r.left - b.left, y: r.top - b.top, w: r.width, h: r.height }; });
    const span = room(); if (act && Math.abs(act.span - span) > .04) { act.span = span; root.style.setProperty('--span', span); engine.layout(); }
    return parts.every((p) => p.box.h < H - 70) && G.h > 200 && show.features(s.rects.star).star[1] > 26;
  }

  // ---- the words of this moment ----
  function words() {
    const T = s.T, h = show.H;
    for (const p of parts) {
      const on = T > p.from && T < p.to; set(p.el, 'opacity', on ? '1' : '0'); set(p.el, 'pointer-events', on ? 'auto' : 'none');
      if (!on) continue;
      const cin = p.cutIn && T < CUTS[p.cutIn].to, cout = p.cutOut && T > CUTS[p.cutOut].from;
      mask(p.el, cin ? stripes(p.cutIn, p.box, true) : cout ? stripes(p.cutOut, p.box, false) : 'none');
      // after a yes the question goes, and then the answer comes in its place
      const a = Math.max(p.leave ? seg(p.leave, p.to, T) : 0, p.asks ? seg(0, .05, s.yes) : 0), b = p.answers ? seg(.07, .14, s.yes) : p.wipe ? seg(p.from, p.wipe, T) : 1;
      p.clip = a > 0 || b < 1 ? `inset(-9px ${((1 - b) * 100).toFixed(1)}% -9px ${(a * 100).toFixed(1)}%)` : 'none';
    }
    if (show.clips && T < .9) {              // the first words go as their island closes
      const p = say.open, r = s.rects.open, c = show.clips.open, x0 = r[0] - r[2] + c[0] * 2 * r[2] - p.box.x, x1 = p.box.w - (r[0] - r[2] + c[1] * 2 * r[2] - p.box.x);
      const y = c[2] < 1 ? (1 - c[2] * .9) * 50 : -4;
      p.clip = c[0] <= 0 && c[1] >= 1 ? 'none' : c[1] <= c[0] ? 'inset(0 100% 0 0)' : `inset(${y.toFixed(1)}% ${Math.max(x1, -40).toFixed(1)}px ${y.toFixed(1)}% ${Math.max(x0, -40).toFixed(1)}px)`;
    }
    if (T > 4.4 && T < 4.98 && show.rects) {
      const p = say.boxes, y = show.rects[0][1]; p.clip = y < p.box.y + p.box.h ? `inset(0 0 ${(p.box.y + p.box.h - y).toFixed(1)}px 0)` : 'none';
      const k = out3(seg(4.44, 4.62, T)); jobs.forEach((el) => set(el, 'clip-path', k > 0 ? `inset(0 0 0 ${(k * 100).toFixed(1)}%)` : 'none'));
    } else jobs.forEach((el) => set(el, 'clip-path', 'none'));
    for (const p of parts) if (T > p.from && T < p.to) set(p.el, 'clip-path', p.clip);

    // the names and pictures on the eight blocks. They come out from under the eye, and the black that swells round it takes them again
    const out = show.blocks && T > .64 && T < 1.7; set(apps, 'opacity', out ? '1' : '0');
    if (out) {
      blocks.forEach(({ el, size }, i) => { const b = show.blocks[i]; set(el, 'opacity', b.k * size < 14 || !b.e ? '0' : '1'); set(el, 'transform', Math.hypot(b.x, b.y) < .05 && b.k === 1 ? 'none' : `translate(${b.x.toFixed(2)}px,${b.y.toFixed(2)}px) scale(${b.k.toFixed(4)})`); });
      const [x, y, rx, ry] = show.pit.map((v) => v.toFixed(1)); mask(apps, `radial-gradient(${rx}px ${ry}px at ${x}px ${y}px,transparent 99.5%,#000)`);
    }
    for (const { el, id, size } of tags) {
      const q = show.tags[id], k = q?.k ?? 1, on = q && k * size >= 14; set(el, 'opacity', on ? '1' : '0'); if (!on) continue;
      set(el, 'width', q.w.toFixed(1) + 'px'); set(el, 'height', q.h.toFixed(1) + 'px');
      set(el, 'transform', q.a === undefined ? `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px)` : `translate(${(q.x - q.w / 2).toFixed(2)}px,${(q.y - q.h).toFixed(2)}px) rotate(${q.a.toFixed(4)}rad) scale(${k.toFixed(4)})`);
      const r = q.a === undefined ? { ...q } : { w: q.w, h: q.h, a: q.a, cx: q.x + q.h / 2 * Math.sin(q.a), cy: q.y - q.h / 2 * Math.cos(q.a) }, cut = (id === 'lead' ? ['boxes'] : ['check', 'stop']).find((c) => T > CUTS[c].from && T < CUTS[c].to);
      mask(el, cut ? stripes(cut, r, cut === 'check', id === 'made' ? seg(CUTS[cut].from, CUTS[cut].to, T) : undefined) : 'none');
    }
    for (const { el, id, mark, size } of sheets) {
      const q = show.sheets[id], on = q && q.show; set(el, 'opacity', on ? '1' : '0'); if (!on) continue;
      if (mark) set(mark, 'opacity', q.k * size < 14 ? '0' : '1');                 // no text under 14px, not even while the sheet shrinks
      set(el, 'width', (q.w / q.k).toFixed(1) + 'px'); set(el, 'height', (q.h / q.k).toFixed(1) + 'px');
      set(el, 'transform', `translate(${(q.x - q.w / q.k / 2).toFixed(2)}px,${q.y.toFixed(2)}px) rotate(${q.a.toFixed(4)}rad)${q.k === 1 ? '' : ` scale(${q.k.toFixed(4)})`}`);
      set(el, 'clip-path', q.from > 0 || q.to < 1 ? `inset(0 ${((1 - q.to) * 100).toFixed(1)}% 0 ${(q.from * 100).toFixed(1)}%)` : 'none');
      const c = { question: 'check', report: 'report' }[id];
      mask(el, c && T > CUTS[c].from && T < CUTS[c].to ? stripes(c, { w: q.w, h: q.h, a: q.a, cx: q.x - q.h / 2 * Math.sin(q.a), cy: q.y + q.h / 2 * Math.cos(q.a) }, c === 'report', seg(CUTS[c].from, CUTS[c].to, T)) : 'none');
    }
    // the five questions are painted on the five bars of the crossing
    if (T > 8.2 && T < 8.7) for (const el of bars) if (!show.bars.some((b) => bars[b.i] === el)) set(el, 'clip-path', 'inset(0 100% 0 0)');
    if (T > 8.3 && T < CUTS.report.to) for (const b of show.bars) {
      const el = bars[b.i], r = say.bars.rest[b.i], q = b.quad.map((p) => [p[0] - r.x, p[1] - r.y]), rest = [[0, 0], [r.w, 0], [r.w, r.h], [0, r.h]];
      set(el, 'transform', q.every((p, i) => Math.hypot(p[0] - rest[i][0], p[1] - rest[i][1]) < .8) ? 'none' : onto(q, r.w, r.h));
      set(el, 'clip-path', b.on < 1 ? `inset(0 ${((1 - b.on) * 100).toFixed(1)}% 0 0)` : 'none');
    }
    // the button in the eye. Its words go before the first words of the next part come up
    const k = show.pupil, on = T > 10.44 && s.next < 36; set(pupil, 'opacity', on ? '1' : '0'); set(pupil, 'pointer-events', on ? 'auto' : 'none');
    if (k && T > 10.2 && s.next < 60) {
      set(pupil, 'width', k.w.toFixed(1) + 'px'); set(pupil, 'height', k.h.toFixed(1) + 'px'); set(pupil, 'transform', `translate(${(k.x - k.w / 2).toFixed(1)}px,${(k.y - k.h / 2).toFixed(1)}px)`);
      set(pupilText, 'scale', (1 + s.hot * .06).toFixed(3)); const a = seg(10.44, 10.54, T), b = seg(4, 36, s.next);
      set(pupilText, 'clip-path', a < 1 ? `inset(-20% ${((1 - a) * 100).toFixed(1)}% -20% 0)` : b > 0 ? `inset(-20% 0 -20% ${(b * 100).toFixed(1)}%)` : 'none');
    }
  }
  // ---- the star ----
  // Its stage lies still under the part above it, which goes up like a curtain. Its words come when the words of that part are gone
  const pin = () => { const r = star.getBoundingClientRect(); return { past: -r.top, long: r.height - H, lift: r.top + H }; };
  function sky(now) {
    const { past, long, lift } = pin(); if (lift > innerHeight * 1.5) return;
    const at = show.star({ s, lift, rise: Math.max(0, past - long), ping: pinged ? (now - pinged) / 1300 : 0 }), b = seg(50 + tail, Math.max(0, tail - 40), lift);
    set(big, 'left', (at.x - at.r).toFixed(1) + 'px'); set(big, 'top', (at.y - at.r).toFixed(1) + 'px'); set(big, 'width', (at.r * 2).toFixed(1) + 'px'); set(big, 'height', (at.r * 2).toFixed(1) + 'px');
    set(thanks, 'clip-path', b < 1 ? `inset(-9px ${((1 - b) * 100).toFixed(1)}% -9px 0)` : 'none');
  }
  function onto([a, b, c, d], w, h) {        // a flat box, laid onto any four corners
    const x1 = b[0] - c[0], x2 = d[0] - c[0], sx = a[0] - b[0] + c[0] - d[0], y1 = b[1] - c[1], y2 = d[1] - c[1], sy = a[1] - b[1] + c[1] - d[1], k = x1 * y2 - x2 * y1 || 1e-6;
    const g = (sx * y2 - x2 * sy) / k, j = (x1 * sy - sx * y1) / k, n = (v) => +v.toFixed(7);
    return `matrix3d(${[(b[0] - a[0] + g * b[0]) / w, (b[1] - a[1] + g * b[1]) / w, 0, g / w, (d[0] - a[0] + j * d[0]) / h, (d[1] - a[1] + j * d[1]) / h, 0, j / h, 0, 0, 1, 0, a[0], a[1], 0, 1].map(n).join(',')})`;
  }

  const at = window.stage.at = (T) => act.top + toP(T) * (act.height - innerHeight);   // where to scroll to for one moment
  const starAt = window.stage.star = (k = .4) => { const { past, long } = pin(); return scrollY - past + H + (long - H) * k; };   // and for the star

  // ---- one frame ----
  let awake = false, last = 0, input = 0, born = 0, calm = 0, goal = 0, leap = false, hot = false, pinged = 0, slow = 0, steps = 0, frames = 0;
  const alive = () => root.classList.contains('live');
  function wake() { input = performance.now(); if (!awake && alive()) { awake = true; last = input; requestAnimationFrame(frame); } }
  function frame(now) {
    if (!alive()) { awake = false; return; }
    const dt = Math.min(.05, Math.max(0, (now - last) / 1000)), gap = now - last; last = now; born ||= now;
    engine.read(); const next = toT(clamp(act.p)), speed = dt ? Math.abs(next - goal) / dt : 0; goal = next;
    if (leap || Math.abs(goal - s.T) > 1.4) { s.T = goal; leap = false; } else s.T += (goal - s.T) * (1 - Math.exp(-dt * 13));
    if (Math.abs(goal - s.T) < 2e-4) s.T = goal;
    const go = speed > .02 || Math.abs(goal - s.T) > .03; calm = go ? 0 : calm + dt;
    s.run += ((go ? 1 : 0) - s.run) * (1 - Math.exp(-dt * (go ? 8 : 2.6))); if (s.run < .004) s.run = 0;
    s.dt = dt;
    const t = (now - born) / 1000, pulse = (x) => (calm > x && calm < x + .17 ? Math.sin((calm - x) / .17 * Math.PI) : 0);
    s.grow = out3(clamp(t / .9)); s.open = out3(seg(.35, .95, t)); s.drift = 1.1 * out3(clamp(t / 4.4)); s.blink = Math.max(pulse(1.5), pulse(3.3)) * (t > 1.2 ? 1 : 0);
    const p = s.ptr, e = 1 - Math.exp(-dt * 7); p.on += (p.to - p.on) * (1 - Math.exp(-dt * 5)); p.x += (p.tx - p.x) * e; p.y += (p.ty - p.y) * e; if (p.on < .003 && !p.to) p.on = 0;
    s.yes = clamp(s.yes + (yes.on ? dt / 3.2 : -dt * 1.4)); s.hot += ((hot ? 1 : 0) - s.hot) * (1 - Math.exp(-dt * 14));
    if (yes.on && (s.T < 6.9 || s.T > 9.6)) yes.set(false);
    // if the machine cannot keep up, draw a little coarser. A new size empties the canvas, so this comes before the drawing
    if (frames > 40 && gap < 200) { slow = slow * .95 + gap * .05; if (slow > 25 && sharp > .5) { sharp *= .8; slow = 12; measure(); } }
    // where the story ends the page moves on, and the eye goes up with it. Once it is off the screen there is nothing to draw
    s.past = act.top + act.height - scrollY; s.rise = Math.max(0, H - s.past); s.next = Math.max(0, innerHeight - s.past);
    if (s.past > -2) { show.draw(s); words(); } else sky(now);
    here(s.T < .9 ? 'open' : s.T < 1.85 ? 'who' : s.T < 6.7 ? 'ask' : s.T < 10.2 ? 'stop' : 'end');
    if (!root.classList.contains('drawn')) { root.classList.add('drawn'); window.stage.on = true; }
    frames++;
    if (steps < 4 && frames > 2 && frames % 2) { if (!show.build(steps)) show.warm(); steps++; input = now; }
    if (now - input > 4700 && Math.abs(goal - s.T) < 1e-3 && t > 4.6 && s.run === 0) { awake = false; return; }
    requestAnimationFrame(frame);
  }

  // ---- the reader's hand ----
  yes.change = wake;
  for (const [ev, v] of [['pointerenter', true], ['pointerleave', false], ['focus', true], ['blur', false]]) for (const el of [pupil, big]) el.addEventListener(ev, () => { if (v && !hot) pinged = performance.now(); hot = v; wake(); });
  let rests; const point = (e) => {
    const p = s.ptr; p.tx = e.clientX; p.ty = e.clientY; if (!p.to && p.on < .05) { p.x = p.tx; p.y = p.ty; } p.to = 1; wake();
    clearTimeout(rests); if (e.pointerType !== 'mouse') rests = setTimeout(() => { p.to = 0; wake(); }, 1400);
  };
  addEventListener('pointermove', point, { passive: true }); addEventListener('pointerdown', point, { passive: true });
  document.addEventListener('pointerleave', () => { s.ptr.to = 0; wake(); });
  addEventListener('scroll', wake, { passive: true });
  // A key press can land on a button that is not on screen yet, so go to the moment where it is
  document.addEventListener('focusin', (e) => {
    if (e.target === big && alive()) { scrollTo({ top: starAt(), behavior: 'instant' }); wake(); return; }
    const T = e.target === yes.button ? 7.85 : e.target === pupil ? 10.70 : -1; if (T < 0 || !alive() || (s.T > T - .35 && s.T < T + .2)) return;
    scrollTo({ top: at(T), behavior: 'instant' }); wake();
  });

  // ---- start, and step back to the still version whenever the moving one does not fit ----
  const rules = ['(prefers-reduced-motion: reduce)', '(forced-colors: active)', '(max-height: 499px)'].map((q) => matchMedia(q));
  const SPOTS = { open: 0, who: 1.3, ask: 2.5, lead: 3.4, boxes: 4.25, question: 5.3, check: 6.2, stop: 7.85, first: 8.95, report: 9.8, end: 10.7 };
  function spot() {                          // the part that the reader is at, or how far down the end of the page is
    if (alive()) return s.past < -H && pin().lift < H / 2 ? 'star' : s.past < H * .6 ? s.past : Object.keys(SPOTS).reduce((a, k) => (SPOTS[k] - .45 <= s.T ? k : a), 'open');   // as it was in the last frame
    if (star.getBoundingClientRect().top < innerHeight * .4) return 'star'; const y = start.getBoundingClientRect().top; if (y < innerHeight * .6) return y;
    return Object.keys(SPOTS).find((id) => pick('#' + id).getBoundingClientRect().bottom > innerHeight * .5) || 'end';
  }
  let place = 'open';                        // while the page stands still. A phone that is turned gets its new layout before we hear of it
  addEventListener('scroll', () => { if (!alive()) place = spot(); }, { passive: true });
  function back(p) {
    place = p;
    const top = typeof p === 'number' ? scrollY + start.getBoundingClientRect().top - p : alive() ? (p === 'star' ? starAt() : at(SPOTS[p])) : p === 'open' ? 0 : scrollY + pick('#' + p).getBoundingClientRect().top - 60;
    scrollTo({ top, behavior: 'instant' });
  }
  function still() { window.stage.on = true; root.classList.remove('live'); kept.forEach((_, el) => el.removeAttribute('style')); kept.clear(); }
  const fit = () => change(() => {});
  change = (f) => {
    const was = alive(), p = was ? spot() : place; f(); const ok = !rules.some((r) => r.matches) && !root.classList.contains('roomy') && !gl.isContextLost();
    root.classList.toggle('live', ok); if (!ok || !measure()) still(); else { engine.layout(); wake(); }
    if (was !== alive()) back(p); look();
  };
  // ---- a link to a part of the story, and an address with a part in it, lead to the moment when the words of that part stand still ----
  // The page is there at once. It does not race through the stripes on the way. The address changes like after any link, so Back leads back, to the very place that the reader left
  function go(id) { leap = true; scrollTo({ top: id === 'star' ? starAt() : at(SPOTS[id]), behavior: 'instant' }); wake(); }
  function arrive() {
    const id = location.hash.slice(1); if (!alive() || history.state?.part || !(id in SPOTS || id === 'star')) return;
    history.replaceState({ part: id }, ''); go(id);   // from now on the browser remembers the place in this entry by itself
    if (document.readyState !== 'complete') requestAnimationFrame(() => requestAnimationFrame(() => go(id)));   // while a page loads, the browser looks for that part too, and finds its box instead of its moment
  }
  for (const a of all('.links a[href^="#"]')) a.addEventListener('click', (e) => {
    const id = a.hash.slice(1); if (!alive() || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault(); if (location.hash !== a.hash) history.pushState({ part: id }, '', a.hash); go(id); pick(a.hash).focus({ preventScroll: true });   // as after any link, the next key press goes on from there
  });
  addEventListener('hashchange', arrive); addEventListener('popstate', () => { leap = true; wake(); });
  const first = room(); story.dataset.scSpan = first; root.style.setProperty('--span', first);
  engine = ScrollCraft.mount(document.body); act = engine.acts[0];
  canvas.addEventListener('webglcontextlost', () => setTimeout(fit));
  rules.forEach((r) => r.addEventListener('change', fit));
  addEventListener('resize', () => { if (!alive()) fit(); else if (box.clientWidth !== W || box.clientHeight !== H || canvas.clientHeight !== L) fit(); else wake(); });
  document.fonts?.ready.then(() => { if (alive()) { measure(); wake(); } });
  measure(); wake(); if (root.classList.contains('roomy')) fit(); arrive();
}
