# langgraph-ticket-triage

```
██╗      █████╗ ███╗   ██╗ ██████╗  ██████╗ ██████╗  █████╗ ██████╗ ██╗  ██╗
██║     ██╔══██╗████╗  ██║██╔════╝ ██╔════╝ ██╔══██╗██╔══██╗██╔══██╗██║  ██║
██║     ███████║██╔██╗ ██║██║  ███╗██║  ███╗██████╔╝███████║██████╔╝███████║
██║     ██╔══██║██║╚██╗██║██║   ██║██║   ██║██╔══██╗██╔══██║██╔═══╝ ██╔══██║
███████╗██║  ██║██║ ╚████║╚██████╔╝╚██████╔╝██║  ██║██║  ██║██║     ██║  ██║
╚══════╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝  ╚═╝
                        extract  ·  classify  ·  triage
```

[![Python](https://img.shields.io/badge/Python-3.13%2B-blue?logo=python)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Map--Reduce-green?logo=langchain)](https://langchain-ai.github.io/langgraph/)
[![Mistral AI](https://img.shields.io/badge/Mistral-AI-orange)](https://mistral.ai/)
[![Langfuse](https://img.shields.io/badge/Langfuse-Observability-purple)](https://langfuse.com/)

A **LangGraph Map-Reduce pipeline** that extracts, classifies, and triages support tickets from unstructured text.

---

## Overview

Given an unstructured text input the pipeline:

1. **Extracts** all tickets iteratively (batch-by-batch) using a structured LLM call
2. **Fans out** every ticket in parallel via LangGraph's `Send` API
3. **Classifies** each ticket as *incident* or *request*, then assigns a category
4. **Enriches** each ticket with operational attributes (impact, urgency, priority, queue, actions, metadata)
5. **Validates** and assembles the final normalized record

All steps are traced end-to-end in **Langfuse** with span-level observability.

For extraction demo in long-form text, use `tests/docs_sample/doc_sample.txt` (contains multiple tickets plus noise blocks to ignore).

---

## Architecture

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {
  'primaryColor': '#e8f4fd',
  'primaryTextColor': '#1e293b',
  'primaryBorderColor': '#93c5fd',
  'lineColor': '#64748b',
  'secondaryColor': '#fef9c3',
  'tertiaryColor': '#f0fdf4',
  'background': '#ffffff',
  'mainBkg': '#ffffff'
}}}%%
flowchart TD
    subgraph MAIN["Main Graph — StateGraph(DocumentState)"]
        A([START]) --> B["extract_tickets_batch
        (LLM structured call)"]
        B --> C{"add_conditional_edges
· check_more_tickets()"}
        C -- "return 'continue'" --> B
        C -- "return 'finish'" --> D[aggregate]
        D --> FAN{"add_conditional_edges
· _dispatch_extracted_tickets()"}
        FAN -- "Send('process_ticket', ...)" --> E0["process_ticket #0"]
        FAN -- "Send('process_ticket', ...)" --> E1["process_ticket #1"]
        FAN -- "Send('process_ticket', ...)" --> EN["process_ticket #n"]
        E0 --> R["processed tickets list
· Annotated[list, operator.add]"]
        E1 --> R
        EN --> R
        R --> F([END])
    end

    subgraph TICKET["Subgraph — per-ticket triage
(compiled StateGraph; .invoke() per worker)"]
        G([START]) --> H["detect_ticket_type
(add_conditional_edges)"]
        H -- "incident" --> I[classify_incident]
        H -- "request" --> J[classify_request]
        I --> K[extract_attributes]
        J --> K
        K --> L[build_final]
        L --> M[validate_ticket]
        M --> N([END])
    end

    E0 -. "triage subgraph .invoke()" .-> G
    E1 -. "triage subgraph .invoke()" .-> G
    EN -. "triage subgraph .invoke()" .-> G
```

**Ticket** labels describe the domain; graph nodes, `Send` targets, and `TypedDict` names follow `src/agent.py` and `state.py`.

### LangGraph Patterns Used

#### 1. Evaluator Loop — `add_conditional_edges`

<p align="center">
  <img src="https://mintcdn.com/langchain-5e9cc07a/-_xGPoyjhyiDWTPJ/oss/images/evaluator_optimizer.png?w=840&fit=max&auto=format&n=-_xGPoyjhyiDWTPJ&q=85&s=3ad3bfb734a0e509d9b87fdb4e808bfd" width="420" alt="Evaluator pattern" />
</p>

The extraction node loops until the LLM signals there are no more tickets. `add_conditional_edges` uses the routing function (continue extraction or finish) to re-enter the batch node (`"continue"`) or proceed to `aggregate` (`"finish"`). A cap of 15 iterations prevents infinite loops.

#### 2. Orchestrator-Workers — `Send` API + Subgraph

<p align="center">
  <img src="https://mintcdn.com/langchain-5e9cc07a/ybiAaBfoBvFquMDz/oss/images/worker.png?fit=max&auto=format&n=ybiAaBfoBvFquMDz&q=85&s=2e423c67cd4f12e049cea9c169ff0676" width="420" alt="Orchestrator-Workers pattern" />
</p>

After aggregation, each raw ticket is dispatched to its own worker **in parallel** via `Send`. Each `Send` triggers an independent run with that ticket’s state. Every worker invokes the **compiled subgraph** that runs the full triage pipeline.

Results from all workers are merged into the document state’s reduced list with `operator.add` (processed tickets).

#### 3. Routing — `add_conditional_edges` inside the Subgraph

<p align="center">
  <img src="https://mintcdn.com/langchain-5e9cc07a/dL5Sn6Cmy9pwtY0V/oss/images/routing.png?fit=max&auto=format&n=dL5Sn6Cmy9pwtY0V&q=85&s=272e0e9b681b89cd7d35d5c812c50ee6" width="420" alt="Routing pattern" />
</p>

Inside each worker’s subgraph, the `detect_ticket_type` node routes the ticket to the right classifier. The graph branches to `classify_incident` or `classify_request`, then converges again at `extract_attributes`.

## Project Structure

```text
langgraph-ticket-triage/
├── requirements.txt
├── .env.example
├── tests/
│   └── test_pipeline.py         # Integration tests
└── src/
    ├── agent.py                  # TicketTriagePipeline (entry point)
    ├── mistral_client.py        # Env (.env), Mistral client, Langfuse user id
    ├── schemas/
    │   ├── extraction.py        # ExtractedTicketsList, ExtractedTicketsBatch
    │   ├── classification.py    # TicketTypeDetection, TicketClassification
    │   ├── attributes.py        # TicketMetadata, TicketAttributes
    │   └── __init__.py
    ├── triage/
    │   ├── state.py             # DocumentState, TicketState (TypedDict)
    │   ├── classifiers.py       # TypeDetector, classifiers + category lists
    │   ├── extractors.py        # TicketExtractor
    │   ├── enrichment.py        # AttributeExtractor
    │   └── __init__.py
    ├── nodes/
    │   ├── extraction.py        # batch extraction, aggregate, stop condition
    │   ├── classification.py    # detect_ticket_type_node, classify_incident_node, classify_request_node
    │   └── transformation.py    # attributes, build final record, ticket validation
    └── prompts/
        ├── __init__.py          # PromptLoader (parses ## System / ## User sections)
        ├── detect_ticket_type.md
        ├── classify_incident.md
        ├── classify_request.md
        ├── extract_tickets.md
        ├── extract_tickets_batch_first.md
        ├── extract_tickets_batch_next.md
        └── extract_attributes/
            ├── incident/general.md
            └── request/general.md
```

## Ticket Schema

Each ticket in the pipeline output list (classified and enriched) has the following shape:

```python
{
    "id": "ticket_1_0",
    "document_id": 1,
    "summary": "Nao consigo acessar VPN apos troca de senha",
    "request_type": "incident",      # "incident" | "request"
    "category": "Acesso e Identidade",
    "impact": "medium",              # "low" | "medium" | "high"
    "urgency": "high",               # "low" | "medium" | "high"
    "priority": "P2",                # "P1" | "P2" | "P3" | "P4"
    "assigned_queue": "N1",
    "suggested_actions": ["..."],
    "required_info_missing": [],
    "confidence_score": 0.91,
    "description": "...",
    "metadata": "{...}"              # JSON string with operational metadata
}
```
