from __future__ import annotations

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.orm import Session

from app.adapters.evidence_storage import EvidenceStorageAdapter
from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.config import get_settings
from app.core.deps import get_correlation_id, get_current_user
from app.core.errors import BadRequestError
from app.database import get_db
from app.models.user import User
from app.schemas.evidence import EvidenceUploadResponse, EvidenceUrlResponse
from app.services.evidence_service import EvidenceService

router = APIRouter(prefix="/evidence", tags=["evidence"])


def get_evidence_storage() -> EvidenceStorageAdapter:
    return LocalEvidenceStorage(get_settings().EVIDENCE_STORAGE_DIR)


@router.post("/uploads", response_model=EvidenceUploadResponse, status_code=201)
def upload_evidence(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
    correlation_id: str = Depends(get_correlation_id),
) -> EvidenceUploadResponse:
    limit = get_settings().EVIDENCE_MAX_BYTES
    data = file.file.read(limit + 1)  # never buffer more than one byte past the limit
    if len(data) > limit:
        raise BadRequestError("BAD_REQUEST", "File is too large")
    result = EvidenceService(db, storage).upload(data, file.content_type or "", user, correlation_id)
    db.commit()
    return result


@router.get("/{reference}/url", response_model=EvidenceUrlResponse)
def evidence_url(
    reference: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
    correlation_id: str = Depends(get_correlation_id),
) -> EvidenceUrlResponse:
    result = EvidenceService(db, storage).signed_url(reference, user, "/api/v1/evidence", correlation_id)
    db.commit()
    return result


@router.get("/{reference}/content")
def evidence_content(
    reference: str,
    expires: int,
    signature: str,
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
) -> Response:
    """Target of the signed URL: authorised by the short-lived signature, never public."""
    data, media_type = EvidenceService(db, storage).read_signed(reference, expires, signature)
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "private, no-store"})
