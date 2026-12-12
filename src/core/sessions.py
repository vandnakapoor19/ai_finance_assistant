"""Bounded, local SQLite conversation memory for the single-user development app."""
import json
import sqlite3
from contextlib import contextmanager
import time
from pathlib import Path
from threading import RLock
from src.core.market_data import DATA_DIR

class SessionStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else DATA_DIR / "sessions.sqlite3"
        self.locks = [RLock() for _ in range(64)]

    def lock(self, session_id):
        return self.locks[hash(str(session_id)) % len(self.locks)]

    @contextmanager
    def _db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY, session TEXT, scope TEXT, "
                       "question TEXT, answer TEXT, context TEXT, created REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS session_lookup ON turns(session, scope, id)")
            db.execute("DELETE FROM turns WHERE created < ?", (time.time() - 7 * 86400,))
            with db:
                yield db
        finally:
            db.close()

    def read(self, session_id, scope):
        with self._db() as db:
            rows = db.execute("SELECT question,answer,context FROM turns WHERE session=? AND scope=? "
                              "ORDER BY id DESC LIMIT 6", (str(session_id), scope)).fetchall()
        history = []
        for question, answer, _ in reversed(rows):
            history.extend([{"role": "user", "content": question}, {"role": "assistant", "content": answer}])
        return history, json.loads(rows[0][2]) if rows else {}

    def append(self, session_id, scope, question, answer, context):
        with self._db() as db:
            db.execute("INSERT INTO turns(session,scope,question,answer,context,created) VALUES (?,?,?,?,?,?)",
                       (str(session_id), scope, question, answer[:24000], json.dumps(context), time.time()))
            db.execute("DELETE FROM turns WHERE session=? AND id NOT IN "
                       "(SELECT id FROM turns WHERE session=? ORDER BY id DESC LIMIT 60)",
                       (str(session_id), str(session_id)))

    def delete(self, session_id):
        with self._db() as db:
            db.execute("DELETE FROM turns WHERE session=?", (str(session_id),))

sessions = SessionStore()
