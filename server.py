"""A single-household local grocery planner. Run with python3 server.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import secrets
import sqlite3
import sys
from http.cookies import SimpleCookie, CookieError
from threading import BoundedSemaphore
from security import SESSION_SECONDS, session_cookie, valid_cookie, validate_record
from diary import service

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("GROCERY_DB", ROOT / "household.sqlite3"))
ASSETS = {"", "index.html", "app.js", "style.css", "sw.js", "nutrition.js", "nutrition-ui.js","diary.js","diary.html","access.js"}
MIME = {"html": "text/html", "js": "text/javascript", "css": "text/css"}


def database():
    return sqlite3.connect(DB, timeout=10)


def initialize(rotate=False):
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

    def parse_request(self):
        if not super().parse_request():
            return False
        port = self.server.server_port
        permitted = {f'localhost:{port}', f'127.0.0.1:{port}'}
        if port == 80:
            permitted.update(('localhost', '127.0.0.1'))
        hosts = self.headers.get_all('Host', [])
        if len(hosts) != 1 or hosts[0].lower() not in permitted:
            self.reply(403, {'error':'Use the local household address.'})
            return False
        origins = self.headers.get_all('Origin', [])
        if (origins and origins != ['http://' + hosts[0]]) or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.reply(403, {'error':'Open HealthyAssistant directly.'})
            return False
        return True

    def reply(self, code, body, kind="application/json", cookie=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; worker-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def bearer(self):
        auth = self.headers.get('Authorization','')
        return auth.isascii() and secrets.compare_digest(auth, 'Bearer ' + self.server.token)

    def authorized(self):
        if self.bearer():
            return True
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get('Cookie',''))
        except CookieError:
            pass
        name = self.server.cookie_name
        safe_request = self.command == 'GET' or self.headers.get('Origin') == 'http://' + self.headers['Host']
        if safe_request and name in cookies and valid_cookie(self.server.session_key,cookies[name].value):
            return True
        self.reply(403, {"error":"Session ended. Reopen the private household link."})
        return False

    def do_GET(self):
        if self.path == "/api":
            if self.authorized():
                with database() as db:
                    self.reply(200, {k: [rev, json.loads(v)] for k, v, rev in db.execute("SELECT * FROM records")})
            return
        name = self.path.removeprefix("/")
        if name not in ASSETS:
            return self.reply(404, {})
        file = ROOT / "web" / (name or "index.html")
        self.reply(200, file.read_bytes(), MIME[file.suffix[1:]])

    def do_POST(self):
        if self.path == '/api/session':
            if not self.bearer():
                return self.reply(403, {'error':'Reopen the private household link.'})
            cookie = (self.server.cookie_name + '=' + session_cookie(self.server.session_key)
                      + f'; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}')
            return self.reply(200, {'household':self.server.household_id}, cookie=cookie)
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) != 1:
            return self.reply(400, {'error':'Expected one content length.'})
        if self.path.startswith("/api/diary/"):
            if not self.authorized():
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 65536:
                    return self.reply(413, {})
                payload = json.loads(self.rfile.read(size))
                if type(payload) is not dict:
                    raise ValueError('Expected an object')
                with database() as db:
                    operation = self.path[11:]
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
            except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError, IndexError, RecursionError, sqlite3.ProgrammingError):
                return self.reply(400, {"error": "Check the selected action, food, quantities and date."})
        if self.path != "/api":
            return self.reply(404, {})
        if not self.authorized():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                return self.reply(413, {})
            patch = json.loads(self.rfile.read(size))
            key, base, value = patch["key"], patch["base"], patch["value"]
            if not isinstance(key, str) or len(key) > 150 or type(base) is not int or base < 0:
                return self.reply(400, {})
            validate_record(key,value)
        except (ValueError, KeyError, TypeError, RecursionError):
            return self.reply(400, {})
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision,v FROM records WHERE k=?", (key,)).fetchone()
            revision, current = (row[0], json.loads(row[1])) if row else (0, None)
            if base != revision:
                return self.reply(200 if current == value else 409, [revision, current])
            db.execute("INSERT OR REPLACE INTO records VALUES (?, ?, ?)", (key, json.dumps(value), revision + 1))
            db.commit()
            self.reply(200, [revision + 1, value])


if __name__ == "__main__":
    server = HouseholdServer(("127.0.0.1", int(os.getenv("PORT", "8080"))), Handler)
    server.token = initialize(rotate='--rotate-link' in sys.argv[1:])
    server.session_key = secrets.token_bytes(32)
    server.cookie_name = f'ha_session_{server.server_port}'
    with database() as db:
        server.household_id = db.execute("SELECT v FROM metadata WHERE k='household_id'").fetchone()[0]
    print(f"Open http://localhost:{server.server_port}/#{server.token}", flush=True)
    server.serve_forever()
