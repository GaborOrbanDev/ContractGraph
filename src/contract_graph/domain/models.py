from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph

from contract_graph.domain.resolve import ResolutionReport


@dataclass
class ExtractionOutcome:
    """What the extractor produces: a store-ready graph and an account of it."""

    graph: Graph
    report: ResolutionReport
    summary: str = ""
    pages_read: int = 0
    open_items: list[str] = field(default_factory=list)
    unresolved_findings: list[str] = field(default_factory=list)


@dataclass
class IngestionResult:
    source: Path
    document_graph_uri: str
    contract_uri: str
    triples: int
    minted: int
    links: list[tuple[str, str, str]]
    ambiguous: list[tuple[str, str, list[str]]]
    unreachable: list[str]
    summary: str
    open_items: list[str]
    unresolved_findings: list[str]

    @classmethod
    def from_outcome(cls, source: Path, outcome: ExtractionOutcome) -> "IngestionResult":
        report = outcome.report
        return cls(
            source=source,
            document_graph_uri=report.document_graph_uri,
            contract_uri=report.root_uri,
            triples=len(outcome.graph),
            minted=len(report.minted),
            links=report.links,
            ambiguous=report.ambiguous,
            unreachable=report.unreachable,
            summary=outcome.summary,
            open_items=outcome.open_items,
            unresolved_findings=outcome.unresolved_findings,
        )


@dataclass
class DocumentSummary:
    graph_uri: str
    contract_uri: str
    contract_number: str | None
    title: str | None
    document_type: str | None
    triples: int


@dataclass
class EntityIdentity:
    """One company, and every URI the store holds it under."""

    name: str
    canonical_uri: str
    aliases: list[str]
    documents: list[str]
