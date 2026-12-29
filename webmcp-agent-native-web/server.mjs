import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const orders = new Map([
  ['O-1042', { owner: 'demo-user', status: 'dispatched' }],
  ['O-1043', { owner: 'other-user', status: 'pending' }],
]);
const actor = { id: 'demo-user', scopes: ['order:read'] };

function send(res, status, body) {
  res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(body));
}

export function makeServer() {
  return createServer(async (req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1');
    const id = url.searchParams.get('id') ?? '';
    if (req.method === 'GET' && url.pathname === '/api/order') {
      const order = orders.get(id);
      if (!order || order.owner !== actor.id || !actor.scopes.includes('order:read')) {
        return send(res, 404, { ok: false, error: 'ORDER_NOT_FOUND' });
      }
      return send(res, 200, { ok: true, id, status: order.status });
    }
    if (req.method === 'POST' && url.pathname === '/api/cancel') {
      // The simulated session is server-owned. Client hints do not grant permissions.
      if (!actor.scopes.includes('order:cancel')) {
        return send(res, 403, { ok: false, error: 'FORBIDDEN' });
      }
      return send(res, 405, { ok: false, error: 'DEMO_WRITE_DISABLED' });
    }
    const files = { '/': ['index.html', 'text/html'], '/app.mjs': ['app.mjs', 'text/javascript'] };
    if (req.method === 'GET' && Object.hasOwn(files, url.pathname)) {
      const [name, contentType] = files[url.pathname];
      res.writeHead(200, { 'Content-Type': contentType, 'Cache-Control': 'no-store',
        'X-Robots-Tag': 'noindex, nofollow',
        'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'" });
      res.end(await readFile(new URL(name, import.meta.url)));
      return;
    }
    send(res, 404, { ok: false, error: 'NOT_FOUND' });
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  makeServer().listen(4391, '127.0.0.1', () => console.log('Demo: http://127.0.0.1:4391'));
}
