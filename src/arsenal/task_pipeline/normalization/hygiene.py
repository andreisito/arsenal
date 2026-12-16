import re
from pathlib import Path, PurePosixPath


class HygieneError(ValueError):
    def __init__(self, path: str, rule: str):
        self.path = path
        self.rule = rule
        super().__init__(f"task hygiene rejected path {path!r} ({rule})")


def validate_task(root: Path, task_id: str, leak_patterns: dict[str, str]) -> None:
    _validate_relative_path(task_id, "task-id")
    if root.is_symlink() or not root.is_dir():
        raise HygieneError(".", "task-root")

    root = root.resolve()
    patterns = {name: re.compile(pattern.encode()) for name, pattern in leak_patterns.items()}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            _validate_link(root, path, relative)
        elif path.is_file():
            contents = path.read_bytes()
            for name, pattern in patterns.items():
                if pattern.search(contents):
                    raise HygieneError(relative, name)


def _validate_relative_path(value: str, rule: str) -> None:
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts:
        raise HygieneError(value or ".", rule)


def _validate_link(root: Path, path: Path, relative: str) -> None:
    target = Path(path.readlink())
    if target.is_absolute():
        raise HygieneError(relative, "unsafe-link")
    resolved = path.parent.joinpath(target).resolve(strict=False)
    if not resolved.is_relative_to(root) or not resolved.exists():
        raise HygieneError(relative, "unsafe-link")
    if resolved.is_dir() and (resolved == root or path.is_relative_to(resolved)):
        raise HygieneError(relative, "unsafe-link")


__all__ = ["HygieneError", "validate_task"]
