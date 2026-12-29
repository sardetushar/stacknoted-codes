import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, readFile, mkdtemp } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { makeServer } from './server.mjs';

const chromePath = process.env.CHROME_BIN || (process.platform === 'win32'
  ? 'C:/Program Files/Google/Chrome/Application/chrome.exe' : '/usr/bin/google-chrome');
const server = makeServer();
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const url = 'http://127.0.0.1:' + server.address().port + '/';
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function verify(enabled) {
  const testRoot = process.env.WEBMCP_PROFILE_ROOT || os.tmpdir();
  await mkdir(testRoot, { recursive: true });
  const profile = await mkdtemp(path.join(testRoot, 'webmcp-browser-'));
  const features = enabled ? '--enable-features=WebMCP,WebMCPTesting' : '--disable-features=WebMCP,WebMCPTesting';
  const chrome = spawn(chromePath, ['--headless=new','--disable-gpu','--no-first-run','--disable-background-networking',
    '--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',features,'--user-data-dir='+profile,'about:blank'],
    { windowsHide: true, stdio: 'ignore' });
  let ws;
  try {
    let port;
    for (let i=0;i<80;i++) { try { port=(await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split(/\r?\n/)[0]; break; } catch { await pause(100); } }
    assert.ok(port, 'Chrome DevTools endpoint unavailable');
    const tabs=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
    ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject});
    let sequence=0; const pending=new Map();
    ws.onmessage=event=>{const msg=JSON.parse(event.data);const call=pending.get(msg.id);if(call){pending.delete(msg.id);msg.error?call.reject(msg.error):call.resolve(msg.result)}};
    const call=(method,params={})=>new Promise((resolve,reject)=>{const id=++sequence;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
    const evaluate=async expression=>{const result=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true}); if(result.exceptionDetails)throw Error(JSON.stringify(result.exceptionDetails)); return result.result.value;};
    await call('Page.navigate',{url});
    for(let i=0;i<50;i++){if(await evaluate("document.readyState==='complete' && document.querySelector('#capability')?.textContent!=='Checking WebMCP support…'"))break; await pause(100)}
    const status=await evaluate("document.querySelector('#capability').textContent");
    const ua=await evaluate('navigator.userAgent');
    console.log(enabled ? 'flag enabled' : 'flag disabled',status,ua);
    if (enabled) {
      assert.equal(status,'WebMCP tool registered');
      const result=await evaluate(`(async()=>{
        const tools=await document.modelContext.getTools();
        const tool=tools.find(t=>t.name==='get_order_status');
        const own=await document.modelContext.executeTool(tool,{id:'O-1042'});
        const other=await document.modelContext.executeTool(tool,{id:'O-1043'});
        const invalid=await document.modelContext.executeTool(tool,{id:'invalid'});
        return {names:tools.map(t=>t.name),own,other,invalid};
      })()`);
      const normalize=v=>typeof v==='string'?JSON.parse(v):v;
      console.log('native',JSON.stringify(result));
      assert.deepEqual(result.names,['get_order_status']);
      assert.deepEqual(normalize(result.own),{ok:true,id:'O-1042',status:'dispatched'});
      assert.deepEqual(normalize(result.other),{ok:false,error:'ORDER_NOT_FOUND'});
      assert.deepEqual(normalize(result.invalid),{ok:false,error:'INVALID_ORDER_ID'});
      // Restore the own-order view for the UI assertion.
    } else {
      assert.equal(status,'WebMCP unavailable; the form is available.');
    }
    await evaluate("document.querySelector('#lookup button').click();true");
    for(let i=0;i<50;i++){if(await evaluate("document.querySelector('#result').textContent.includes('dispatched')"))break;await pause(100)}
    assert.deepEqual(JSON.parse(await evaluate("document.querySelector('#result').textContent")),{ok:true,id:'O-1042',status:'dispatched'});
    console.log('form result verified');
    await call('Browser.close').catch(()=>{});
  } finally { ws?.close(); chrome.kill(); }
}
try { await verify(true); await verify(false); } finally { server.close(); }
