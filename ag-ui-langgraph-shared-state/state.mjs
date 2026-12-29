// This small consumer handles only the three paths emitted by this lab.
export function applyEvent(current, event) {
  if (event.type === 'STATE_SNAPSHOT') {
    if (event.snapshot.revision < current.revision) return current;
    return { ...event.snapshot };
  }
  if (event.type !== 'STATE_DELTA') return current;
  const next = { ...current };
  const patch = event.delta;
  if (patch[0]?.op !== 'test' || patch[0]?.path !== '/revision' ||
      patch[0]?.value !== next.revision) throw Error('Revision mismatch; refresh snapshot');
  for (const item of patch.slice(1)) {
    if (item.op !== 'replace' || !['/queue', '/revision'].includes(item.path)) {
      throw Error('Unsupported lab patch');
    }
    next[item.path.slice(1)] = item.value;
  }
  return next;
}
