import logging
from pathlib import Path

from contract_graph.application.ports import Extractor, GraphStore
from contract_graph.domain.models import IngestionResult

log = logging.getLogger(__name__)


class IngestDocument:
    """Extract one document and load it.

    The snapshot is taken before extraction and handed to the extractor, which is
    what lets linking see the documents already in the store. Nothing is written
    until extraction succeeds.
    """

    def __init__(self, store: GraphStore, extractor: Extractor):
        self._store = store
        self._extractor = extractor

    def __call__(self, pdf_path: Path) -> IngestionResult:
        snapshot = self._store.snapshot()
        log.info("extracting %s against a snapshot of %d triples", pdf_path.name, len(snapshot))

        outcome = self._extractor.extract(pdf_path, snapshot)
        self._store.put_document(outcome.report.document_graph_uri, outcome.graph)

        result = IngestionResult.from_outcome(pdf_path, outcome)
        log.info("loaded %s: %d triples, %d linked, %d ambiguous",
                 result.document_graph_uri, result.triples,
                 len(result.links), len(result.ambiguous))
        return result
