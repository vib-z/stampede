/** Calls back with the section that lies across a line on the screen, each time it is another one. */
export function onSection(sections, call, line = 0.45) {
  let now = null;
  const watcher = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting && e.target !== now) call((now = e.target));
  }, { rootMargin: `${-line * 100}% 0px ${-(1 - line) * 100}% 0px` });
  for (const section of sections) watcher.observe(section);
}

/** Calls back with how far a section has come: 0 as its top enters the screen, 1 when its end does. */
export function onProgress(section, call) {
  let last = -1;
  const read = () => {
    const box = section.getBoundingClientRect();
    const p = Math.min(1, Math.max(0, (innerHeight - box.top) / box.height));
    if (p !== last) call((last = p));
  };
  addEventListener('scroll', read, { passive: true });
  addEventListener('resize', read);
  // ScrollCraft gives a pinned act its height after this starts, and that moves every section below it.
  new ResizeObserver(() => { last = -1; read(); }).observe(document.body);
  read();
}

/** A window that changes its size makes the scenes taller or lower. The middle of the screen stays at the same place in its section.
    Call it before anything else that listens to resize, so that all others see the page where it belongs. */
export function keepPlace(sections) {
  const page = document.documentElement;
  let place = null;
  const read = () => {
    const middle = innerHeight / 2;
    const section = [...sections].findLast((el) => el.offsetHeight && el.getBoundingClientRect().top <= middle);
    const box = section?.getBoundingClientRect();
    // Who is at the top stays at the top.
    place = scrollY > 0 && box ? { section, share: (middle - box.top) / box.height, tall: page.scrollHeight, seen: [innerWidth, innerHeight] } : null;
  };
  addEventListener('scroll', read, { passive: true });
  // The page can also grow by itself. But one that comes back from the browser's cache into another window hears of
  // its own height first and of the window after it. The place it knows is still the right one then.
  new ResizeObserver(() => { if (!place || String(place.seen) === String([innerWidth, innerHeight])) read(); }).observe(document.body);
  addEventListener('resize', () => {
    // The bars of a phone's browser come and go while the page scrolls, and the page keeps its height.
    if (place && place.tall !== page.scrollHeight) {
      const box = place.section.getBoundingClientRect();
      scrollBy({ top: box.top + box.height * place.share - innerHeight / 2, behavior: 'instant' });
    }
    read(); // the window is another one now, also when nobody has scrolled
  });
  read(); // after a reload nobody has scrolled yet
}
