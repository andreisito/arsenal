from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class OwnershipError(RuntimeError):
    pass


@contextmanager
def own_job(job_directory: Path, run_id: str) -> Iterator[None]:
    """Hold an exclusive lock for the complete lifetime of a Harbor operation."""
    job_directory.mkdir(parents=True, exist_ok=True)
    lock_path = job_directory / ".arsenal-owner.json"
    payload = json.dumps({"pid": os.getpid(), "run_id": run_id}) + "\n"
    with lock_path.open("a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise OwnershipError(f"another process owns {job_directory}") from error
        # Keep the inode stable so contenders always lock the same file.
        lock.truncate(0)
        lock.write(payload)
        lock.flush()
        yield


__all__ = ["OwnershipError", "own_job"]
