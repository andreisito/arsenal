from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import TypeVar

T = TypeVar("T")


async def drain(items: Iterable[T], worker_count: int, handler: Callable[[T], Awaitable[None]]) -> None:
    """Run pending items with at most ``worker_count`` handlers at once."""
    if worker_count < 1:
        raise ValueError("worker_count must be positive")
    semaphore = asyncio.Semaphore(worker_count)

    async def run(item: T) -> None:
        async with semaphore:
            await handler(item)

    await asyncio.gather(*(run(item) for item in items))


class BoundedWorkerPool:
    def __init__(self, worker_count: int = 4):
        if worker_count < 1:
            raise ValueError("worker_count must be positive")
        self.worker_count = worker_count

    async def run(self, items: Iterable[T], handler: Callable[[T], Awaitable[None]]) -> None:
        await drain(items, self.worker_count, handler)


__all__ = ["BoundedWorkerPool", "drain"]
