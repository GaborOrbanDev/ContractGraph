from collections import defaultdict

from contract_graph.application.ports import GraphStore
from contract_graph.domain.models import EntityIdentity
from contract_graph.domain.queries import QueryCatalogue


class ListEntities:
    """Companies, each with every URI the store holds it under.

    A shared URI and an owl:sameAs are equivalent evidence of identity, so both
    collapse into one entry.
    """

    def __init__(self, store: GraphStore, queries: QueryCatalogue):
        self._store = store
        self._queries = queries

    def __call__(self) -> list[EntityIdentity]:
        clusters: dict[str, set[str]] = defaultdict(set)
        names: dict[str, str] = {}
        targets: dict[str, str] = {}

        for row in self._store.select(self._queries.render("entities")):
            entity = row["entity"]
            names[entity] = row["name"]
            if row.get("target"):
                targets[entity] = row["target"]

        for entity in names:
            clusters[targets.get(entity, entity)].add(entity)

        graphs: dict[str, set[str]] = defaultdict(set)
        for row in self._store.select(self._queries.render("entity_documents")):
            graphs[row["entity"]].add(row["g"])

        identities = [
            EntityIdentity(
                name=names.get(canonical, ""),
                canonical_uri=canonical,
                aliases=sorted(members - {canonical}),
                documents=sorted({g for member in members for g in graphs.get(member, ())}),
            )
            for canonical, members in clusters.items()
        ]
        return sorted(identities, key=lambda identity: identity.name)
