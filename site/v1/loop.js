// One frame loop for the whole page. A job runs every frame for as long as it returns true,
// so a page at rest asks for no frames at all.
const jobs = new Set();
let last = 0;
let asked = 0;

function frame(now) {
  asked = 0;
  // After a long task, go on as if one slow frame had passed, so nothing jumps.
  const dt = Math.min(Math.max(now - last, 0) / 1000, 1 / 15);
  last = now;
  for (const job of [...jobs]) if (!job(dt, now)) jobs.delete(job);
  if (jobs.size) ask();
}
const ask = () => { asked ||= requestAnimationFrame(frame); };

export function run(job) {
  if (!jobs.size) last = performance.now();
  jobs.add(job);
  ask();
}
