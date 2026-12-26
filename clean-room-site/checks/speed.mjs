// Lighthouse on its phone settings, and the weight of the first load.
import lighthouse from 'lighthouse'; import * as launcher from 'chrome-launcher'; import { GPU } from './browser.mjs';
// Another program can take the processor for a moment. So a run that fails is done twice more, and the middle one of the three counts.
export async function checkSpeed(url) {
  const first = await measure(url); if (first.pass) return first;
  const three = [first, await measure(url), await measure(url)].sort((a, b) => a.performance - b.performance);
  return { ...three[1], threeRuns: three.map((r) => r.performance) };
}
async function measure(url) {
  const chrome = await launcher.launch({ chromeFlags: ['--headless=new', '--no-first-run', ...GPU] }), problems = [];
  try {
    const { lhr } = await lighthouse(url, { port: chrome.port, logLevel: 'silent', onlyCategories: ['performance', 'accessibility', 'best-practices', 'seo'] });
    const n = (id) => lhr.audits[id]?.numericValue, score = (id) => Math.round(lhr.categories[id].score * 100), loads = lhr.audits['network-requests'].details.items, weight = loads.reduce((a, r) => a + (r.transferSize || 0), 0);
    const got = { performance: score('performance'), accessibility: score('accessibility'), bestPractices: score('best-practices'), seo: score('seo'), lcpSeconds: +(n('largest-contentful-paint') / 1000).toFixed(2), cls: +n('cumulative-layout-shift').toFixed(4), blockingMs: Math.round(n('total-blocking-time')), firstPaintSeconds: +(n('first-contentful-paint') / 1000).toFixed(2), firstLoadKB: Math.round(weight / 1024), requests: loads.length };
    const rule = (ok, text) => { if (!ok) problems.push({ rule: text }); };
    rule(got.performance >= 90, 'performance under 90'); rule(got.accessibility >= 95, 'accessibility under 95'); rule(got.lcpSeconds <= 2.5, 'LCP over 2.5 s'); rule(got.cls <= .1, 'CLS over 0.1'); rule(weight <= 1024 * 1024, 'first load over 1 MB');
    for (const c of Object.values(lhr.categories)) for (const r of c.auditRefs) { const a = lhr.audits[r.id]; if (c.id !== 'performance' && a.score !== null && a.score < 1 && r.weight) problems.push({ rule: 'note', audit: a.id, title: a.title, soft: true }); }
    return { name: 'Speed', pass: !problems.some((p) => !p.soft), ...got, problems };
  } finally { chrome.kill(); }
}
