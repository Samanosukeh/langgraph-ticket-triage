from typing import Any, Dict

from ..triage.state import TicketState


def detect_ticket_type_node(state: TicketState, detector) -> Dict[str, Any]:
    request_kind = detector.detect_ticket_type(state["ticket_raw"])
    return {**state, "detected_type": request_kind}


def classify_incident_node(state: TicketState, classifier) -> Dict[str, Any]:
    category = classifier.classify(state["ticket_raw"])
    return {**state, "detected_class": category}


def classify_request_node(state: TicketState, classifier) -> Dict[str, Any]:
    category = classifier.classify(state["ticket_raw"])
    return {**state, "detected_class": category}
