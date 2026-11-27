from rdflib import Graph

from contract_graph.application.ports import GraphStore
from contract_graph.domain.queries import QueryCatalogue


class GetDocument:
    def __init__(self, store: GraphStore, queries: QueryCatalogue):
        self._store = store
        self._queries = queries

    def __call__(self, graph_uri: str) -> Graph:
        return self._store.construct(
            self._queries.render("document_graph", graph_uri=graph_uri))
