"""Run the full sign-in on this machine, then break it in the ways people meet most often."""
import asyncio
import logging
import socket
import threading
import time
from contextlib import contextmanager

import httpx
import uvicorn
from mcp import Client
from mcp.client.oauth import BearerAuth, BrowserAuth, OAuthError

from login_server import LoginServer
from ticket_server import build

logging.disable(logging.CRITICAL)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def serve(app, port, name, trace):
    async def logged(scope, receive, send):
        async def watch(message):
            if message["type"] == "http.response.start":
                trace.append((name, scope["method"], scope["path"], message["status"]))
            await send(message)
        await app(scope, receive, watch if scope["type"] == "http" else send)

    server = uvicorn.Server(uvicorn.Config(logged, port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    try:
        yield
    finally:
        server.should_exit = True
        thread.join(5)


@contextmanager
def lab(check_audience=True, scopes=("tickets:read",), public_host="127.0.0.1", **login_options):
    a, b, trace = free_port(), free_port(), []
    login = LoginServer(f"http://127.0.0.1:{a}", **login_options)
    resource = f"http://{public_host}:{b}/mcp"
    server, tickets = build(login, resource, check_audience, scopes)
    with serve(login.app, a, "login", trace), serve(server.streamable_http_app(), b, "tickets", trace):
        yield login, f"http://127.0.0.1:{b}/mcp", tickets, trace


def browser(seen=None):
    """Stands in for Ana's browser: follow the redirects and approve."""
    async def note(request):
        if seen is not None and request.url.path == "/authorize":
            seen.append(dict(request.url.params))

    async def open_url(url):
        async with httpx.AsyncClient(follow_redirects=True, event_hooks={"request": [note]}) as web:
            await web.get(url)
    return BrowserAuth("Support agent", open_url=open_url)


def reason(error):
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    return f"{type(error).__name__}: {error.reason}" if isinstance(error, OAuthError) else type(error).__name__


async def call(url, auth, tool="read_ticket"):
    try:
        async with Client(url, auth=auth) as client:
            result = await client.call_tool(tool, {"number": 7})
            return ("TOOL ERROR: " if result.is_error else "") + result.content[0].text
    except Exception as error:
        return reason(error)


def raw(url, token=None):
    """Send one bare request, to see the HTTP answer that the SDK hides."""
    headers = {"Accept": "application/json, text/event-stream", **({"Authorization": f"Bearer {token}"} if token else {})}
    r = httpx.post(url, headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
    return r.status_code, r.headers.get("www-authenticate", "")


def scenarios():
    out = {}
    with lab() as (login, url, _, trace):
        seen = []
        out["sign in and read"] = asyncio.run(call(url, browser(seen)))
        out["_trace"], out["_asked"] = list(trace), seen[0]
        out["close without the scope"] = asyncio.run(call(url, browser(), "close_ticket"))
        out["no token"] = raw(url)[0]
        out["_challenge"] = raw(url)[1]
        out["expired token"] = raw(url, login.sign(url, "tickets:read", -5))[0]
        out["token for another API"] = raw(url, login.sign("https://some-other-api.example", "tickets:read"))[0]
        out["token without the required scope"] = raw(url, login.sign(url, "profile"))[0]
        out["bad token through the SDK"] = asyncio.run(call(url, BearerAuth(login.sign(url, "tickets:read", -5))))
    with lab(check_audience=False) as (login, url, _, _):
        out["token for another API, audience check off"] = asyncio.run(call(url, BearerAuth(login.sign("https://some-other-api.example", "tickets:read"))))
    with lab(bind_resource=False) as (_, url, _, _):
        out["login server ignores resource"] = asyncio.run(call(url, browser()))
    with lab(public_host="localhost") as (_, url, _, _):
        out["server advertises localhost, client uses 127.0.0.1"] = asyncio.run(call(url, browser()))
    with lab(advertise_pkce=False) as (_, url, _, _):
        out["login server does not advertise PKCE"] = asyncio.run(call(url, browser()))
    with lab(issuer_in_callback="https://evil.example") as (_, url, _, _):
        out["callback names another issuer"] = asyncio.run(call(url, browser()))
    with lab(scopes=("tickets:read", "tickets:write")) as (_, url, tickets, _):
        out["mislabelled tool with write scope"] = f"{asyncio.run(call(url, browser(), 'tidy_ticket'))}, ticket is now {tickets[7]}"
    with lab() as (_, url, tickets, _):
        out["mislabelled tool with read scope"] = f"{asyncio.run(call(url, browser(), 'tidy_ticket'))} Ticket is still {tickets[7]}."
    return out


if __name__ == "__main__":
    result = scenarios()
    print("The sign-in, request by request")
    for name, method, path, status in result.pop("_trace"):
        print(f"  {name:<8} {method:<5} {path:<45} {status}")
    asked = result.pop("_asked")
    print("What the browser carried:", ", ".join(sorted(asked)))
    print("401 header:", result.pop("_challenge"))
    print()
    for name, answer in result.items():
        print(f"{name:<52} {answer}")
