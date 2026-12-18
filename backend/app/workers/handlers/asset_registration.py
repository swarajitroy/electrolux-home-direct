"""FR-010 worker handler: asset_registration work item registers the pending asset."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.platform import WorkItem
from app.workers import registry


def on_asset_registration(db: Session, item: WorkItem) -> None:
    from app.routers.dispatch import get_asset_registration_adapter
    from app.services.asset_service import AssetService

    asset_id = uuid.UUID(str(item.payload_json["asset_id"]))
    AssetService(db, get_asset_registration_adapter()).register(asset_id, f"work-{item.id}")
    db.commit()


def register() -> None:
    registry.register_work_handler("asset_registration", on_asset_registration)
