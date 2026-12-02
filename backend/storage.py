"""Safe JSON history storage (thread-safe, atomic writes, survives a corrupted file)."""
import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path

log = logging.getLogger("mindfulscroll.storage")
MAX_RECORDS = 5000  # keep the file small; oldest entries are dropped first


class StorageError(Exception):
    pass


class HistoryStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _load(self) -> list:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
            records = data.get("records") if isinstance(data, dict) else None
            if not isinstance(records, list):
                raise ValueError("unexpected structure")
            return records
        except (ValueError, OSError) as err:
            # Keep a backup of the broken file instead of crashing or silently deleting it.
            backup = self.path.with_suffix(f".corrupt-{int(time.time())}.bak")
            try:
                os.replace(self.path, backup)
                log.warning("History file was unreadable (%s). Saved a copy as %s", err, backup.name)
            except OSError:
                log.warning("History file unreadable and could not be backed up: %s", err)
            return []

    def _write(self, records: list) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "records": records}, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)  # atomic: never leaves a half-written file
        except OSError as err:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise StorageError("Could not write the history file.") from err

    def read_all(self) -> list:
        with self._lock:
            return self._load()

    def add(self, record: dict) -> None:
        with self._lock:
            records = self._load()
            records.append(record)
            self._write(records[-MAX_RECORDS:])

    def is_writable(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            return os.access(self.path.parent, os.W_OK) and (not self.path.exists() or os.access(self.path, os.W_OK))
        except OSError:
            return False
