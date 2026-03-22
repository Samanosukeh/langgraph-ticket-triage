from typing import Any, Dict, cast

from langfuse import get_client, observe
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send

from .mistral_client import LANGFUSE_USER_ID, MISTRAL_API_KEY, MistralClient
from .nodes import (
    aggregate_results_node,
    build_final_ticket_node,
    check_more_tickets,
    classify_incident_node,
    classify_request_node,
    detect_ticket_type_node,
    extract_attributes_node,
    extract_tickets_batch_node,
    validate_ticket_node,
)
from .triage import (
    AttributeExtractor,
    DocumentState,
    IncidentClassifier,
    RequestClassifier,
    TicketExtractor,
    TicketState,
    TypeDetector,
)


class TicketTriagePipeline:
    def __init__(self):
        self._langfuse = get_client()

        api_key = MISTRAL_API_KEY

        # Smaller model for simple tasks (list extraction and type detection)
        llm_fast = MistralClient(api_key=api_key, model="ministral-14b-2512")
        # Larger model for tasks requiring more reasoning (classification and attributes)
        llm_large = MistralClient(api_key=api_key, model="mistral-large-latest")  # ministral-14b-2512

        self._extractor = TicketExtractor(llm_large, self._langfuse)
        self._type_detector = TypeDetector(llm_fast, self._langfuse)
        self._incident_classifier = IncidentClassifier(llm_large, self._langfuse)
        self._request_classifier = RequestClassifier(llm_large, self._langfuse)
        self._attribute_extractor = AttributeExtractor(llm_large, self._langfuse)

        self._ticket_graph = self._build_ticket_graph()
        self._main_graph = self._build_main_graph()

    def _build_ticket_graph(self) -> CompiledStateGraph:
        graph = StateGraph(TicketState)

        graph.add_node("detect_ticket_type", lambda state: detect_ticket_type_node(cast(TicketState, state), self._type_detector))
        graph.add_node("classify_incident", lambda state: classify_incident_node(cast(TicketState, state), self._incident_classifier))
        graph.add_node("classify_request", lambda state: classify_request_node(cast(TicketState, state), self._request_classifier))
        graph.add_node("extract_attributes", lambda state: extract_attributes_node(cast(TicketState, state), self._attribute_extractor))
        graph.add_node("build_final", build_final_ticket_node)
        graph.add_node("validate_ticket", validate_ticket_node)

        graph.set_entry_point("detect_ticket_type")

        graph.add_conditional_edges(
            "detect_ticket_type",
            self._route_by_type,
            {"classify_incident": "classify_incident", "classify_request": "classify_request"},
        )

        graph.add_edge("classify_incident", "extract_attributes")
        graph.add_edge("classify_request", "extract_attributes")
        graph.add_edge("extract_attributes", "build_final")
        graph.add_edge("build_final", "validate_ticket")
        graph.add_edge("validate_ticket", END)

        return graph.compile()

    def _build_main_graph(self) -> CompiledStateGraph:
        graph = StateGraph(DocumentState)

        graph.add_node("extract_tickets_batch", lambda state: extract_tickets_batch_node(cast(DocumentState, state), self._extractor))
        graph.add_node("process_ticket", self._process_single_ticket)
        graph.add_node("aggregate", aggregate_results_node)

        graph.set_entry_point("extract_tickets_batch")

        graph.add_conditional_edges(
            "extract_tickets_batch",
            check_more_tickets,
            {"continue": "extract_tickets_batch", "finish": "aggregate"},
        )

        graph.add_conditional_edges(
            "aggregate",
            self._dispatch_extracted_tickets,
            ["process_ticket"],
        )

        graph.add_edge("process_ticket", END)

        return graph.compile()

    @observe(name="process_single_ticket")
    def _process_single_ticket(self, state: TicketState) -> Dict[str, Any]:
        result = self._ticket_graph.invoke(state)

        self._langfuse.update_current_trace(
            input={
                "ticket_index": state["index"],
                "ticket_preview": state["ticket_raw"][:160],
            },
            output={
                "request_type": result.get("detected_type"),
                "category": result.get("detected_class"),
                "ticket_id": result.get("final_ticket", {}).get("id"),
            },
            user_id=LANGFUSE_USER_ID,
            tags=["ticket_treatment"],
        )

        return {"tickets_processed": [result["final_ticket"]]}

    @observe(name="triage_document_workflow")
    def process_document(self, document_text: str, document_id: int) -> Dict[str, Any]:
        initial_state = {
            "document_text": document_text,
            "document_id": document_id,
            "tickets_raw": [],
            "tickets_processed": [],
            "document_metadata": {},
            "error": None,
            "extraction_iteration": 1,
            "has_more_tickets": True,
        }

        self._langfuse.update_current_trace(
            input={"document_id": document_id, "document_size": len(document_text)},
            user_id=LANGFUSE_USER_ID,
            tags=["ticket_triage"],
        )

        result = self._main_graph.invoke(initial_state)

        self._langfuse.update_current_trace(
            output={
                "tickets_extracted_total": len(result.get("tickets_raw", [])),
                "tickets_processed_total": len(result.get("tickets_processed", [])),
                "tickets_extracted": result.get("tickets_raw", []),
            },
        )

        self._langfuse.flush()
        return result

    @staticmethod
    def _route_by_type(state: TicketState) -> str:
        if state.get("detected_type") == "incident":
            return "classify_incident"
        return "classify_request"

    def _dispatch_extracted_tickets(self, state: DocumentState):
        tickets_raw = state.get("tickets_raw", [])
        if not tickets_raw:
            return []
        return [
            Send(
                "process_ticket",
                {
                    "ticket_raw": ticket,
                    "document_id": state["document_id"],
                    "index": idx,
                    "detected_type": "incident",
                    "detected_class": "",
                    "attributes_extracted": {},
                    "metadata": {},
                    "final_ticket": {},
                    "error": None,
                },
            )
            for idx, ticket in enumerate(tickets_raw)
        ]


# Backward-compatible alias for existing integrations.
TicketExtractionPipeline = TicketTriagePipeline
