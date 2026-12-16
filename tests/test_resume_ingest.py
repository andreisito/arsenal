import asyncio
from pathlib import Path

from arsenal.task_pipeline.application.ingest import resume_pending
from arsenal.task_pipeline.state.sqlite import SQLiteState


def test_resume_skips_completed_work_and_drains_pending(tmp_path: Path) -> None:
    state = SQLiteState(tmp_path / "state.sqlite")
    state.initialize()
    state.register_task("task", provider="harbor", dataset="bench", revision="1",
                        source_task_id="hello", source_sha256="source")
    state.get_or_create_work("done", "task", stage="normalize", implementation_version="1")
    state.get_or_create_work("pending", "task", stage="publish", implementation_version="1")
    state.begin_attempt("done", "done-attempt")
    state.commit_stage("done", "done-attempt", {"object": "done"})
    seen: list[str] = []

    async def handler(work: object) -> dict:
        seen.append(work["id"])
        return {"object": work["id"]}

    asyncio.run(resume_pending(state, "run-1", handler, worker_count=1))
    assert seen == ["pending"]
    with state.connection() as connection:
        assert connection.execute("SELECT status FROM pipeline_run").fetchone()[0] == "COMPLETED"
        assert connection.execute("SELECT count(*) FROM stage_attempt WHERE work_item_id = 'done'").fetchone()[0] == 1
