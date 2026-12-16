import hashlib
import stat
from pathlib import Path


def tree_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    for file_path in sorted(file for file in path.rglob("*") if file.is_file()):
        relative_path = file_path.relative_to(path).as_posix()
        executable_mode = stat.S_IMODE(file_path.stat().st_mode) & 0o111
        digest.update(relative_path.encode())
        digest.update(b"\0")
        digest.update(f"{executable_mode:04o}".encode())
        digest.update(b"\0")
        digest.update(file_path.read_bytes())
    return digest.hexdigest()


__all__ = ["tree_sha256"]
