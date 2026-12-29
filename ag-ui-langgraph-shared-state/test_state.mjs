import test from 'node:test';
import assert from 'node:assert/strict';
import { applyEvent } from './state.mjs';

test('apply patch only to matching revision',()=>{
  const state={revision:7,priority:'normal',queue:'Unassigned'};
  const event={type:'STATE_DELTA',delta:[{op:'test',path:'/revision',value:7},
    {op:'replace',path:'/queue',value:'General'},{op:'replace',path:'/revision',value:8}]};
  assert.deepEqual(applyEvent(state,event),{...state,revision:8,queue:'General'});
  assert.throws(()=>applyEvent({ ...state, revision:8, priority:'urgent' },event),/Revision mismatch/);
  assert.equal(state.revision,7);
});
test('older snapshot ignored and newer snapshot replaces state',()=>{
  const state={revision:8,priority:'urgent',queue:'Unassigned'};
  assert.equal(applyEvent(state,{type:'STATE_SNAPSHOT',snapshot:{revision:7}}),state);
  assert.deepEqual(applyEvent(state,{type:'STATE_SNAPSHOT',snapshot:{revision:9,queue:'Escalation'}}),
    {revision:9,queue:'Escalation'});
});
