from typing import NotRequired

from langchain.agents.middleware import AgentState
from pydantic import BaseModel, ConfigDict, Field
from rdflib import Graph

from contract_graph.config import SchemaPaths


class ExtractorContext(BaseModel):
    """Everything the agent needs that is not a message.

    `store_snapshot` is passed in rather than fetched here, so resolution stays a
    pure function of its inputs and the agent itself never touches the network.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    input_file_path: str
    paths: SchemaPaths
    store_snapshot: Graph | None = None
    slice_pages: int = 5

    @property
    def ontology_path(self) -> str:
        return str(self.paths.ontology)


class ExtractionState(AgentState):
    extraction: NotRequired[str]
    resolution_report: NotRequired[object]


class ExtractionReport(BaseModel):
    """The structured answer Phase 3 of the prompt asks for."""

    summary: str = Field(
        ..., description="One sentence on what the document is and what was extracted.")
    pages_read: int = Field(
        ..., description="How many pages of the source document were read.")
    open_items: list[str] = Field(
        default_factory=list,
        description="Facts the document leaves genuinely unstated, and any '# OPEN:' "
                    "marker that could not be closed.")
    unresolved_findings: list[str] = Field(
        default_factory=list,
        description="Validation findings still outstanding, with the reason each was left.")
