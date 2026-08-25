from __future__ import annotations

import os
from pathlib import Path
from typing import BinaryIO


class DatabaseMaintenanceLock:
    """Non-blocking cross-process lock for sync and index maintenance."""

    def __init__(self, database: Path) -> None:
        self.path = Path(f"{database}.sync.lock")
        self.handle: BinaryIO | None = None

    def __enter__(self) -> "DatabaseMaintenanceLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+b")
        os.chmod(self.path, 0o600)
        # Reading the locked byte raises PermissionError on Windows. File metadata
        # remains readable, so use its size to initialize the byte without touching
        # a region another process may already hold.
        if os.fstat(self.handle.fileno()).st_size == 0:
            self.handle.write(b"0")
            self.handle.flush()
        self.handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.handle.close()
            self.handle = None
            raise RuntimeError("database maintenance is already running") from exc
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if self.handle is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                self.handle.seek(0)
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None
