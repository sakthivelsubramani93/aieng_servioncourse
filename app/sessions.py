"""SQLite session store: survives restarts."""

import json
import sqlite3
from contextlib import closing


class Sessions:
    def __init__(self, path):
        self.path = path
        self._run("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, data TEXT)")

    def _run(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute(sql, args).fetchone()

    def get(self, session_id):
        row = self._run("SELECT data FROM sessions WHERE id=?", (session_id,))
        return json.loads(row[0]) if row else None

    def save(self, session_id, data):
        self._run("INSERT OR REPLACE INTO sessions VALUES (?,?)", (session_id, json.dumps(data)))
