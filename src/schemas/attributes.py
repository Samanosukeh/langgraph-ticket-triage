import json
import re
from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field, field_validator


class TicketMetadata(BaseModel):
    original_ticket: str = Field(..., description="Original ticket full text")
    source_channel: str = Field(default="", description="Source channel when available")
    reported_impact: str = Field(default="", description="Impact text from ticket")
    reported_urgency: str = Field(default="", description="Urgency text from ticket")
    affected_users: int = Field(default=0, description="Estimated number of affected users")
    business_context: str = Field(default="", description="Relevant business context")
    evidence: List[str] = Field(default_factory=list, description="Evidence list")
    notes: Dict[str, Any] = Field(
        default_factory=dict, description="Additional normalized details"
    )

    @field_validator(
        "source_channel",
        "reported_impact",
        "reported_urgency",
        "business_context",
        mode="before",
    )
    @classmethod
    def _normalize_text_fields(cls, value: Any) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        if value is None:
            return ""
        return str(value)

    @field_validator("original_ticket", mode="before")
    @classmethod
    def _normalize_original_ticket(cls, value: Any) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        if value is None:
            return ""
        return str(value)

    @field_validator("affected_users", mode="before")
    @classmethod
    def _normalize_affected_users(cls, value: Any) -> int:
        if isinstance(value, int):
            return value
        if isinstance(value, list):
            return len(value)
        if isinstance(value, str):
            match = re.search(r"\d+", value)
            if match:
                return int(match.group(0))
            return 0
        if value is None:
            return 0
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    @field_validator("notes", mode="before")
    @classmethod
    def _normalize_notes(cls, value: Any) -> Dict[str, Any]:
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            return {"summary": value}
        if isinstance(value, list):
            return {"tickets": value}
        if value is None:
            return {}
        return {"raw": str(value)}

    @field_validator("evidence", mode="before")
    @classmethod
    def _normalize_evidence(cls, value: Any) -> List[str]:
        if isinstance(value, list):
            return [str(entry) for entry in value]
        if isinstance(value, str):
            return [value]
        if value is None:
            return []
        return [str(value)]


class TicketAttributes(BaseModel):
    summary: str = Field(..., description="Normalized short ticket summary")
    request_type: Literal["incident", "request"] = Field(
        ..., description="Ticket type"
    )
    category: str = Field(..., description="Ticket category")
    impact: Literal["low", "medium", "high"] = Field(..., description="Impact level")
    urgency: Literal["low", "medium", "high"] = Field(..., description="Urgency level")
    priority: Literal["P1", "P2", "P3", "P4"] = Field(..., description="SLA priority")
    assigned_queue: str = Field(..., description="Suggested queue for routing")
    suggested_actions: List[str] = Field(
        default_factory=list, description="Recommended next actions"
    )
    required_info_missing: List[str] = Field(
        default_factory=list, description="Missing info list"
    )
    confidence_score: float = Field(
        default=0.0, description="Confidence from 0 to 1"
    )
    description: str = Field(..., description="Optimized normalized description")
    metadata: TicketMetadata = Field(..., description="Complete metadata for operations")
