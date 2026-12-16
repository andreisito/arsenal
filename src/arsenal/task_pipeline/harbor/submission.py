import hashlib
import json
from pathlib import Path
from uuid import UUID

from harbor.job import Job
from harbor.models.job.config import JobConfig
from harbor.models.job.result import JobResult

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.job_config import EXPORT_VERSION
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256
from arsenal.task_pipeline.state.ownership import own_job


async def submit_export(config_path: Path, catalog: Catalog, jobs_dir: Path, run_id: UUID) -> JobResult:
    """Recheck an export's eligibility, then let Harbor execute its native job."""
    config_json = config_path.read_bytes()
    config = JobConfig.model_validate_json(config_json)
    provenance = json.loads(config_path.with_name("provenance.json").read_text())
    if (
        not isinstance(provenance, dict)
        or provenance.get("arsenal_config_version") != EXPORT_VERSION
        or provenance.get("config_sha256") != hashlib.sha256(config_json).hexdigest()
    ):
        raise ValueError("config and provenance must come from the same Arsenal export")

    hashes = provenance.get("published_hashes")
    tasks = provenance.get("tasks")
    if (
        not isinstance(hashes, list) or not hashes or not all(isinstance(digest, str) for digest in hashes)
        or not isinstance(tasks, list) or len(tasks) != len(hashes) or len(config.tasks) != len(hashes)
        or config.datasets or config.source_jobs
    ):
        raise ValueError("export must name every selected catalog task")
    generation, entries = catalog.select_snapshot(hashes)
    eligible = [
        {"task_id": entry["task_id"], "bundle_hash": entry["bundle_hash"],
         "source": {key: entry[key] for key in ("provider", "dataset", "revision")}}
        for entry in entries
    ]
    verified = set()
    for task, selection, digest in zip(config.tasks, tasks, hashes, strict=True):
        if selection not in eligible or selection["bundle_hash"] != digest:
            raise ValueError(f"ineligible or unknown bundle hash: {digest}")
        if task.path is None or not task.path.is_absolute() or task.is_git_task():
            raise ValueError("export tasks must use absolute local bundle paths")
        if (task.path, digest) not in verified:
            if tree_sha256(task.path) != digest:
                raise ValueError(f"bundle bytes do not match {digest}")
            verified.add((task.path, digest))

    config.jobs_dir = jobs_dir.resolve()
    config.job_name = str(run_id)
    job_dir = config.jobs_dir / config.job_name
    with own_job(job_dir, config.job_name):
        run_provenance = job_dir / "provenance.json"
        if run_provenance.exists() or (job_dir / "config.json").exists():
            raise ValueError(f"Harbor run already exists at {job_dir}")
        provenance["submission_catalog_generation"] = generation
        run_provenance.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
        try:
            job = await Job.create(config)
            return await job.run()
        except Exception as error:
            (job_dir / "arsenal-error.json").write_text(json.dumps({"error": type(error).__name__}) + "\n")
            raise
