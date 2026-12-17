"""Durable retry IDs for kiosk scans that have no definitive response yet."""

from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import sys
from typing import NamedTuple, Optional
import uuid


def default_scan_state_path():
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return base / "Arsenal" / "pending-scans.sqlite3"


class PendingScan(NamedTuple):
    scan_id: str
    checkout_hours: Optional[int]


class PendingScans:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def _transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA synchronous = EXTRA")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS pending_scans (
                    api_url TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    serial_number TEXT NOT NULL,
                    scan_id TEXT NOT NULL,
                    checkout_hours INTEGER CHECK (checkout_hours IN (6, 12)),
                    PRIMARY KEY (api_url, user_id, serial_number)
                )
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(pending_scans)")}
            if "checkout_hours" not in columns:
                db.execute("""
                    ALTER TABLE pending_scans
                    ADD COLUMN checkout_hours INTEGER CHECK (checkout_hours IN (6, 12))
                """)
            yield db

    def get_or_create(self, api_url, user_id, serial_number, *, checkout_hours=None):
        key = (api_url, user_id, serial_number)
        with self._transaction() as db:
            db.execute("""
                INSERT INTO pending_scans (api_url, user_id, serial_number, scan_id, checkout_hours)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (api_url, user_id, serial_number) DO UPDATE
                SET checkout_hours = excluded.checkout_hours
                WHERE pending_scans.checkout_hours IS NULL AND excluded.checkout_hours IS NOT NULL
            """, (*key, str(uuid.uuid4()), checkout_hours))
            pending = db.execute("""
                SELECT scan_id, checkout_hours FROM pending_scans
                WHERE api_url = ? AND user_id = ? AND serial_number = ?
            """, key).fetchone()
        return PendingScan(*pending)

    def complete(self, api_url, user_id, serial_number, scan_id):
        with self._transaction() as db:
            db.execute("""
                DELETE FROM pending_scans
                WHERE api_url = ? AND user_id = ? AND serial_number = ? AND scan_id = ?
            """, (api_url, user_id, serial_number, scan_id))
