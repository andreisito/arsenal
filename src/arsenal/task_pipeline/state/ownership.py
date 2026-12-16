from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class OwnershipError(RuntimeError):
    pass


def _owner_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@contextmanager
def own_job(job_directory: Path, run_id: str) -> Iterator[None]:
    """Hold an exclusive lock for the complete lifetime of a Harbor operation."""
    job_directory.mkdir(parents=True, exist_ok=True)
    lock_path = job_directory / ".arsenal-owner.json"
    payload = json.dumps({"pid": os.getpid(), "run_id": run_id}) + "\n"
    try:
        try:
            descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                owner = json.loads(lock_path.read_text())
                pid = int(owner["pid"])
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
                raise OwnershipError(f"job lock exists and is unreadable: {lock_path}") from error
            if _owner_alive(pid):
                raise OwnershipError(f"job is owned by live process {pid}")
            lock_path.unlink()
            descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(descriptor, "w") as lock:
            lock.write(payload)
            lock.flush()
            os.fsync(lock.fileno())
        yield
    finally:
        try:
            current = json.loads(lock_path.read_text())
            if current.get("pid") == os.getpid() and current.get("run_id") == run_id:
                lock_path.unlink()
        except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError):
            pass


__all__ = ["OwnershipError", "own_job"]
