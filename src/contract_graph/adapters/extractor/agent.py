from pathlib import Path
from typing import cast

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.graph.state import CompiledStateGraph
from rdflib import Graph

from contract_graph.adapters.extractor.middleware import (
    init_system_prompt,
    post_processing_hook,
    truncate_old_pdf_reads,
    validation_hook,
)
from contract_graph.adapters.extractor.state import (
    ExtractionReport,
    ExtractionState,
    ExtractorContext,
)
from contract_graph.adapters.extractor.tools import EXTRACTION_TOOLS
from contract_graph.config import ModelSettings, SchemaPaths
from contract_graph.domain.models import ExtractionOutcome

START_MESSAGE = ("Process the pdf attached to your context. "
                 "Use the `read_pdf` tool to read the pdf.")


def build_agent(models: ModelSettings) -> CompiledStateGraph:
    return cast(
        CompiledStateGraph[ExtractionState, ExtractorContext],
        create_agent(
            model=init_chat_model(model=models.extractor, use_responses_api=True),
            middleware=[
                init_system_prompt,
                validation_hook,
                truncate_old_pdf_reads(models.pdf_reads_kept_in_context),
                post_processing_hook,
            ],
            tools=EXTRACTION_TOOLS,
            context_schema=ExtractorContext,
            state_schema=ExtractionState,
            response_format=ExtractionReport,
        ),
    )


class ExtractorAgent:
    def __init__(self, models: ModelSettings, paths: SchemaPaths):
        self._models = models
        self._paths = paths
        self._agent = build_agent(models)

    def extract(self, pdf_path: Path, snapshot: Graph) -> ExtractionOutcome:
        response = self._agent.invoke(
            {"messages": START_MESSAGE},
            context=ExtractorContext(
                input_file_path=str(pdf_path),
                paths=self._paths,
                store_snapshot=snapshot,
                slice_pages=self._models.pdf_slice_pages,
            ),
        )

        report: ExtractionReport | None = response.get("structured_response")
        return ExtractionOutcome(
            graph=Graph().parse(data=response["extraction"], format="turtle"),
            report=response["resolution_report"],
            summary=report.summary if report else "",
            pages_read=report.pages_read if report else 0,
            open_items=report.open_items if report else [],
            unresolved_findings=report.unresolved_findings if report else [],
        )
