"""Local private storage stub. Bytes live on disk under EVIDENCE_STORAGE_DIR, never in the database.

References are opaque (`ev-<32 hex>`); the reference format is validated before any path is built.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from app.adapters.evidence_storage import StoredObject

REFERENCE_PATTERN = re.compile(r"^ev-[0-9a-f]{32}$")


class LocalEvidenceStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _paths(self, reference: str) -> tuple[Path, Path] | None:
        if not REFERENCE_PATTERN.match(reference):
            return None
        return self.root / f"{reference}.bin", self.root / f"{reference}.json"

    def put(self, data: bytes, media_type: str, owner_id: int, sha256: str) -> StoredObject:
        self.root.mkdir(parents=True, exist_ok=True)
        reference = f"ev-{uuid.uuid4().hex}"
        paths = self._paths(reference)
        assert paths is not None
        blob, meta = paths
        blob.write_bytes(data)
        obj = StoredObject(reference, owner_id, media_type, len(data), sha256)
        meta.write_text(json.dumps({"owner_id": owner_id, "media_type": media_type, "size_bytes": len(data), "sha256": sha256}))
        return obj

    def head(self, reference: str) -> StoredObject | None:
        paths = self._paths(reference)
        if paths is None or not paths[1].is_file():
            return None
        raw = json.loads(paths[1].read_text())
        return StoredObject(reference, int(raw["owner_id"]), str(raw["media_type"]), int(raw["size_bytes"]), str(raw["sha256"]))

    def read(self, reference: str) -> bytes | None:
        paths = self._paths(reference)
        if paths is None or not paths[0].is_file():
            return None
        return paths[0].read_bytes()
