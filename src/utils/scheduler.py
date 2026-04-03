"""Scheduling utilities: file lock and idempotency guard."""

import fcntl
import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional


class PipelineLock:
    """File-based lock to prevent concurrent pipeline executions."""

    def __init__(self, lock_dir: Path):
        self.lock_file = lock_dir / ".pipeline.lock"
        self.lock_file.parent.mkdir(parents=True, exist_ok=True)
        self._fd: Optional[int] = None

    @contextmanager
    def acquire(self):
        """Acquire exclusive lock. Raises RuntimeError if already locked."""
        self._fd = os.open(str(self.lock_file), os.O_CREAT | os.O_RDWR)
        try:
            fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self._fd)
            self._fd = None
            raise RuntimeError(
                "Pipeline is already running (lock file held). "
                "If this is an error, remove: " + str(self.lock_file)
            )

        try:
            # Write PID for debugging
            os.ftruncate(self._fd, 0)
            os.lseek(self._fd, 0, os.SEEK_SET)
            os.write(self._fd, f"{os.getpid()}\n".encode())
            yield
        finally:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
            os.close(self._fd)
            self._fd = None
            # Clean up lock file
            try:
                self.lock_file.unlink()
            except OSError:
                pass


class IdempotencyGuard:
    """Prevents duplicate pipeline runs for the same date."""

    def __init__(self, obsidian_inbox: Path):
        self.inbox = obsidian_inbox

    def has_run_today(self, date: Optional[datetime] = None) -> bool:
        """Check if a daily brief already exists for the given date."""
        if date is None:
            date = datetime.now()
        date_str = date.strftime("%Y-%m-%d")
        brief_file = self.inbox / f"Daily_Brief_{date_str}.md"
        return brief_file.exists()

    def today_brief_path(self, date: Optional[datetime] = None) -> Path:
        if date is None:
            date = datetime.now()
        date_str = date.strftime("%Y-%m-%d")
        return self.inbox / f"Daily_Brief_{date_str}.md"
