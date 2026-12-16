"""One local dashboard per committed SQLite snapshot. Never cache live Kodi data."""
from datetime import date
import sqlite3
from threading import Lock
from typing import Callable


class DashboardCache:
    def __init__(self, database: str):
        self._database = database
        self._lock = Lock()
        self._observer: sqlite3.Connection | None = None
        self._key = None
        self._body: bytes | None = None

    def read(self, build: Callable[[], bytes]) -> bytes:
        # A burst of requests after a sync should pay for only one rebuild.
        with self._lock:
            if self._observer is None:
                # data_version is comparable only on the same connection. Never
                # borrow a writer from the pool or hold a read transaction open.
                self._observer = sqlite3.connect(self._database, check_same_thread=False, isolation_level=None)
            observer = self._observer

            def revision():
                # Release-year validation also depends on the current year.
                return observer.execute("PRAGMA data_version").fetchone()[0], date.today().year

            key = revision()
            if self._body is not None and key == self._key:
                return self._body
            body = build()
            # A writer may have committed between checking the version and
            # encoding the response. Never publish that result as a cache hit.
            if key == revision():
                self._key, self._body = key, body
            return body

    def close(self):
        with self._lock:
            if self._observer is not None:
                self._observer.close()
                self._observer = None
            self._key = self._body = None
