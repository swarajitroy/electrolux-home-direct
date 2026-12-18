from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.schemas.policy import EvaluationRequest, PolicyDecisionResponse
from app.services.policy_evaluation_service import PolicyEvaluationService

router = APIRouter(prefix="/damage-cases", tags=["policy"])
_actors = require_roles("customer", "care", "admin")


@router.post("/{case_id}/evaluations", response_model=PolicyDecisionResponse, status_code=201)
def evaluate_case(
    case_id: uuid.UUID,
    body: EvaluationRequest,
    user: User = Depends(_actors),
    db: Session = Depends(get_db),
    correlation_id: str = Depends(get_correlation_id),
) -> PolicyDecisionResponse:
    return PolicyEvaluationService(db).evaluate(case_id, body.channel, user, correlation_id)
