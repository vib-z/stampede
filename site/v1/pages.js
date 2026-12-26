const { from, navigationType } = globalThis.navigation?.activation ?? {};
/** True when the browser fades into this page from another page of the site. */
export const arrived = Boolean(from) && navigationType !== 'reload' && 'onpagereveal' in globalThis && !matchMedia('(prefers-reduced-motion: reduce)').matches;
