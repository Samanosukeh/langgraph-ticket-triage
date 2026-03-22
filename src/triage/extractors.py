from typing import List, Tuple

from langfuse import observe

from ..mistral_client import LANGFUSE_USER_ID, MistralClient
from ..prompts import get_prompt
from ..schemas import ExtractedTicketsBatch, ExtractedTicketsList


class TicketExtractor:
    def __init__(self, llm: MistralClient, langfuse_client):
        self._llm = llm
        self._langfuse = langfuse_client

    @observe(name="extract_tickets_from_document")
    def extract_tickets(self, document_text: str) -> List[str]:
        system_prompt, user_prompt = get_prompt("extract_tickets")
        prompt = user_prompt.format(documento_texto=document_text)

        result = self._llm.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            pydantic_model=ExtractedTicketsList,
            temperature=0.1,
        )

        content = result.get("content", {})
        tickets = content.get("tickets", [])

        self._langfuse.update_current_trace(
            input={"document_size": len(document_text)},
            output={"tickets_extracted_in_single_pass": len(tickets)},
            user_id=LANGFUSE_USER_ID,
            metadata={"model": result.get("model")},
            tags=["ticket_extraction"],
        )

        return tickets

    @observe(name="extract_tickets_batch_iterative")
    def extract_tickets_batch_iterative(
        self,
        document_text: str,
        iteration: int = 1,
        already_extracted: List[str] | None = None,
    ) -> Tuple[List[str], bool]:
        already_extracted = already_extracted or []

        system_prompt, prompt = self._build_prompts(iteration, document_text, already_extracted)

        result = self._llm.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            pydantic_model=ExtractedTicketsBatch,
            temperature=0.1,
        )

        content = result.get("content", {})
        new_tickets = content.get("tickets", [])
        has_more = content.get("has_more", False)

        self._langfuse.update_current_trace(
            input={
                "document_size": len(document_text),
                "iteration": iteration,
                "tickets_already_extracted": len(already_extracted),
            },
            output={
                "tickets_new_in_iteration": len(new_tickets),
                "has_more_tickets": has_more,
            },
            user_id=LANGFUSE_USER_ID,
            metadata={"model": result.get("model"), "strategy": "iterative"},
            tags=["ticket_extraction", "iterative_batch"],
        )

        return new_tickets, has_more

    def _build_prompts(
        self,
        iteration: int,
        document_text: str,
        already_extracted: List[str],
    ) -> Tuple[str, str]:
        if iteration == 1:
            return self._build_first_iteration_prompt(document_text)
        return self._build_next_iteration_prompt(iteration, document_text, already_extracted)

    def _build_first_iteration_prompt(self, document_text: str) -> Tuple[str, str]:
        system_prompt, user_prompt = get_prompt("extract_tickets_batch_first")
        prompt = user_prompt.format(documento_texto=document_text)
        return system_prompt, prompt

    def _build_next_iteration_prompt(
        self,
        iteration: int,
        document_text: str,
        already_extracted: List[str],
    ) -> Tuple[str, str]:
        system_prompt, user_prompt = get_prompt("extract_tickets_batch_next")
        preview = self._build_tickets_preview(already_extracted)
        prompt = user_prompt.format(
            iteracao=iteration,
            num_tickets_extracted=len(already_extracted),
            documento_texto=document_text,
            tickets_already_extracted_preview=preview,
        )
        return system_prompt, prompt

    def _build_tickets_preview(self, already_extracted: List[str]) -> str:
        lines = [f"- {text[:150]}..." for text in already_extracted[:3]]
        return "\n".join(lines)
