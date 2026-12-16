import asyncio

from arsenal.task_pipeline.workers import BoundedWorkerPool


def test_pool_limits_peak_concurrency() -> None:
    async def scenario() -> int:
        active = peak = 0

        async def handler(_: int) -> None:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0)
            active -= 1

        await BoundedWorkerPool(2).run(range(8), handler)
        return peak

    assert asyncio.run(scenario()) == 2
