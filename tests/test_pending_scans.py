from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


KIOSK_DIR = Path(__file__).resolve().parents[1] / "Arsenal-desrilize-qr"
sys.path.insert(0, str(KIOSK_DIR))
from pending_scans import PendingScans


class PendingScanTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "pending-scans.sqlite3"
        self.pending = PendingScans(self.path)
        self.key = ("http://localhost:8000", 11, "test/item")

    def test_pending_id_survives_abrupt_exit_and_completion_allows_new_scan(self):
        script = (
            "import os, sys; from pending_scans import PendingScans; "
            "print(PendingScans(sys.argv[1]).get_or_create(sys.argv[2], int(sys.argv[3]), "
            "sys.argv[4], checkout_hours=12).scan_id, flush=True); os._exit(86)"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(self.path), self.key[0], str(self.key[1]), self.key[2]],
            env={**os.environ, "PYTHONPATH": str(KIOSK_DIR)},
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 86, result.stderr)
        scan_id = result.stdout.strip()
        original = self.pending.get_or_create(*self.key)
        self.assertEqual(original.scan_id, scan_id)
        self.assertEqual(original.checkout_hours, 12)
        self.pending.complete(*self.key, scan_id)
        next_scan = self.pending.get_or_create(*self.key)
        self.assertNotEqual(next_scan.scan_id, scan_id)
        self.assertIsNone(next_scan.checkout_hours)

    def test_old_confirmation_does_not_clear_a_new_scan(self):
        original = self.pending.get_or_create(*self.key)
        self.pending.complete(*self.key, original.scan_id)
        new = self.pending.get_or_create(*self.key)
        self.pending.complete(*self.key, original.scan_id)
        self.assertEqual(self.pending.get_or_create(*self.key), new)

    def test_concurrent_clients_reuse_the_same_pending_id(self):
        def get_scan_id(_):
            return PendingScans(self.path).get_or_create(*self.key)

        with ThreadPoolExecutor(max_workers=6) as clients:
            self.assertEqual(len(set(clients.map(get_scan_id, range(12)))), 1)

    def test_older_journal_keeps_its_retry_id_when_adding_a_duration(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE pending_scans (
                    api_url TEXT NOT NULL, user_id INTEGER NOT NULL, serial_number TEXT NOT NULL,
                    scan_id TEXT NOT NULL, PRIMARY KEY (api_url, user_id, serial_number)
                )
            """)
            db.execute("INSERT INTO pending_scans VALUES (?, ?, ?, ?)", (*self.key, "original-id"))
        self.assertEqual(self.pending.get_or_create(*self.key), ("original-id", None))
        self.assertEqual(self.pending.get_or_create(*self.key, checkout_hours=6), ("original-id", 6))
        self.assertEqual(self.pending.get_or_create(*self.key, checkout_hours=12), ("original-id", 6))

    def test_retry_ids_are_scoped_to_backend_user_and_item(self):
        original = self.pending.get_or_create(*self.key)
        for key in (
            ("http://localhost:8001", self.key[1], self.key[2]),
            (self.key[0], 12, self.key[2]),
            (self.key[0], self.key[1], "other/item"),
        ):
            with self.subTest(key=key):
                self.assertNotEqual(self.pending.get_or_create(*key), original)
