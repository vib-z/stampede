// npm run preview: serves dist/ on HOST and PORT when they are set, else on 127.0.0.1.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'; import { fileURLToPath, pathToFileURL } from 'node:url';

const DIST = path.join(path.dirname(fileURLToPath(import.meta.url)), '../dist');
const TYPES = { html: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8', js: 'text/javascript; charset=utf-8', svg: 'image/svg+xml', png: 'image/png', webp: 'image/webp', woff2: 'font/woff2', txt: 'text/plain; charset=utf-8' };

export function serve({ host = process.env.HOST || '127.0.0.1', port = Number(process.env.PORT) || 0, root = DIST } = {}) {
  const server = http.createServer((req, res) => {
    let name; try { name = decodeURIComponent(new URL(req.url, 'http://x').pathname); } catch { res.writeHead(400).end(); return; }
    let file = path.join(root, path.normalize(name)); if (!file.startsWith(root)) { res.writeHead(403).end(); return; }
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, 'index.html');
    if (!fs.existsSync(file)) { res.writeHead(404, { 'content-type': 'text/plain' }).end('Not found'); return; }
    const ext = path.extname(file).slice(1), head = { 'content-type': TYPES[ext] || 'application/octet-stream', 'cache-control': 'no-cache' }; let body = fs.readFileSync(file);
    if (/html|css|js|svg|txt/.test(ext) && /\bgzip\b/.test(req.headers['accept-encoding'] || '')) { body = zlib.gzipSync(body); head['content-encoding'] = 'gzip'; }
    res.writeHead(200, { ...head, 'content-length': body.length }).end(req.method === 'HEAD' ? undefined : body);
  });
  // Without a PORT, take the first free one from 4725
  const tries = port ? [port] : Array.from({ length: 16 }, (_, i) => 4725 + i);
  return new Promise((done, fail) => {
    const next = () => server.listen(tries.shift(), host);
    server.on('error', (e) => (e.code === 'EADDRINUSE' && tries.length ? next() : fail(e)));
    server.on('listening', () => done({ server, url: `http://${host.includes(':') ? `[${host}]` : host}:${server.address().port}/`, close: () => new Promise((r) => { server.closeAllConnections(); server.close(r); }) }));
    next();
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  if (!fs.existsSync(path.join(DIST, 'index.html'))) { console.error('There is no dist/ yet. Run: npm run build'); process.exit(1); }
  serve().then(({ url }) => console.log('Stampede is on ' + url), (e) => { console.error(e.message); process.exit(1); });
}
