from abc import ABC, abstractmethod
from typing import List, Literal

from ..mistral_client import MistralClient
from ..prompts import get_prompt
from ..schemas import TicketClassification, TicketTypeDetection


class TypeDetector:
    def __init__(self, llm: MistralClient, langfuse_client):
        self._llm = llm
        self._langfuse = langfuse_client

    def detect_ticket_type(self, ticket_description: str) -> Literal["incident", "request"]:
        system_prompt, user_prompt = get_prompt("detect_ticket_type")
        prompt = user_prompt.format(ticket_description=ticket_description)

        with self._langfuse.start_as_current_observation(
            name="llm_detect_ticket_type",
            as_type="generation",
            input={
                "system_prompt": system_prompt,
                "user_prompt": prompt,
            },
            model=self._llm.model,
            model_parameters={"temperature": 0.1},
        ):
            result = self._llm.complete(
                prompt=prompt,
                system_prompt=system_prompt,
                pydantic_model=TicketTypeDetection,
                temperature=0.1,
            )
            self._langfuse.update_current_generation(
                output=result.get("content", {}),
            )

        content = result.get("content", {})
        ticket_type = content.get("ticket_type", "incident")

        return ticket_type


class BaseClassifier(ABC):
    def __init__(self, llm: MistralClient, langfuse_client):
        self._llm = llm
        self._langfuse = langfuse_client

    def classify(self, ticket_description: str) -> str:
        classes_str = self._format_classes()
        prompt_name = self._get_prompt_name()
        system_prompt, user_prompt = get_prompt(prompt_name)
        prompt = user_prompt.format(classes_str=classes_str, ticket_description=ticket_description)

        with self._langfuse.start_as_current_observation(
            name=f"llm_{prompt_name}",
            as_type="generation",
            input={
                "system_prompt": system_prompt,
                "user_prompt": prompt,
            },
            model=self._llm.model,
            model_parameters={"temperature": 0.1},
        ):
            result = self._llm.complete(
                prompt=prompt,
                system_prompt=system_prompt,
                pydantic_model=TicketClassification,
                temperature=0.1,
            )
            self._langfuse.update_current_generation(
                output=result.get("content", {}),
            )

        content = result.get("content", {})
        classes = self._get_classes()
        category = content.get("category", classes[0])

        return category

    def _format_classes(self) -> str:
        return "\n".join([f"- {c}" for c in self._get_classes()])

    @abstractmethod
    def _get_classes(self) -> List[str]:
        pass

    @abstractmethod
    def _get_prompt_name(self) -> str:
        pass


class IncidentClassifier(BaseClassifier):
    _CATEGORIES = [
        "Acesso e Identidade",
        "Infraestrutura e Rede",
        "Aplicacao e ERP",
        "Dados e Integracoes",
        "Impressao e Dispositivos",
    ]

    def classify(self, ticket_description: str) -> str:
        return super().classify(ticket_description)

    def _get_classes(self) -> List[str]:
        return self._CATEGORIES

    def _get_prompt_name(self) -> str:
        return "classify_incident"


class RequestClassifier(BaseClassifier):
    _CATEGORIES = [
        "Acesso e Permissao",
        "Governanca e Politicas",
        "Aplicacao e ERP",
        "Dados e Relatorios",
        "Suporte Geral",
    ]

    def classify(self, ticket_description: str) -> str:
        return super().classify(ticket_description)

    def _get_classes(self) -> List[str]:
        return self._CATEGORIES

    def _get_prompt_name(self) -> str:
        return "classify_request"
