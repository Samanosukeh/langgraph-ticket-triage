import json
from typing import Any, Dict

from ..triage.state import TicketState


def extract_attributes_node(state: TicketState, extractor) -> Dict[str, Any]:
    attributes = extractor.extract_attributes(
        state["ticket_raw"],
        state["detected_type"],
        state["detected_class"],
    )
    return {**state, "attributes_extracted": attributes, "metadata": attributes.get("metadata", {})}


def build_final_ticket_node(state: TicketState) -> Dict[str, Any]:
    final_ticket = _create_ticket_structure(state)
    return {**state, "final_ticket": final_ticket}


def validate_ticket_node(state: TicketState) -> Dict[str, Any]:
    ticket = state.get("final_ticket", {})
    required_fields = [
        "id",
        "document_id",
        "summary",
        "request_type",
        "category",
        "impact",
        "urgency",
        "priority",
        "assigned_queue",
        "description",
        "metadata",
    ]
    missing = _find_missing_fields(ticket, required_fields)
    if missing:
        return {**state, "error": f"Missing fields: {missing}"}
    return dict(state)


def _create_ticket_structure(state: TicketState) -> Dict[str, Any]:
    attributes = state["attributes_extracted"]
    return {
        "id": f"ticket_{state['document_id']}_{state['index']}",
        "document_id": state["document_id"],
        "summary": attributes.get("summary", state["ticket_raw"][:100]),
        "request_type": attributes.get("request_type", state["detected_type"]),
        "category": attributes.get("category", state.get("detected_class", "")),
        "impact": attributes.get("impact", "medium"),
        "urgency": attributes.get("urgency", "medium"),
        "priority": attributes.get("priority", "P3"),
        "assigned_queue": attributes.get("assigned_queue", "N1"),
        "suggested_actions": attributes.get("suggested_actions", []),
        "required_info_missing": attributes.get("required_info_missing", []),
        "confidence_score": attributes.get("confidence_score", 0.0),
        "description": attributes.get("description", state["ticket_raw"]),
        "metadata": _serialize_metadata(state),
    }


def _serialize_metadata(state: TicketState) -> str:
    metadata = state.get("metadata", {})
    if isinstance(metadata, dict):
        return json.dumps(metadata, ensure_ascii=False)
    attributes_metadata = state["attributes_extracted"].get("metadata", {})
    return json.dumps(attributes_metadata, ensure_ascii=False)


def _find_missing_fields(ticket: dict, required_fields: list) -> list:
    return [field for field in required_fields if field not in ticket]
