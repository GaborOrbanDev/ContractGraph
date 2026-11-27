from collections.abc import Callable
from functools import lru_cache

import pyshacl
from langchain.agents.middleware import (
    ModelRequest,
    ModelResponse,
    ToolCallRequest,
    after_agent,
    dynamic_prompt,
    wrap_model_call,
    wrap_tool_call,
)
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime
from langgraph.types import Command
from pypdf import PdfReader

from contract_graph.adapters.extractor.prompts import SYSTEM_PROMPT
from contract_graph.adapters.extractor.state import ExtractionState, ExtractorContext
from contract_graph.domain.resolve import resolve

WRITE_TOOLS = ("write_extraction", "append_extraction", "edit_extraction")


@lru_cache(maxsize=8)
def _ontology_text(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


@lru_cache(maxsize=128)
def _page_count(path: str) -> int:
    return len(PdfReader(path).pages)


@dynamic_prompt
def init_system_prompt(request: ModelRequest[ExtractorContext]) -> str:
    context = request.runtime.context
    return SYSTEM_PROMPT.format(
        ontology=_ontology_text(context.ontology_path),
        pdf_length=_page_count(context.input_file_path),
    )


def validate_extraction(extraction: str, runtime: ToolRuntime[ExtractorContext]) -> str:
    """Consistency first; completeness only once consistency is clean."""
    paths = runtime.context.paths

    conforms, _, report = pyshacl.validate(
        data_graph=extraction, shacl_graph=str(paths.consistency_shapes),
        ont_graph=str(paths.ontology), inference="owlrl", advanced=True)
    if not conforms:
        return f"Consistency validation report:\n{report}"

    conforms, _, report = pyshacl.validate(
        data_graph=extraction, shacl_graph=str(paths.completeness_shapes),
        ont_graph=str(paths.ontology), inference="owlrl", advanced=True)
    if not conforms:
        return f"Completeness validation report:\n{report}"

    return "Extraction is valid according to the provided SHACL shapes."


@wrap_tool_call
def validation_hook(request: ToolCallRequest, handler: Callable[[ToolCallRequest], Command]):
    result = handler(request)

    if request.tool_call["name"] in WRITE_TOOLS and isinstance(result, Command):
        tool_message: ToolMessage = result.update.get("messages")[-1]
        verdict = validate_extraction(result.update.get("extraction"), request.runtime)
        tool_message.content += f"\n{verdict}"

    return result


def truncate_old_pdf_reads(number_of_reads_to_keep: int = 2):
    if number_of_reads_to_keep < 1:
        raise ValueError("number_of_reads_to_keep must be at least 1.")

    @wrap_model_call
    def truncation_hook(request: ModelRequest[ExtractorContext],
                        handler: Callable[[ModelRequest], ModelResponse]) -> ModelResponse:
        stale = [idx for idx, message in enumerate(request.messages)
                 if isinstance(message, ToolMessage) and message.name == "read_pdf"
                 ][:-number_of_reads_to_keep]

        messages = []
        for idx, message in enumerate(request.messages):
            if idx in stale:
                message.content = (f"[Message has been truncated to keep only the last "
                                   f"{number_of_reads_to_keep} read_pdf calls.]")
            messages.append(message)

        return handler(request.override(messages=messages))

    return truncation_hook


@after_agent(state_schema=ExtractionState)
def post_processing_hook(state: ExtractionState, runtime: ToolRuntime[ExtractorContext]):
    """Mint deterministic URIs and link against the store snapshot.

    Loading is the caller's job; nothing here writes to a store.
    """
    context = runtime.context
    graph, report = resolve(
        extraction=state["extraction"],
        source_path=context.input_file_path,
        rules_path=context.paths.identity_rules,
        ontology_path=context.paths.ontology,
        store=context.store_snapshot,
    )
    return {"extraction": graph.serialize(format="turtle"), "resolution_report": report}
