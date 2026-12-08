/* Theme before first paint; then the theme toggle, the mark's run, copy buttons, the star count and cards rising into view. Storage is optional. */
(() => {
  const root = document.documentElement, system = matchMedia('(prefers-color-scheme: dark)');
  let choice = 'system';
  try { const saved = localStorage.getItem('stampede:theme'); if (saved === 'light' || saved === 'dark') choice = saved; } catch { /* Private browsing can refuse storage. */ }
  if (choice === 'system' && (root.dataset.theme === 'light' || root.dataset.theme === 'dark')) choice = root.dataset.theme; // A host page may set the theme on the html element.
  const apply = () => {
    const theme = choice === 'system' ? (system.matches ? 'dark' : 'light') : choice;
    if (root.dataset.theme !== theme) root.dataset.theme = theme;
    if (choice !== 'system') document.querySelectorAll('meta[name="theme-color"]').forEach(m => { m.content = theme === 'dark' ? '#0a0a0a' : '#ffffff'; });
  };
  apply();
  system.addEventListener('change', () => { if (choice === 'system') apply(); });

  const PROMPT = 'Install stampede from https://github.com/vib-z/stampede using its README. Clone it to ~/stampede (if that path exists, inspect it and preserve existing files). In that folder, run ./install.sh --dry-run, then ./install.sh. Ensure ~/.local/bin is on my PATH and check that stampede --version prints 0.2.6. Run stampede doctor and report each PROBLEM line with its fix, and any missing prerequisites: Herdr (or the Rex app for Rex jobs), signed-in Claude Code, Python 3, git, jq and curl. Explain the optional tools, including Moshi for phone questions, and any remaining owner-run setup. Ask which project to trust before running herdr-trust. Stop before starting the first job.';

  addEventListener('DOMContentLoaded', () => {
    const toggle = document.querySelector('.theme-toggle');
    const label = () => toggle.setAttribute('aria-label', root.dataset.theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
    toggle.hidden = false;
    label();
    toggle.addEventListener('click', () => {
      choice = root.dataset.theme === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem('stampede:theme', choice); } catch { /* Optional. */ }
      apply();
      label();
    });

    // The Open gate run: once on load, again on hover or tap, and after a copy. Still under reduced motion.
    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    const mark = document.querySelector('.hero .stp-logo');
    const replay = () => {
      if (reduce.matches || performance.now() - (mark.ranAt || -9999) < 2600) return;
      mark.ranAt = performance.now();
      mark.classList.remove('is-running'); mark.getBoundingClientRect(); mark.classList.add('is-running');
    };
    mark.ranAt = 0;
    mark.addEventListener('pointerenter', replay);
    mark.addEventListener('click', replay);

    // Copy: the install line in the hero, and the install prompt in the last section.
    const status = document.querySelector('.copy-status');
    const write = text => { try { return Promise.resolve(navigator.clipboard.writeText(text)); } catch { return Promise.reject(); } };
    let timer = 0;
    const done = (el, message) => {
      el.classList.add('is-copied');
      replay();
      if (status && el.closest('.hero')) status.textContent = message;
      clearTimeout(timer);
      timer = setTimeout(() => { el.classList.remove('is-copied'); if (status) status.textContent = ''; }, 3200);
    };
    document.querySelectorAll('[data-copy]').forEach(btn => btn.addEventListener('click', () => {
      write(btn.dataset.copy).then(() => done(btn, 'Copied. Run it in a terminal, with Herdr open.'), () => { if (status) status.textContent = btn.dataset.copy; });
    }));

    const panel = document.querySelector('#install-prompt'), text = panel.querySelector('textarea'), ask = document.querySelector('.copy-prompt');
    text.value = PROMPT;
    const open = () => { if (panel.showPopover) { if (!panel.matches(':popover-open')) panel.showPopover(); } else panel.classList.add('is-open'); text.focus({preventScroll: true}); text.select(); };
    const close = () => { if (panel.hidePopover) panel.hidePopover(); else panel.classList.remove('is-open'); ask.focus({preventScroll: true}); };
    // Call the clipboard inside the click handler, to keep the browser's user activation.
    ask.addEventListener('click', () => write(PROMPT).then(() => { ask.textContent = 'Copied. Paste it into Claude Code, Codex or Cursor.'; setTimeout(() => { ask.textContent = 'Copy a prompt that installs it for you'; }, 4000); }, open));
    panel.querySelector('.prompt-copy').addEventListener('click', () => write(PROMPT).then(close, () => { text.focus(); text.select(); }));
    panel.querySelector('.prompt-close').addEventListener('click', close);
    addEventListener('keydown', event => { if (event.key === 'Escape' && panel.classList.contains('is-open')) close(); });

    // The star count, from GitHub's public API, kept for the session. Without it the button just says GitHub.
    const stars = document.querySelector('.stars'), count = stars.querySelector('.star-count');
    const show = n => { if (!Number.isFinite(n)) return; count.textContent = n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k' : String(n); stars.hidden = false; stars.closest('a').setAttribute('aria-label', `stampede on GitHub, ${n} stars`); };
    let cached = NaN;
    try { cached = Number(sessionStorage.getItem('stampede:stars') ?? NaN); } catch { /* Optional. */ }
    if (Number.isFinite(cached)) show(cached);
    else fetch('https://api.github.com/repos/vib-z/stampede').then(r => r.ok ? r.json() : Promise.reject()).then(d => {
      show(d.stargazers_count);
      try { sessionStorage.setItem('stampede:stars', String(d.stargazers_count)); } catch { /* Optional. */ }
    }).catch(() => {});

    // Cards rise once as they come into view.
    const cards = document.querySelectorAll('.reveal');
    if (!('IntersectionObserver' in window) || reduce.matches) { cards.forEach(c => c.classList.add('in')); return; }
    const io = new IntersectionObserver(entries => entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), {rootMargin: '0px 0px -8% 0px'});
    cards.forEach(c => io.observe(c));
  });
})();
