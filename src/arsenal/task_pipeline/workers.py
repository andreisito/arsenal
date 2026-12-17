from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import TypeVar

from arsenal.task_pipeline.telemetry import PipelineTelemetry

T = TypeVar("T")


async def drain(
    items: Iterable[T], worker_count: int, handler: Callable[[T], Awaitable[None]],
    *, telemetry: PipelineTelemetry | None = None, stage: str = "worker",
) -> None:
    if worker_count < 1:
        raise ValueError("worker_count must be positive")
    semaphore = asyncio.Semaphore(worker_count)

    async def run(item: T) -> None:
        async with semaphore:
            if telemetry is None:
                await handler(item)
            else:
                with telemetry.stage(stage):
                    await handler(item)

    try:
        await asyncio.gather(*(run(item) for item in items))
    finally:
        if telemetry is not None:
            telemetry.force_flush()


class BoundedWorkerPool:
    def __init__(self, worker_count: int = 4, telemetry: PipelineTelemetry | None = None):
        if worker_count < 1:
            raise ValueError("worker_count must be positive")
        self.worker_count = worker_count
        self.telemetry = telemetry

    async def run(self, items: Iterable[T], handler: Callable[[T], Awaitable[None]]) -> None:
        await drain(items, self.worker_count, handler, telemetry=self.telemetry)


__all__ = ["BoundedWorkerPool", "drain"]
