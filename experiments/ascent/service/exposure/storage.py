import json
import os
import sqlite3


class Storage:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.path = os.path.join(data_dir, "exposure.sqlite3")
        self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=60.0,
                                    isolation_level=None)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA busy_timeout=60000")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS log ("
            "seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT NOT NULL)"
        )

    @staticmethod
    def _encode(event):
        return json.dumps(event, ensure_ascii=True, separators=(",", ":"))

    def load_events(self):
        rows = self.conn.execute("SELECT event FROM log ORDER BY seq").fetchall()
        return [json.loads(row[0]) for row in rows]

    def append(self, event):
        encoded = self._encode(event)
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute("INSERT INTO log(event) VALUES (?)", (encoded,))
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def replace(self, event):
        encoded = self._encode(event)
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute("DELETE FROM log")
            self.conn.execute("INSERT INTO log(event) VALUES (?)", (encoded,))
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
