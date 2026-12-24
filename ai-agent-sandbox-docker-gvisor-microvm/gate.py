"""A tiny proxy for the demo. It passes requests to one host and port. Everything else gets a 403."""
import http.client
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ALLOWED = (sys.argv[1], int(sys.argv[2]))


class Gate(BaseHTTPRequestHandler):
    def do_GET(self):
        to = urlsplit(self.path)
        if (to.hostname, to.port) != ALLOWED:
            self.send_error(403, "not on the list")
            return
        c = http.client.HTTPConnection(*ALLOWED, timeout=3)
        c.request("GET", to.path + "?" + to.query)
        answer = c.getresponse()
        self.send_response(answer.status)
        self.end_headers()
        self.wfile.write(answer.read())
        c.close()

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), Gate).serve_forever()
