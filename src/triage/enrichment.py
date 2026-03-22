from typing import Any, Dict

from langfuse import observe

from ..mistral_client import LANGFUSE_USER_ID, MistralClient
from ..prompts import get_prompt
from ..schemas import TicketAttributes


class AttributeExtractor:
    def __init__(self, llm: MistralClient, langfuse_client):
        self._llm = llm
        self._langfuse = langfuse_client

    @observe(name="enrich_ticket_attributes")
    def extract_attributes(
        self,
        ticket_description: str,
        request_type: str,
        category: str,
    ) -> Dict[str, Any]:
        prompt_path = f"extract_attributes/{request_type}/general"
        system_prompt, user_prompt = get_prompt(prompt_path)
        prompt = user_prompt.format(
            ticket_description=ticket_description,
            request_type=request_type,
            category=category,
        )

        result = self._llm.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            pydantic_model=TicketAttributes,
            temperature=0.1,
        )

        content = result.get("content", {})

        self._langfuse.update_current_trace(
            input={
                "ticket_preview": ticket_description[:160],
                "request_type": request_type,
                "category": category,
            },
            output={"ticket_attributes_extracted": True},
            user_id=LANGFUSE_USER_ID,
            tags=["ticket_enrichment"],
        )

        return content
