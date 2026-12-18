"""FR-016 policy evaluation request/response. Informational only: no remedy, scheduling or confirmation fields."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["web", "care"]


class PolicyDecisionResponse(BaseModel):
    decision_id: uuid.UUID
    case_id: uuid.UUID
    case_reference: str
    case_status: str
    rule_id: str
    rule_version: str
    rule_version_id: uuid.UUID
    input_hash: str
    outcome: Literal["remedy_eligible", "ineligible"]
    fee_minor: int
    currency: str
    explanation: str
    channel: Literal["web", "care"]
    decided_at: datetime
    execution_available: Literal[False] = False
