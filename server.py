"""A single-household local grocery planner. Run with python3 server.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import secrets
import sqlite3
import sys
from urllib.parse import urlsplit, parse_qs
from http.cookies import SimpleCookie, CookieError
from threading import BoundedSemaphore
from security import SESSION_SECONDS, session_cookie, valid_cookie, validate_record
from diary import service
from db import database

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("GROCERY_DB", ROOT / "household.sqlite3"))
ASSETS = {"", "index.html", "app.js", "style.css", "sw.js", "nutrition.js", "nutrition-ui.js","diary.js","diary.html","access.js"}
MIME = {"html": "text/html", "js": "text/javascript", "css": "text/css"}


def initialize(rotate=False):
    if not os.environ.get("DATABASE_URL"):
        DB.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(DB, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if os.name == 'posix':
                os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS records (k TEXT PRIMARY KEY, v TEXT, revision INTEGER)")
        db.execute("CREATE TABLE IF NOT EXISTS metadata (k TEXT PRIMARY KEY, v TEXT)")
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('token', ?)", (secrets.token_urlsafe(32),))
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('household_id', ?)", (secrets.token_hex(16),))
        if rotate:
            db.execute("UPDATE metadata SET v=? WHERE k='token'", (secrets.token_urlsafe(32),))
        service.setup(db)
        return db.execute("SELECT v FROM metadata WHERE k='token'").fetchone()[0]


class HouseholdServer(ThreadingHTTPServer):
    def __init__(self, *args):
        self.workers = BoundedSemaphore(16)
        super().__init__(*args)

    def process_request(self, request, address):
        if not self.workers.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.workers.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.workers.release()


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    server_version = 'HealthyAssistant'
    sys_version = ''

    def address_string(self):
        return self.client_address[0]

    @property
    def token(self):
        if hasattr(self.server, 'token') and self.server.token:
            return self.server.token
        with database() as db:
            row = db.execute("SELECT v FROM metadata WHERE k='token'").fetchone()
            return row[0] if row else ""

    @property
    def session_key(self):
        if hasattr(self.server, 'session_key') and self.server.session_key:
            return self.server.session_key
        with database() as db:
            row = db.execute("SELECT v FROM metadata WHERE k='session_key'").fetchone()
            if row:
                return bytes.fromhex(row[0]) if isinstance(row[0], str) else row[0]
            key = secrets.token_bytes(32)
            db.execute("INSERT OR REPLACE INTO metadata VALUES (?, ?)", ('session_key', key.hex()))
            return key

    @property
    def cookie_name(self):
        if hasattr(self.server, 'cookie_name') and self.server.cookie_name:
            return self.server.cookie_name
        is_vercel = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_URL"))
        if is_vercel:
            return 'ha_session'
        port = getattr(self.server, 'server_port', None)
        return f'ha_session_{port}' if port else 'ha_session'

    @property
    def household_id(self):
        if hasattr(self.server, 'household_id') and self.server.household_id:
            return self.server.household_id
        with database() as db:
            row = db.execute("SELECT v FROM metadata WHERE k='household_id'").fetchone()
            return row[0] if row else "household"

    def parse_request(self):
        if not super().parse_request():
            return False
        port = getattr(self.server, 'server_port', 80)
        permitted = {f'localhost:{port}', f'127.0.0.1:{port}', 'localhost', '127.0.0.1'}
        if port == 80:
            permitted.update(('localhost', '127.0.0.1'))
        hosts = self.headers.get_all('Host', [])
        is_vercel = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_URL"))
        if len(hosts) != 1 or (not is_vercel and hosts[0].lower() not in permitted):
            self.reply(403, {'error':'Use the local household address.'})
            return False
        origins = self.headers.get_all('Origin', [])
        host_hdr = hosts[0].lower()
        if origins:
            orig = origins[0].lower()
            valid_origins = {'http://' + host_hdr, 'https://' + host_hdr}
            if orig not in valid_origins or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                self.reply(403, {'error':'Open HealthyAssistant directly.'})
                return False
        elif self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.reply(403, {'error':'Open HealthyAssistant directly.'})
            return False
        return True

    def reply(self, code, body, kind="application/json", cookie=None, headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Permitted-Cross-Domain-Policies", "none")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; worker-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def bearer(self):
        auth = self.headers.get('Authorization','')
        return auth.isascii() and secrets.compare_digest(auth, 'Bearer ' + self.token)

    def authorized(self):
        if self.bearer():
            return True
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get('Cookie',''))
        except CookieError:
            pass
        name = self.cookie_name
        host = self.headers.get('Host', '')
        safe_origin = self.headers.get('Origin') in ('http://' + host, 'https://' + host)
        safe_request = self.command in ('GET', 'HEAD') or safe_origin
        if safe_request and name in cookies and valid_cookie(self.session_key, cookies[name].value):
            return True
        self.reply(403, {"error":"Session ended. Reopen the private household link."})
        return False

    def get_request_path(self):
        orig = self.headers.get('x-matched-path') or self.headers.get('x-forwarded-uri') or self.headers.get('x-original-url')
        if orig:
            return urlsplit(orig).path
        raw = urlsplit(self.path)
        qs = parse_qs(raw.query)
        if '__path__' in qs and qs['__path__']:
            return qs['__path__'][0]
        path = raw.path
        if path == "/api/index.py":
            return "/api"
        if path.startswith("/api/index.py/"):
            return "/api/" + path[len("/api/index.py/"):]
        return path

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.get_request_path()
        if path == "/api":
            if self.authorized():
                with database() as db:
                    self.reply(200, {k: [rev, json.loads(v)] for k, v, rev in db.execute("SELECT k, v, revision FROM records")})
            return
        name = path.removeprefix("/")
        if name.startswith("web/"):
            name = name[4:]
        if name not in ASSETS:
            return self.reply(404, {'error': 'Not found'})
        file = ROOT / "web" / (name or "index.html")
        if not file.is_file():
            file = ROOT / "public" / (name or "index.html")
        if not file.is_file():
            return self.reply(404, {'error': 'Not found'})
        suffix = file.suffix[1:] if file.suffix else 'html'
        self.reply(200, file.read_bytes(), MIME.get(suffix, 'application/octet-stream'))

    def do_PUT(self):
        self.reply(405, {'error': 'Method not allowed'}, headers={'Allow': 'GET, POST, HEAD'})

    def do_DELETE(self):
        self.reply(405, {'error': 'Method not allowed'}, headers={'Allow': 'GET, POST, HEAD'})

    def do_PATCH(self):
        self.reply(405, {'error': 'Method not allowed'}, headers={'Allow': 'GET, POST, HEAD'})

    def do_POST(self):
        path = self.get_request_path()
        if path == '/api/session':
            if not self.bearer():
                return self.reply(403, {'error':'Reopen the private household link.'})
            cookie = (self.cookie_name + '=' + session_cookie(self.session_key)
                      + f'; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}')
            return self.reply(200, {'household':self.household_id}, cookie=cookie)
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) != 1:
            return self.reply(400, {'error':'Expected one content length.'})
        if path.startswith("/api/diary/"):
            if not self.authorized():
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 65536:
                    return self.reply(413, {'error': 'Payload exceeds 64 KB limit.'})
                body = self.rfile.read(size)
                payload = json.loads(body)
                if type(payload) is not dict:
                    raise ValueError('Expected an object')
                with database() as db:
                    operation = path[11:]
                    writes = {'calibrate','share','custom_recipe','custom','save','remove','log','complete','stock'}
                    db.execute("BEGIN IMMEDIATE" if operation in writes else "BEGIN")
                    if operation == 'kirana':
                        caps = payload['max_grams']
                        if not isinstance(caps, dict) or not 1 <= len(caps) <= 100:
                            raise ValueError('Unsupported basket size')
                        # Each 25 g increment rescans every candidate.
                        grams = sum(service.number(v) for v in caps.values())
                        if min(12000, 1 + grams / 25) * len(caps) > 150000:
                            raise ValueError('Basket exceeds calculation limit')
                    result = service.action(db, operation, payload)
                return self.reply(200, result)
            except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError, IndexError, RecursionError, sqlite3.Error, json.JSONDecodeError):
                return self.reply(400, {"error": "Check the selected action, food, quantities and date."})
        if path != "/api":
            return self.reply(404, {'error': 'Not found'})
        if not self.authorized():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                return self.reply(413, {'error': 'Payload exceeds 64 KB limit.'})
            body = self.rfile.read(size)
            patch = json.loads(body)
            key, base, value = patch["key"], patch["base"], patch["value"]
            if not isinstance(key, str) or len(key) > 150 or type(base) is not int or base < 0:
                return self.reply(400, {'error': 'Invalid patch fields.'})
            validate_record(key,value)
        except (ValueError, KeyError, TypeError, RecursionError, sqlite3.Error, json.JSONDecodeError):
            return self.reply(400, {'error': 'Invalid patch record.'})
        try:
            with database() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT revision, v FROM records WHERE k=?", (key,)).fetchone()
                revision, current = (row[0], json.loads(row[1])) if row else (0, None)
                if base != revision:
                    return self.reply(200 if current == value else 409, [revision, current])
                db.execute("INSERT OR REPLACE INTO records VALUES (?, ?, ?)", (key, json.dumps(value), revision + 1))
                db.commit()
                self.reply(200, [revision + 1, value])
        except sqlite3.Error:
            self.reply(500, {'error': 'Database transaction failed.'})


if __name__ == "__main__":
    server = HouseholdServer(("127.0.0.1", int(os.getenv("PORT", "8080"))), Handler)
    server.token = initialize(rotate='--rotate-link' in sys.argv[1:])
    server.session_key = secrets.token_bytes(32)
    server.cookie_name = f'ha_session_{server.server_port}'
    with database() as db:
        server.household_id = db.execute("SELECT v FROM metadata WHERE k='household_id'").fetchone()[0]
    print(f"Open http://127.0.0.1:{server.server_port}/#{server.token}", flush=True)
    server.serve_forever()
