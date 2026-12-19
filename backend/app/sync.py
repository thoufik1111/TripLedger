"""Background polling: reads Google Sheets every N seconds, recalculates only when data changed,
and keeps the last good snapshot if a fetch fails."""
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from . import sheets, analytics
from .config import settings


def _now():
    return datetime.now(timezone.utc).isoformat()


class SyncManager:
    def __init__(self):
        self.snapshot = None
        self.fingerprint = None
        self.version = 0
        self.connected = False
        self.error = None
        self.last_success = None
        self.last_attempt = None
        self._lock = asyncio.Lock()
        self._task = None

    def _fetch(self):
        trips_raw = sheets.read_sheet("Trips", sheets.TRIP_COLS)
        exp_raw = sheets.read_sheet("Expenses", sheets.EXP_COLS)
        trips, expenses, errors = analytics.validate(trips_raw, exp_raw)
        return analytics.compute(trips, expenses, errors)

    async def sync_once(self):
        async with self._lock:
            self.last_attempt = _now()
            try:
                payload = await asyncio.to_thread(self._fetch)
            except Exception as exc:  # keep last good snapshot
                self.connected = False
                self.error = f"{type(exc).__name__}: {exc}"
                return False
            self.connected, self.error, self.last_success = True, None, _now()
            fp = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
            if fp != self.fingerprint:  # only recalculate-and-notify on real change
                self.fingerprint = fp
                self.snapshot = payload
                self.version += 1
            return True

    async def _loop(self):
        while True:
            await self.sync_once()
            await asyncio.sleep(settings.sync_interval)

    def start(self):
        self._task = asyncio.create_task(self._loop())

    def stop(self):
        if self._task:
            self._task.cancel()

    def public_state(self):
        base = self.snapshot or {"kpis": {}, "trips": [], "expenses": [], "categories": [],
                                 "monthly": [], "insights": [], "validation_errors": []}
        return {**base, "version": self.version, "connected": self.connected, "error": self.error,
                "last_success": self.last_success, "last_attempt": self.last_attempt,
                "sync_interval": settings.sync_interval}


manager = SyncManager()
