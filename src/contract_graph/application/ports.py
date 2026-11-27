from pathlib import Path
from typing import Protocol, runtime_checkable

from rdflib import Graph

from contract_graph.domain.models import ExtractionOutcome


class StoreUnavailable(RuntimeError):
    """The store could not answer. Carries whatever it said about why."""


@runtime_checkable
class GraphStore(Protocol):
    def snapshot(self) -> Graph: ...

    def put_document(self, graph_uri: str, graph: Graph) -> None: ...

    def select(self, sparql: str) -> list[dict]: ...

    def construct(self, sparql: str) -> Graph: ...

    def ask(self, sparql: str) -> bool: ...

    def size(self) -> int: ...


@runtime_checkable
class Extractor(Protocol):
    def extract(self, pdf_path: Path, snapshot: Graph) -> ExtractionOutcome: ...
