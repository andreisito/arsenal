from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.domain import SourceRef
from arsenal.task_pipeline.storage.content_store import ContentStore


class Publisher:
    def __init__(self, catalog: Catalog, store: ContentStore, export_path: Path | None = None):
        self.catalog = catalog
        self.store = store
        self.export_path = export_path or catalog.path.with_name("catalog.json")

    def publish(
        self,
        source: SourceRef | dict[str, Any],
        tree: Path,
        manifest: dict[str, Any],
        *,
        profile_family: str,
        profile_version: str,
        evidence: list[dict[str, Any]],
        certification_status: str = "CERTIFIED",
        allowed_uses: list[str] | None = None,
        checks: list[object] = (),
    ) -> Path:
        """Install the complete object before making its catalog row visible."""
        object_path = self.store.put_tree(tree, manifest)
        source_data = source.model_dump() if isinstance(source, SourceRef) else source
        with self.catalog.connection() as connection:
            before = connection.execute(
                "SELECT 1 FROM catalog_entry WHERE bundle_hash = ? AND provider = ? AND dataset = ? AND revision = ? AND task_id = ?",
                (manifest["tree_sha256"], source_data["provider"], source_data["dataset"], source_data["revision"], source_data["task_id"]),
            ).fetchone()
            self.catalog.record_certified(
                source_data, manifest["tree_sha256"], manifest["source_sha256"],
                profile_family, profile_version, evidence, object_path,
                allowed_uses=allowed_uses, certification_status=certification_status,
                checks=checks, connection=connection,
            )
            if before is None:
                generation = connection.execute(
                    "SELECT COALESCE(MAX(generation), 0) + 1 FROM catalog_generation"
                ).fetchone()[0]
                connection.execute("INSERT INTO catalog_generation(generation) VALUES (?)", (generation,))
            connection.commit()
        self.export()
        return object_path

    def export(self) -> Path:
        payload = {"generation": self.generation(), "entries": self.catalog.entries(include_quarantined=True)}
        self.export_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{self.export_path.name}.", dir=self.export_path.parent)
        try:
            with os.fdopen(fd, "w") as output:
                json.dump(payload, output, indent=2, sort_keys=True)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.export_path)
        except BaseException:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise
        return self.export_path

    def generation(self) -> int:
        with self.catalog.connection() as connection:
            return connection.execute("SELECT COALESCE(MAX(generation), 0) FROM catalog_generation").fetchone()[0]


def publish(publisher: Publisher, *args: Any, **kwargs: Any) -> Path:
    return publisher.publish(*args, **kwargs)


__all__ = ["Publisher", "publish"]
