export async function getOrderStatus({ id }) {
  if (typeof id !== 'string' || !/^O-\d{4}$/.test(id)) {
    return { ok: false, error: 'INVALID_ORDER_ID' };
  }
  const response = await fetch('/api/order?' + new URLSearchParams({ id }));
  return response.json();
}

function show(result) {
  document.querySelector('#result').textContent = JSON.stringify(result, null, 2);
  return result;
}

async function lookup(input) {
  return show(await getOrderStatus(input));
}

document.querySelector('#lookup').addEventListener('submit', async (event) => {
  event.preventDefault();
  await lookup({ id: document.querySelector('#order-id').value });
});

const context = document.modelContext;
const capability = document.querySelector('#capability');
if (typeof context?.registerTool === 'function') {
  try {
    const lifetime = new AbortController();
    await context.registerTool({
      name: 'get_order_status',
      description: 'Read the signed-in user’s order status by order ID.',
      inputSchema: { type: 'object', properties: { id: { type: 'string' } }, required: ['id'], additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: lookup,
    }, { signal: lifetime.signal });
    capability.textContent = 'WebMCP tool registered';
    // On a route change or sign-out, dispose the registration.
    window.addEventListener('pagehide', () => lifetime.abort(), { once: true });
  } catch {
    capability.textContent = 'Tool registration failed; the form is available.';
  }
} else {
  capability.textContent = 'WebMCP unavailable; the form is available.';
}
