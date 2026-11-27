from contract_graph.application.ports import GraphStore
from contract_graph.domain.models import DocumentSummary
from contract_graph.domain.queries import QueryCatalogue


class ListDocuments:
    def __init__(self, store: GraphStore, queries: QueryCatalogue):
        self._store = store
        self._queries = queries

    def __call__(self) -> list[DocumentSummary]:
        return [
            DocumentSummary(
                graph_uri=row["g"],
                contract_uri=row["contract"],
                contract_number=row.get("number"),
                title=row.get("title"),
                document_type=row["type"].rsplit("#", 1)[-1],
                triples=int(row["triples"]),
            )
            for row in self._store.select(self._queries.render("documents"))
        ]
