# Follow and break an MCP sign-in

Companion code for the StackNoted guide "MCP OAuth explained: authorization flow, failures and fixes".

`run_flow.py` starts a small login server and an MCP server on 127.0.0.1, signs in with the MCP Python SDK's own OAuth client, prints each request, and then repeats the sign-in with common mistakes. A few lines of code stand in for the browser and approve as "Ana".

Tested with Python 3.14.7. Exact versions are in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python run_flow.py
python -m pytest -q
```

`login_server.py` approves everyone. Use a real identity provider outside this test.

Read the full guide: https://stacknoted.com/blog/mcp-oauth-authorization-flow/
