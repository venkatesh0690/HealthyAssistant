"""A single-household local grocery planner. Run with python3 server.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import secrets
import sqlite3
from diary import service

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("GROCERY_DB", ROOT / "household.sqlite3"))
ASSETS = {"", "index.html", "app.js", "style.css", "sw.js", "nutrition.js", "nutrition-ui.js","diary.js","diary.html"}
MIME = {"html": "text/html", "js": "text/javascript", "css": "text/css"}


def database():
    return sqlite3.connect(DB, timeout=10)


def initialize():
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS records (k TEXT PRIMARY KEY, v TEXT, revision INTEGER)")
        db.execute("CREATE TABLE IF NOT EXISTS metadata (k TEXT PRIMARY KEY, v TEXT)")
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('token', ?)", (secrets.token_urlsafe(32),))
        service.setup(db)
        return db.execute("SELECT v FROM metadata WHERE k='token'").fetchone()[0]


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        if secrets.compare_digest(self.headers.get("Authorization", ""), "Bearer " + self.server.token):
            return True
        self.reply(403, {"error": "Open the household link printed by the server."})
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
        if self.path.startswith("/api/diary/"):
            if not self.authorized():
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 65536:
                    return self.reply(413, {})
                payload = json.loads(self.rfile.read(size))
                with database() as db:
                    db.execute("BEGIN IMMEDIATE")
                    result = service.action(db, self.path[11:], payload)
                return self.reply(200, result)
            except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError) as error:
                return self.reply(400, {"error": str(error)})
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
            if not isinstance(key, str) or len(key) > 150 or type(base) is not int:
                return self.reply(400, {})
        except (ValueError, KeyError, TypeError):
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
    server = ThreadingHTTPServer(("127.0.0.1", int(os.getenv("PORT", "8080"))), Handler)
    server.token = initialize()
    print(f"Open http://localhost:{server.server_port}/#{server.token}", flush=True)
    server.serve_forever()
