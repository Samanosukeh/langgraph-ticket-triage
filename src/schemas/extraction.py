from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ExtractedTicketsList(BaseModel):
    """Structured output for single-pass ticket list extraction."""

    model_config = ConfigDict(populate_by_name=True)

    tickets: List[str] = Field(
        ...,
        description="List of complete ticket descriptions found in document",
    )


class ExtractedTicketsBatch(BaseModel):
    """Structured output for iterative batch ticket extraction."""

    model_config = ConfigDict(populate_by_name=True)

    tickets: List[str] = Field(
        ...,
        description="List of complete ticket descriptions found in this iteration (max 10)",
    )
    has_more: bool = Field(
        ...,
        description="True if there are more tickets in the document to extract, False if all have been extracted",
    )
    total_estimated: Optional[int] = Field(
        None, description="Estimated total number of tickets in the document"
    )
    observation: Optional[str] = Field(
        None, description="Observations about the extraction"
    )
