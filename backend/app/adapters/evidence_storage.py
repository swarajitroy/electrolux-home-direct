"""EvidenceStorageAdapter contract: private object storage addressed only by opaque references."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class StoredObject:
    reference: str
    owner_id: int
    media_type: str
    size_bytes: int
    sha256: str


class EvidenceStorageAdapter(Protocol):
    def put(self, data: bytes, media_type: str, owner_id: int, sha256: str) -> StoredObject: ...

    def head(self, reference: str) -> StoredObject | None: ...

    def read(self, reference: str) -> bytes | None: ...
