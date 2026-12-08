/* The job demo: one stampede job in Herdr, as a timeline of events. render(t) is deterministic, so __demo.seek(t) draws any
   moment (the README GIF and the launch images are captured that way). It plays while in view and holds its last frame
   under reduced motion. A made-up job, not a recording; docs/GUIDE.md walks through a real Herdr job. */
(() => {
  const ASK = 'Add a pricing page with three plans. Have a second agent review it and a third write the tests.';
  const L = 'lead', W = 'claude-w', R = 'codex-w', T = 'cursor-t';
  const E = [
    [0.4, 'type', 'ask', ASK, 2.6],
    [3.3, 'sent'],
    [3.4, 'status', L, 'working'],
    [3.6, 'line', L, '$ stampede new --name pricing --file ask.md', 'cmd'],
    [4.4, 'line', L, 'DELIVERED lead-pricing (inbox file)', 'dim'],
    [4.7, 'line', L, 'lead-pricing ~/code/herdr-jobs/jobs/2026-12-08-local-pricing', 'dim'],
    [5.0, 'line', L, '● Reading the ask.'],
    [5.7, 'line', L, '● Plan: claude-w builds, codex-w reviews, cursor-t tests, in tab build.'],
    [6.3, 'line', L, '? Approve the plan?', 'ask'],
    [6.3, 'status', L, 'asks you'],
    [7.3, 'line', L, '› yes', 'you'],
    [7.4, 'status', L, 'working'],
    [7.7, 'line', L, 'DELIVERED claude-w (inbox file)', 'ok'],
    [7.8, 'status', W, 'working'],
    [8.0, 'line', W, 'reading briefs/claude-w.md', 'dim'],
    [8.0, 'line', L, 'SUBMITTED codex-w', 'ok'],
    [8.1, 'status', R, 'idle'],
    [8.1, 'line', R, 'waiting for a commit to review', 'dim'],
    [8.3, 'line', L, 'SUBMITTED cursor-t', 'ok'],
    [8.4, 'status', T, 'working'],
    [8.6, 'line', T, 'reading briefs/cursor-t.md', 'dim'],
    [9.0, 'line', W, 'editing app/pricing/page.tsx'],
    [9.6, 'line', T, 'writing tests/pricing.test.ts'],
    [10.1, 'line', W, 'editing app/pricing/plans.ts'],
    [10.6, 'line', T, 'which plan is the default?', 'ask'],
    [10.6, 'status', T, 'blocked'],
    [11.1, 'line', L, '● cursor-t asks which plan is the default. The ask names Team.'],
    [11.3, 'line', W, 'committed 4f2a91c on feat/pricing', 'ok'],
    [11.3, 'status', W, 'idle'],
    [11.5, 'status', T, 'working'],
    [11.5, 'line', T, 'Team is the default', 'dim'],
    [11.7, 'status', R, 'working'],
    [11.7, 'line', R, 'reviewing 4f2a91c'],
    [12.7, 'line', R, '2 notes: plan names, mobile layout', 'ask'],
    [12.9, 'status', W, 'working'],
    [13.0, 'line', W, 'fixing 2 review notes'],
    [13.2, 'line', T, 'npm test: 12 passed', 'ok'],
    [13.2, 'status', T, 'done'],
    [14.1, 'line', W, 'committed 7c1e0b2', 'ok'],
    [14.1, 'status', W, 'done'],
    [14.4, 'line', R, 'reviewing 7c1e0b2'],
    [15.3, 'line', R, 'passed 7c1e0b2', 'ok'],
    [15.3, 'status', R, 'done'],
    [15.7, 'line', L, '● Review passed 7c1e0b2. 12 tests pass.'],
    [16.2, 'gate', 'show'],
    [16.2, 'status', L, 'asks you'],
    [17.8, 'gate', 'press'],
    [18.2, 'gate', 'approved'],
    [18.3, 'line', L, '› yes', 'you'],
    [18.4, 'status', L, 'working'],
    [19.0, 'gate', 'hidden'],
    [19.2, 'line', L, 'APPROVED 7c1e0b2: merged feat/pricing into main', 'ok'],
    [19.9, 'line', L, '● Report written. Close the job? Your call.'],
    [19.9, 'status', L, 'done'],
  ];
  const DURATION = 23.5;
  const PANES = [[L, 'lead', 'claude', 'tab lead'], [W, 'claude-w', 'claude', 'builds'], [R, 'codex-w', 'codex', 'reviews'], [T, 'cursor-t', 'cursor', 'tests']];

  const html = `
    <div class="jd-chrome"><span class="jd-lights"><i></i><i></i><i></i></span><span class="jd-title">stampede-pricing</span><span class="jd-app"><img src="assets/logos/herdr.svg" alt="" width="12" height="12"> Herdr</span></div>
    <div class="jd-ask"><span class="jd-ask-pr">›</span><span class="jd-ask-text"></span><span class="jd-caret"></span><span class="jd-ask-sent">sent to stampede</span></div>
    <div class="jd-grid">
      ${PANES.map(([id, name, kind, role]) => `
      <section class="jd-pane${id === L ? ' jd-lead' : ''}" data-pane="${id}">
        <header><img src="assets/logos/${kind}.svg" alt="" width="14" height="14"><b>${name}</b><span class="jd-role">${role}</span><span class="jd-st" data-s="idle"><i></i><span>idle</span></span></header>
        <div class="jd-log"></div>
      </section>`).join('')}
      <div class="jd-gate" data-gate="hidden">
        <div class="jd-gate-top"><span>the lead asks</span><span class="jd-gate-state">waiting for you</span></div>
        <p class="jd-gate-q">Merge <code>feat/pricing</code> into main?</p>
        <p class="jd-gate-sub">the reviewed commit <code>7c1e0b2</code> · 12 tests pass</p>
        <div class="jd-gate-act"><span class="jd-yes">yes</span><span class="jd-no">not yet</span></div>
      </div>
    </div>`;

  const init = host => {
    let i = 0, last = -1, typing = [];
    const $ = s => host.querySelector(s);
    const reset = () => { host.innerHTML = html; i = 0; typing = []; host.dataset.phase = 'ask'; };
    const apply = (e, t) => {
      const [, kind, a, b, c] = e;
      if (kind === 'type') typing.push(e);
      else if (kind === 'sent') host.dataset.phase = 'run';
      else if (kind === 'status') { const st = host.querySelector(`[data-pane="${a}"] .jd-st`); st.dataset.s = b; st.lastChild.textContent = b; }
      else if (kind === 'line') {
        const log = host.querySelector(`[data-pane="${a}"] .jd-log`), p = document.createElement('p');
        p.textContent = b; if (c) p.className = c;
        log.append(p);
        while (log.children.length > 14) log.firstChild.remove();
      } else if (kind === 'gate') {
        $('.jd-gate').dataset.gate = a;
        $('.jd-gate-state').textContent = a === 'approved' ? 'approved' : 'waiting for you';
      }
    };
    const render = t => {
      if (t < last) reset();
      last = t;
      while (i < E.length && E[i][0] <= t) apply(E[i++], t);
      typing = typing.filter(([t0, , target, text, dur]) => {
        const n = Math.round(Math.min(1, Math.max(0, (t - t0) / dur)) * text.length);
        $(`.jd-${target}-text`).textContent = text.slice(0, n);
        return t < t0 + dur;
      });
    };
    reset();
    return {render, seek: t => { reset(); last = -1; render(t); }};
  };

  addEventListener('DOMContentLoaded', () => {
    const host = document.querySelector('[data-demo]');
    if (!host) return;
    const demo = init(host);
    window.__demo = {seek: demo.seek, duration: DURATION, events: E.length};
    const still = new URLSearchParams(location.search).get('demo-t');
    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    if (still !== null) { host.classList.add('jd-still'); demo.seek(Number(still)); return; }
    if (reduce.matches) { demo.seek(DURATION); return; }
    let paused = false, visible = false, start = 0, raf = 0, at = 0;
    const tick = now => {
      if (!start) start = now - at * 1000;
      at = ((now - start) / 1000) % DURATION;
      demo.render(at);
      raf = requestAnimationFrame(tick);
    };
    const play = () => { if (!paused && !raf && visible && !document.hidden) { start = 0; raf = requestAnimationFrame(tick); } };
    const pause = () => { cancelAnimationFrame(raf); raf = 0; };
    const toggle = document.querySelector('[data-demo-toggle]');
    toggle.hidden = false;
    toggle.addEventListener('click', () => {
      paused = !paused;
      toggle.textContent = paused ? 'Resume demo' : 'Pause demo';
      if (paused) pause(); else play();
    });
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; visible ? play() : pause(); }, {threshold: .25}).observe(host);
    document.addEventListener('visibilitychange', () => document.hidden ? pause() : play());
    window.__demo.pause = () => { visible = false; pause(); };
  });
})();
