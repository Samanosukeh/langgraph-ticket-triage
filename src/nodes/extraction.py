import logging
from typing import Any, Dict

from langfuse import observe

from ..triage.state import DocumentState

logger = logging.getLogger(__name__)

MAX_ITERATIONS = 15


@observe(name="extract_tickets_node")
def extract_tickets_node(state: DocumentState, extractor) -> Dict[str, Any]:
    tickets_raw = extractor.extract_tickets(state["document_text"])
    print(f"✅ {len(tickets_raw)} tickets extracted from document {state['document_id']}")
    return {**state, "tickets_raw": tickets_raw}


@observe(name="extract_tickets_batch_node")
def extract_tickets_batch_node(state: DocumentState, extractor) -> Dict[str, Any]:
    iteration = state.get("extraction_iteration", 1)
    already_extracted = state.get("tickets_raw", [])

    new_tickets, has_more = extractor.extract_tickets_batch_iterative(
        document_text=state["document_text"],
        iteration=iteration,
        already_extracted=already_extracted,
    )

    unique_new = _remove_duplicates(new_tickets, already_extracted)
    updated_raw = already_extracted + unique_new

    _print_iteration_status(iteration, unique_new, updated_raw, has_more)

    return {
        **state,
        "tickets_raw": updated_raw,
        "extraction_iteration": iteration + 1,
        "has_more_tickets": has_more,
    }


def check_more_tickets(state: DocumentState) -> str:
    has_more = state.get("has_more_tickets", False)
    iteration = state.get("extraction_iteration", 1)

    if iteration > MAX_ITERATIONS:
        logger.warning(f"Max iterations limit reached ({iteration}/{MAX_ITERATIONS})")
        return "finish"

    if has_more:
        return "continue"

    return "finish"


def aggregate_results_node(state: DocumentState) -> DocumentState:
    return state


def _remove_duplicates(new_tickets: list, already_extracted: list) -> list:
    existing_hashes = {_hash_ticket_text(text) for text in already_extracted}
    unique = []
    for text in new_tickets:
        text_hash = _hash_ticket_text(text)
        if text_hash not in existing_hashes:
            unique.append(text)
            existing_hashes.add(text_hash)
    return unique


def _hash_ticket_text(text: str) -> int:
    return hash(text.strip().lower()[:200])


def _print_iteration_status(
    iteration: int,
    unique_new_tickets: list,
    updated_tickets_raw: list,
    has_more: bool,
):
    total_new = len(unique_new_tickets)
    total_overall = len(updated_tickets_raw)
    print(f"✅ Iteration {iteration}: {total_new} new tickets (total: {total_overall})")
    if has_more:
        print("   ⏳ More tickets to extract...")
    else:
        print(f"   ✅ Extraction complete! Total: {total_overall} tickets")
