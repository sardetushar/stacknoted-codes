import test from 'node:test';
import assert from 'node:assert/strict';
import { makeServer } from './server.mjs';

const server = makeServer();
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const base = 'http://127.0.0.1:' + server.address().port;
test.after(() => server.close());

test('own order is readable', async () => {
  const r = await fetch(base + '/api/order?id=O-1042');
  assert.equal(r.status, 200);
  assert.deepEqual(await r.json(), { ok: true, id: 'O-1042', status: 'dispatched' });
});

test('other user order returns generic not found', async () => {
  const r = await fetch(base + '/api/order?id=O-1043');
  assert.equal(r.status, 404);
  assert.deepEqual(await r.json(), { ok: false, error: 'ORDER_NOT_FOUND' });
});

test('reader cannot cancel even with invented client permissions', async () => {
  const r = await fetch(base + '/api/cancel?id=O-1042', {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Scope': 'order:cancel' },
    body: JSON.stringify({ scope: 'order:cancel' })
  });
  assert.equal(r.status, 403);
  assert.deepEqual(await r.json(), { ok: false, error: 'FORBIDDEN' });
  assert.equal((await (await fetch(base + '/api/order?id=O-1042')).json()).status, 'dispatched');
});
