"""Persistent callback event reservation for deduplication across restarts/workers."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path


class PersistentEventStore:
    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS processed_events "
                "(event_id TEXT PRIMARY KEY, status TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=30)

    def reserve(self, event_id: str) -> bool:
        """Atomically reserve an event. Returns False if already reserved."""
        with self._lock:
            try:
                with self._connect() as conn:
                    conn.execute(
                        "INSERT INTO processed_events(event_id, status) VALUES (?, 'reserved')",
                        (event_id,),
                    )
                return True
            except sqlite3.IntegrityError:
                return False

    def release(self, event_id: str) -> None:
        """Release a reserved event after an unsuccessful/retryable operation."""
        with self._lock, self._connect() as conn:
            conn.execute(
                "DELETE FROM processed_events WHERE event_id = ? AND status = 'reserved'",
                (event_id,),
            )

    def complete(self, event_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE processed_events SET status = 'completed' WHERE event_id = ?",
                (event_id,),
            )

    def clear(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM processed_events")
