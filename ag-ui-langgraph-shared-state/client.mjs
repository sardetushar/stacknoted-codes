import { applyEvent } from './state.mjs';
let state = await (await fetch('/state')).json();
let activeRun = null;
const byId = id => document.getElementById(id);
const render = () => {
  byId('view').textContent = 'Revision ' + state.revision + ' · Priority: ' + state.priority + ' · Queue: ' + state.queue;
  byId('priority').value = state.priority;
};
const refresh = async () => { state = await (await fetch('/state')).json(); render(); };
const post = (url, data) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
render();

byId('edit').onclick = async () => {
  const response = await post('/edit', { revision: state.revision, priority: byId('priority').value });
  const snapshot = await response.json();
  if (snapshot.revision >= state.revision) { state = snapshot; render(); }
  byId('status').textContent = response.ok ? 'Human edit saved' : 'Edit conflict. Refreshed.';
};
byId('continue').onclick = async () => {
  if (activeRun) await post('/continue', { runId: activeRun });
  byId('continue').disabled = true;
};
byId('run').onclick = async () => {
  activeRun = crypto.randomUUID();
  byId('run').disabled = true;
  byId('events').textContent = '';
  byId('status').textContent = 'Running';
  try {
    const response = await post('/agent', { threadId: 'work-order', runId: activeRun,
      state, messages: [], tools: [], context: [], forwardedProps: {} });
    if (!response.ok) throw Error('Run request failed');
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let terminal = false;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value,{stream:true});
      let end;
      while ((end = buffer.indexOf('\n\n')) >= 0) {
        const frame = buffer.slice(0,end);
        buffer = buffer.slice(end+2);
        if (!frame.startsWith('data: ')) continue;
        const event = JSON.parse(frame.slice(6));
        byId('events').textContent += JSON.stringify(event) + '\n';
        state = applyEvent(state,event); render();
        if (event.type === 'STATE_SNAPSHOT' && !terminal) byId('continue').disabled = false;
        if (event.type === 'RUN_ERROR' || event.type === 'RUN_FINISHED') {
          terminal = true;
          byId('status').textContent = event.type === 'RUN_ERROR' ? event.code + ': ' + event.message : 'Finished';
        }
      }
    }
    if (!terminal) { await refresh(); throw Error('Stream ended early; refreshed state'); }
  } catch (error) {
    await refresh();
    byId('status').textContent = error.message;
  } finally {
    activeRun = null; byId('run').disabled = false; byId('continue').disabled = true;
  }
};
