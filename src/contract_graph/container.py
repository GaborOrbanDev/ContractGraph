from dependency_injector import containers, providers

from contract_graph.adapters.extractor.agent import ExtractorAgent
from contract_graph.adapters.graphdb import GraphDbStore
from contract_graph.application.jobs import JobRegistry
from contract_graph.application.use_cases.get_document import GetDocument
from contract_graph.application.use_cases.ingest_document import IngestDocument
from contract_graph.application.use_cases.list_documents import ListDocuments
from contract_graph.application.use_cases.list_entities import ListEntities
from contract_graph.config import Settings
from contract_graph.domain.queries import load_queries


class Container(containers.DeclarativeContainer):
    wiring_config = containers.WiringConfiguration(
        modules=["contract_graph.entrypoints.api.routes"])

    settings = providers.Singleton(Settings)

    graph_store = providers.Singleton(
        GraphDbStore,
        settings=settings.provided.graphdb,
        paths=settings.provided.paths,
    )

    # Parsed once; the file is a mount, so a schema change needs a restart only.
    queries = providers.Singleton(load_queries, settings.provided.paths.queries.as_posix.call())

    # Holds a compiled graph and a model client, so it is built once.
    extractor = providers.Singleton(
        ExtractorAgent, models=settings.provided.models, paths=settings.provided.paths)

    jobs = providers.Singleton(JobRegistry)

    ingest_document = providers.Factory(IngestDocument, store=graph_store, extractor=extractor)
    list_documents = providers.Factory(ListDocuments, store=graph_store, queries=queries)
    get_document = providers.Factory(GetDocument, store=graph_store, queries=queries)
    list_entities = providers.Factory(ListEntities, store=graph_store, queries=queries)
