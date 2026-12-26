// The bar at the top: it shows which part of the page the reader is at, and its menu closes in every way that a reader expects.
// The browser opens and closes the menu by itself, also without this file. The links are outside the empty box that it opens, so a press on one of them counts as a press outside, and closes it.
const root = document.documentElement, bar = document.querySelector('.top'), button = bar.querySelector('.more'), box = bar.querySelector('#menu'), links = [...bar.querySelectorAll('.links a')], all = [...links, bar.querySelector('.get')];

// ---- you are here ----
// Each link stands for its own part and for those that follow it, up to the next link
const OF = { who: 'who', ask: 'ask', lead: 'ask', boxes: 'ask', question: 'ask', check: 'ask', stop: 'stop', first: 'stop', report: 'stop', end: 'start', start: 'start', star: 'start' };
let at = '';
export function here(part) {
  const link = OF[part] || ''; if (link === at) return; at = bar.dataset.at = link;
  for (const a of all) if (a.hash === '#' + link) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
}
// Where the page stands still, it is the part that lies a little above the middle of the window, where a reader looks
const parts = Object.keys(OF).map((id) => document.getElementById(id));
export function look() {
  if (root.classList.contains('live')) return; const line = innerHeight * .4; let id = '';
  for (const p of parts) if (p.getBoundingClientRect().top <= line) id = p.id; here(id);
}
addEventListener('scroll', look, { passive: true }); addEventListener('resize', look);

// ---- the menu ----
const able = 'popover' in HTMLElement.prototype, open = () => root.classList.contains('open'), told = document.querySelector('.told');
const home = () => button.focus({ preventScroll: true }), page = [document.querySelector('main'), document.querySelector('.foot')];
function flip(on) { root.classList.toggle('open', on); for (const e of page) e.inert = on; if (!on && button.offsetWidth && (document.activeElement === document.body || links.includes(document.activeElement))) home(); }
const shut = () => { if (open()) { if (able) box.hidePopover(); else button.click(); } };
if (able) box.addEventListener('beforetoggle', (e) => flip(e.newState === 'open'));
else {
  button.setAttribute('aria-expanded', false); button.addEventListener('click', () => { flip(!open()); button.setAttribute('aria-expanded', open()); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape') shut(); });
}
// A pick closes it, and the keyboard is on the button again. So a reader who hears the page is told where they are now
let hush;
bar.addEventListener('click', (e) => {
  const a = e.target.closest('a'); if (!a || !button.offsetWidth) return; shut(); if (!links.includes(a)) return;
  setTimeout(home); if (!a.hash) return;
  clearTimeout(hush); hush = setTimeout(() => { told.textContent = document.querySelector(a.hash + ' h2').textContent; hush = setTimeout(() => { told.textContent = ''; }, 2600); }, 400);
});
// ---- do the links fit in the bar? ----
// The style sheet knows it by the width of the window. It cannot know that the words got longer: by a reader's own font or spacing, or in another language
const get = bar.querySelector('.get'), site = bar.querySelector('.switch > span');
function fit() {
  if (!open()) {
    root.classList.remove('narrow');
    if (!button.offsetWidth && (get.getBoundingClientRect().right + parseFloat(getComputedStyle(get).marginRight) > bar.clientWidth + 1 || site?.scrollHeight > site?.clientHeight + 3)) root.classList.add('narrow');
  } else if (!button.offsetWidth) {   // the window got so wide that the menu is gone. Its first link stands where the button was
    const e = document.activeElement; shut(); if (e === button || e === document.body) links[0].focus({ preventScroll: true });
  }
}
addEventListener('resize', fit); const words = new ResizeObserver(fit); for (const b of bar.querySelectorAll('.links b, .get b, .switch > span')) words.observe(b);
addEventListener('touchstart', () => {}, { passive: true });   // an iPhone shows how a pressed thing looks only when somebody listens
