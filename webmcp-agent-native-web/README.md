# WebMCP order desk
A synthetic order-status service with a normal accessible form and a browser-native WebMCP read tool. The server owns the fixture identity and permissions. No real orders or accounts; cancellation is disabled. Node 24.21.0, no npm dependencies.

Run:
```sh
node --test test.mjs
node server.mjs
```
Open http://127.0.0.1:4391/. The standard form works even if the experimental API is unavailable. In a compatible Chromium build activate WebMCP for local testing, using the browser launch option documented for your tested release. After the tool is registered use the browser's console on the demo page:
```js
const tool = (await document.modelContext.getTools()).find(t => t.name === 'get_order_status');
await document.modelContext.executeTool(tool, {id: 'O-1042'});
```
Use the provided browser test separately with a fresh isolated Chrome profile, never a personal signed-in profile. In a regular deployment enforce real authenticated session permissions, origin/CSRF controls and validation server-side. This demo does not implement real authentication or an external model client.

Run `node browser-test.mjs` with the demo server stopped and an installed Chrome executable. Set `CHROME_BIN` if Chrome is not at the default path. The script starts its own loopback server and opens separate fresh browser profiles with WebMCP enabled and disabled.

Read the full guide: https://stacknoted.com/blog/webmcp-agent-native-web/
