# AG-UI shared work order with LangGraph
A single synthetic workspace demonstrates real LangGraph execution, AG-UI Python event encoding over SSE, versioned business state and a browser consumer for the events emitted by this lab.

Python 3.14.7 and Node 24.21.0 tested. Install in an isolated virtual environment:
```sh
python -m pip install -r requirements.txt
python -m unittest -v
node --test test_state.mjs
python lab.py
```
Open http://127.0.0.1:4392/. Select Run agent, change priority to urgent, save the human edit, then Continue agent. The old proposal is rejected at revision 8. Run again and Continue agent to commit Escalation at revision 9. The pause is a deliberately scripted local test barrier (30 seconds); it is not an AG-UI or LangGraph checkpoint/interrupt implementation. The actual AG-UI SDK encodes RUN_STARTED, STATE_SNAPSHOT, STATE_DELTA, RUN_ERROR and RUN_FINISHED. We use a small explicit adapter and consumer rather than the separate ag-ui-langgraph package. The graph's decision is deterministic; no API key or live LLM is used. The service is a loopback-only single-workspace fixture; production needs identity, durable transactional storage, idempotency and real interruption/reconnect controls.

Run `node browser-test.mjs` with the demo server stopped and an installed Chrome executable. Set `CHROME_BIN` if Chrome is not at the default path. Activate the isolated Python environment first, or set `PYTHON_BIN` to its Python executable. The script launches and stops its own loopback server and uses a new temporary Chrome profile.

Read the full guide: https://stacknoted.com/blog/ag-ui-langgraph-shared-state/
