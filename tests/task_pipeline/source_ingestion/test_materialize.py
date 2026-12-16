import json
import shutil
import subprocess
from pathlib import Path

from harbor.models.trial.config import TaskConfig

from arsenal.task_pipeline.domain import SourceConfig
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter


FIXTURE = Path("tests/fixtures/harbor/hello-world")


class FixtureRuntime:
    def list_task_configs(self, source):
        return [TaskConfig(path=FIXTURE)]


def test_materialize_fixture_is_reproducible(tmp_path: Path) -> None:
    config = SourceConfig.model_validate(
        {
            "sources": [
                {
                    "provider": "harbor",
                    "dataset": "terminal-bench",
                    "revision": "2.1.0",
                    "use_policy": "evaluation",
                }
            ]
        }
    )
    adapter = HarborHubAdapter(config, FixtureRuntime())
    candidate = next(adapter.enumerate_candidates())

    first = adapter.materialize(candidate, tmp_path / "one")
    second = adapter.materialize(candidate, tmp_path / "two")

    first_manifest = json.loads(
        (first.parent / f"{first.name}.source-manifest.json").read_text()
    )
    second_manifest = json.loads(
        (second.parent / f"{second.name}.source-manifest.json").read_text()
    )
    assert first_manifest == second_manifest
    assert first_manifest == {
        "dataset": "terminal-bench",
        "provider": "harbor",
        "revision": "2.1.0",
        "source_sha256": first_manifest["source_sha256"],
        "task_id": "hello-world",
        "use_policy": "evaluation",
    }
    assert sorted(
        (path.relative_to(first), path.read_bytes())
        for path in first.rglob("*")
        if path.is_file()
    ) == sorted(
        (path.relative_to(second), path.read_bytes())
        for path in second.rglob("*")
        if path.is_file()
    )


def test_materialize_pinned_git_task_uses_harbor_download(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    shutil.copytree(FIXTURE, repo / "demo")

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

    git("init", "--quiet")
    git("add", "demo")
    git("-c", "user.name=Arsenal", "-c", "user.email=smoke@example.test", "commit", "--quiet", "-m", "Task")
    revision = git("rev-parse", "HEAD")

    class GitDataset(HarborRuntime):
        def list_task_configs(self, source):
            return [TaskConfig(path=Path("demo"), git_url=repo.as_uri(), git_commit_id=revision,
                               download_dir=tmp_path / "downloads")]

    config = SourceConfig.model_validate({
        "sources": [{"provider": "harbor", "dataset": "smoke", "revision": revision,
                     "use_policy": "evaluation"}],
    })
    adapter = HarborHubAdapter(config, GitDataset())
    candidate = next(adapter.enumerate_candidates())
    staged = adapter.materialize(candidate, tmp_path / "staged")
    assert (staged / "instruction.md").read_text() == (FIXTURE / "instruction.md").read_text()
