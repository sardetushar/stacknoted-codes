"""Stands in for an LLM server: slow to load, then holds each request open for as long as asked. No model runs."""
import os
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LOAD_SECONDS = float(os.getenv("LOAD_SECONDS", "20"))
FINISH_REQUESTS = os.getenv("FINISH_REQUESTS", "on") == "on"
NODE = os.getenv("NODE_NAME", "")
active, stopping, lock = 0, False, threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global active
        url = urlparse(self.path)
        if url.path == "/health":
            return self.reply(503 if stopping else 200, "stopping" if stopping else "ok")
        with lock:
            active += 1
        try:
            time.sleep(float(parse_qs(url.query).get("seconds", ["0"])[0]))
            self.reply(200, NODE)
        finally:
            with lock:
                active -= 1

    def reply(self, status, text):
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *_):
        pass


def stop(*_):
    global stopping
    if not FINISH_REQUESTS:
        os._exit(0)
    stopping = True

    def leave():
        time.sleep(3)  # let the Service stop sending new requests here
        while active:
            time.sleep(0.1)
        os._exit(0)

    threading.Thread(target=leave).start()


signal.signal(signal.SIGTERM, stop)
time.sleep(LOAD_SECONDS)
ThreadingHTTPServer(("", 8000), Handler).serve_forever()
