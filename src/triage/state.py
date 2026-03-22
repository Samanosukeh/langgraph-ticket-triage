import operator
from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict


class DocumentState(TypedDict):
    document_text: str
    document_id: int
    tickets_raw: List[str]
    tickets_processed: Annotated[List[Dict[str, Any]], operator.add]
    document_metadata: Dict[str, Any]
    error: Optional[str]
    extraction_iteration: int
    has_more_tickets: bool


class TicketState(TypedDict):
    ticket_raw: str
    document_id: int
    index: int
    detected_type: Literal["incident", "request"]
    detected_class: str
    attributes_extracted: Dict[str, Any]
    metadata: Dict[str, Any]
    final_ticket: Dict[str, Any]
    error: Optional[str]
