"""CryoMatch protected prototype. No databases, personal-data intake or tracking."""
import os, base64, hmac
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
MEDIA = {"industrial.jpg", "mold.jpg", "bakery.jpg"}
def authorized(header):
    password = os.environ.get("CONTROL_PASSWORD", "")
    if len(password) < 20 or not header or not header.startswith("Basic "):
        return False
    try:
        actual = base64.b64decode(header[6:], validate=True)
        expected = ("admin:" + password).encode("utf-8")
        return hmac.compare_digest(actual, expected)
    except (ValueError, UnicodeError):
        return False

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def send_data(self, status, body, content_type="text/plain; charset=utf-8", challenge=False, head=False, public=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=86400" if public else "no-store")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
        if challenge:
            self.send_header("WWW-Authenticate", 'Basic realm="CryoMatch Control Center", charset="UTF-8"')
        self.end_headers()
        if not head:
            self.wfile.write(body)
    def handle_read(self, head=False):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.send_data(200,b"ok",head=head)
            return
        if path.startswith("/media/"):
            name=path.removeprefix("/media/")
            if name in MEDIA:
                file=ROOT/"media"/name
                if file.is_file():
                    self.send_data(200,file.read_bytes(),"image/jpeg",head=head,public=True)
                    return
            self.send_data(404,b"Reference image unavailable",head=head)
            return
        if len(os.environ.get("CONTROL_PASSWORD","")) < 20:
            self.send_data(503,b"Control Center locked. Owner must configure CONTROL_PASSWORD on Render.",head=head)
            return
        if not authorized(self.headers.get("Authorization")):
            self.send_data(401,b"CryoMatch Control Center - authentication required.",challenge=True,head=head)
            return
        if path in ("/","/control"):
            self.send_data(200,(ROOT/"dashboard.html").read_bytes(),"text/html; charset=utf-8",head=head)
            return
        self.send_data(404,b"Not found",head=head)
    def do_GET(self):
        self.handle_read()
    def do_HEAD(self):
        self.handle_read(head=True)
    def do_POST(self):
        self.send_data(405,b"No data submission supported")
    do_PUT = do_POST
    do_DELETE = do_POST
    do_PATCH = do_POST

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","10000"))),Handler).serve_forever()
