from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TicketTypeDetection(BaseModel):
    """LLM output for incident vs request routing."""

    model_config = ConfigDict(populate_by_name=True)

    ticket_type: Literal["incident", "request"] = Field(
        ...,
        description="Ticket type: incident or request",
    )
    justification: str = Field(..., description="Classification justification")


class TicketClassification(BaseModel):
    """LLM output for category assignment."""

    model_config = ConfigDict(populate_by_name=True)

    category: str = Field(
        ...,
        description="Exact class name",
    )
    justification: str = Field(..., description="Classification justification")
