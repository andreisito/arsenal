import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from arsenal.task_pipeline.application.ingest import ingest_task
from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.certification import RuntimeRunner, certify
from arsenal.task_pipeline.domain import CandidateRef
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.profiles import Profile
from arsenal.task_pipeline.publication import Publisher
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase, SQLiteState
from arsenal.task_pipeline.storage.content_store import ContentStore


def prepare_task(
    adapter: HarborHubAdapter, candidate: CandidateRef, workspace: Path, profile: Profile,
) -> Path:
    """Install and publish a certified task, retaining evidence for every attempt."""
    workspace = workspace.resolve()
    state = SQLiteState(workspace / "state.sqlite")
    state.initialize()
    run_id = uuid4().hex
    state.create_run(run_id, worker_count=1)
    state_status = "INTERRUPTED"
    try:
        store = ContentStore(workspace / "store")
        with TemporaryDirectory(dir=workspace) as temporary:
            staged = adapter.materialize(candidate, Path(temporary))
            source = json.loads(staged.with_name(f"{staged.name}.source-manifest.json").read_text())
            bundle = ingest_task(staged, store.root, candidate.task_id, adapter.config.leak_patterns)
        manifest = json.loads((bundle / "manifest.json").read_text())
        manifest["source_sha256"] = source["source_sha256"]
        digest = bundle.name
        task = state.register_task(
            run_id, provider=candidate.provider, dataset=candidate.dataset, revision=candidate.revision,
            source_task_id=candidate.task_id, source_sha256=manifest["source_sha256"], task_sha256=digest,
        )
        if task["source_sha256"] != manifest["source_sha256"]:
            raise ValueError("pinned source returned different task bytes")
        runtime = HarborRuntime(trials_dir=workspace / "certification-trials")
        with EvidenceDatabase(state.path) as database:
            result = certify(bundle / "tree", digest, profile, database, RuntimeRunner(runtime))
        if result.status != "CERTIFIED":
            state_status = "FAILED"
            failed = ", ".join(
                f"{item['check_id']}={item['status']}" for item in result.evidence if item["status"] != "PASS"
            )
            raise ValueError(f"certification failed for {digest} ({failed})")
        publisher = Publisher(Catalog(state.path), store)
        published = publisher.publish(
            candidate, bundle / "tree", manifest, profile_family=profile.family, profile_version=profile.version,
            evidence=result.evidence, checks=profile.checks, certification_status=result.status,
        )
        state_status = "COMPLETED"
        return published
    finally:
        state.complete_run(run_id, state_status)
