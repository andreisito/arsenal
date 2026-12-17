from __future__ import annotations

import hashlib
import json
import os
import platform
import statistics
import time
from pathlib import Path


def run_warm_benchmark(root: Path, *, workers: int = 1, warm_cache: bool = True) -> dict:
    """Measure catalog hashing for already-materialized task directories."""
    tasks = sorted(path for path in root.iterdir() if path.is_dir())
    samples: list[float] = []
    started = time.perf_counter()
    for task in tasks:
        sample_started = time.perf_counter()
        digest = hashlib.sha256()
        for file in sorted(path for path in task.rglob("*") if path.is_file()):
            digest.update(file.relative_to(task).as_posix().encode())
            digest.update(file.read_bytes())
        digest.hexdigest()
        samples.append(time.perf_counter() - sample_started)
    elapsed = time.perf_counter() - started
    ordered = sorted(samples)
    percentile = lambda value: ordered[min(len(ordered) - 1, int(len(ordered) * value))] if ordered else None
    return {
        "tasks": len(tasks), "workers": workers, "warm_cache": warm_cache,
        "elapsed_seconds": elapsed, "throughput_tasks_per_second": len(tasks) / elapsed if elapsed else 0,
        "p50_seconds": statistics.median(samples) if samples else None,
        "p95_seconds": percentile(0.95), "host": platform.platform(),
        "cpu": platform.processor() or platform.machine(), "memory_bytes": _memory_bytes(),
        "python": platform.python_version(), "mode": "warm-catalog-only",
    }


def _memory_bytes() -> int | None:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError):
        return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(run_warm_benchmark(args.root, workers=args.workers), indent=2))
