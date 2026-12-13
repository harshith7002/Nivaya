import sqlite3
from datetime import datetime, timezone

import config


def _connect(path=None):
    conn = sqlite3.connect(path or config.DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS waitlist ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " email TEXT NOT NULL UNIQUE,"
        " created_at TEXT NOT NULL)"
    )
    return conn


def add_waitlist(email, path=None):
    """Returns True if added, False if the email was already on the list."""
    conn = _connect(path)
    try:
        with conn:
            conn.execute(
                "INSERT INTO waitlist (email, created_at) VALUES (?, ?)",
                (email, datetime.now(timezone.utc).isoformat()),
            )
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()
