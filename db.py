"""Unified database connection layer supporting both SQLite (local) and Neon PostgreSQL (cloud)."""
import os
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCAL_DB = Path(os.environ.get("GROCERY_DB", ROOT / "household.sqlite3"))
DATABASE_URL = os.environ.get("DATABASE_URL")

try:
    import psycopg2
    from psycopg2 import pool, extras
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

_pg_pool = None


def get_pg_pool(url):
    global _pg_pool
    if _pg_pool is None:
        _pg_pool = pool.SimpleConnectionPool(1, 10, url, sslmode='require')
    return _pg_pool


class PGStatementTranslator:
    @staticmethod
    def translate(sql):
        s = sql.strip()
        if re.match(r'^BEGIN(\s+IMMEDIATE)?$', s, re.IGNORECASE):
            return ""  # psycopg2 handles transactions automatically

        # Translate ? to %s for parameter placeholders
        s = s.replace('?', '%s')

        # Translate SQLite upserts to Postgres upserts
        replacements = [
            (r'INSERT\s+OR\s+IGNORE\s+INTO\s+metadata\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO metadata VALUES (\1) ON CONFLICT (k) DO NOTHING'),
            (r'INSERT\s+OR\s+IGNORE\s+INTO\s+diary_complete\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO diary_complete VALUES (\1) ON CONFLICT (person, day) DO NOTHING'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+records\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO records VALUES (\1) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v, revision=EXCLUDED.revision'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+metadata\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO metadata VALUES (\1) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+food_profile\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO food_profile VALUES (\1) ON CONFLICT (id) DO UPDATE SET source=EXCLUDED.source, confidence=EXCLUDED.confidence'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+diary_meal\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO diary_meal VALUES (\1) ON CONFLICT (id) DO UPDATE SET person=EXCLUDED.person, day=EXCLUDED.day, body=EXCLUDED.body'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+diary_saved\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO diary_saved VALUES (\1) ON CONFLICT (person, name) DO UPDATE SET items=EXCLUDED.items'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+diary_measure\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO diary_measure VALUES (\1) ON CONFLICT (food, unit) DO UPDATE SET grams=EXCLUDED.grams'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+diary_recipe\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO diary_recipe VALUES (\1) ON CONFLICT (food) DO UPDATE SET yield_g=EXCLUDED.yield_g, parts=EXCLUDED.parts'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+diary_alert\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO diary_alert VALUES (\1) ON CONFLICT (person, day) DO UPDATE SET body=EXCLUDED.body'),
            (r'INSERT\s+OR\s+REPLACE\s+INTO\s+food_alias\s+VALUES\s*\(([^)]+)\)',
             r'INSERT INTO food_alias VALUES (\1) ON CONFLICT (alias) DO UPDATE SET food=EXCLUDED.food'),
        ]

        for pattern, repl in replacements:
            s = re.sub(pattern, repl, s, flags=re.IGNORECASE)

        return s


class PGConnectionWrapper:
    def __init__(self, raw_conn, is_pooled=False):
        self._conn = raw_conn
        self._is_pooled = is_pooled

    def execute(self, sql, params=None):
        translated = PGStatementTranslator.translate(sql)
        cur = self._conn.cursor()
        if not translated:
            return cur
        cur.execute(translated, params or ())
        return cur

    def executemany(self, sql, seq_of_params):
        translated = PGStatementTranslator.translate(sql)
        cur = self._conn.cursor()
        if not translated:
            return cur
        params_list = list(seq_of_params)
        if params_list:
            extras.execute_batch(cur, translated, params_list, page_size=200)
        return cur

    def executescript(self, script):
        cur = self._conn.cursor()
        for statement in script.split(';'):
            translated = PGStatementTranslator.translate(statement)
            if translated:
                cur.execute(translated)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        if self._is_pooled and _pg_pool is not None:
            _pg_pool.putconn(self._conn)
        else:
            self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()
        self.close()


def database():
    db_url = os.environ.get("DATABASE_URL")
    if db_url and HAS_PSYCOPG2:
        try:
            # Connect to Neon Postgres
            pool_instance = get_pg_pool(db_url)
            raw = pool_instance.getconn()
            # Ensure search path is set to healthyassistant
            cur = raw.cursor()
            cur.execute("CREATE SCHEMA IF NOT EXISTS healthyassistant")
            cur.execute("SET search_path TO healthyassistant, public")
            raw.commit()
            return PGConnectionWrapper(raw, is_pooled=True)
        except Exception:
            # Fallback to direct connection if pooling error
            raw = psycopg2.connect(db_url, sslmode='require')
            cur = raw.cursor()
            cur.execute("CREATE SCHEMA IF NOT EXISTS healthyassistant")
            cur.execute("SET search_path TO healthyassistant, public")
            raw.commit()
            return PGConnectionWrapper(raw, is_pooled=False)
    else:
        # SQLite local fallback
        LOCAL_DB.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(LOCAL_DB, timeout=10)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn
