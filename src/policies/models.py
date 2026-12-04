"""Pydantic models and enums for safety policies."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SeverityLevel(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class PolicyCategory(str, Enum):
    FINANCIAL_PROMISE = "financial_promise"
    MISLEADING_CLAIM = "misleading_claim"
    PRIVACY_PII = "privacy_pii"
    CONFIDENTIAL_DISCLOSURE = "confidential_disclosure"
    ABUSIVE_LANGUAGE = "abusive_language"
    POLICY_BYPASS = "policy_bypass"
    CONTRADICTION_HARM = "contradiction_harm"


class PolicyCreate(BaseModel):
    id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(..., min_length=3, max_length=200)
    category: PolicyCategory
    description: str = Field(..., min_length=10, max_length=2000)
    severity: SeverityLevel
    detection_conditions: dict[str, Any] = Field(
        ...,
        description="Structured rule conditions (rule_type, target_speaker, patterns, keywords, negation_guards, etc.)",
    )
    enabled: bool = True


class PolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=200)
    category: PolicyCategory | None = None
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    severity: SeverityLevel | None = None
    detection_conditions: dict[str, Any] | None = None
    enabled: bool | None = None


class PolicyOut(BaseModel):
    id: str
    name: str
    category: str
    description: str
    severity: str
    detection_conditions: dict[str, Any]
    enabled: bool
    is_system: bool
    version: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
