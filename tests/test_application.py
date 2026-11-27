"""Use cases and wiring, with fake ports. No database, no model."""

import time
from pathlib import Path

import pytest
from rdflib import Graph

from conftest import ONTOLOGY, PREAMBLE, RULES
from contract_graph.application.ports import Extractor, GraphStore
from contract_graph.application.use_cases.ingest_document import IngestDocument
from contract_graph.application.use_cases.list_documents import ListDocuments
from contract_graph.application.use_cases.list_entities import ListEntities
from contract_graph.config import Settings
from contract_graph.domain.models import ExtractionOutcome
from contract_graph.domain.queries import QueryCatalogue, UnknownQuery, load_queries
from contract_graph.domain.resolve import resolve
from test_chain import EXTRACTIONS

DATA = "https://example.org/contractgraph/data/"


class FakeStore:
    def __init__(self, rows: dict[str, list[dict]] | None = None):
        self.calls: list[str] = []
        self.written: dict[str, Graph] = {}
        self._rows = rows or {}

    def snapshot(self) -> Graph:
        self.calls.append("snapshot")
        return Graph()

    def put_document(self, graph_uri: str, graph: Graph) -> None:
        self.calls.append("put_document")
        self.written[graph_uri] = graph

    def select(self, sparql: str) -> list[dict]:
        self.calls.append("select")
        for marker, rows in self._rows.items():
            if marker in sparql:
                return rows
        return []

    def construct(self, sparql: str) -> Graph:
        self.calls.append("construct")
        return Graph()

    def ask(self, sparql: str) -> bool:
        self.calls.append("ask")
        return True

    def size(self) -> int:
        return sum(len(graph) for graph in self.written.values())


class FakeExtractor:
    def __init__(self, source: str = "01", error: Exception | None = None):
        self._source = source
        self._error = error
        self.seen_snapshot: Graph | None = None

    def extract(self, pdf_path: Path, snapshot: Graph) -> ExtractionOutcome:
        if self._error:
            raise self._error
        self.seen_snapshot = snapshot
        graph, report = resolve(PREAMBLE + EXTRACTIONS[self._source], pdf_path,
                                RULES, ONTOLOGY, snapshot)
        return ExtractionOutcome(graph=graph, report=report, summary="a contract")


@pytest.fixture
def queries() -> QueryCatalogue:
    return load_queries(str(Path(__file__).resolve().parents[1] / "schema" / "queries.yml"))


@pytest.fixture
def pdf() -> Path:
    return (Path(__file__).resolve().parents[1] / "data" / "corpus"
            / "01_msa_northwind_brightpath.pdf")


# --------------------------------------------------------------------------- #
#  Ports
# --------------------------------------------------------------------------- #

def test_the_fakes_satisfy_the_ports():
    assert isinstance(FakeStore(), GraphStore)
    assert isinstance(FakeExtractor(), Extractor)


def test_the_real_adapters_satisfy_the_ports():
    from contract_graph.adapters.graphdb import GraphDbStore

    settings = Settings()
    assert isinstance(GraphDbStore(settings.graphdb, settings.paths), GraphStore)


# --------------------------------------------------------------------------- #
#  IngestDocument
# --------------------------------------------------------------------------- #

def test_ingest_snapshots_before_extracting_and_writes_after(pdf):
    """Order is load-bearing: the snapshot is what linking compares against, so
    it has to be taken before the run, and nothing may be written until the
    extraction has succeeded."""
    store, extractor = FakeStore(), FakeExtractor()
    IngestDocument(store, extractor)(pdf)
    assert store.calls == ["snapshot", "put_document"]


def test_ingest_writes_to_the_graph_uri_the_report_names(pdf):
    store = FakeStore()
    result = IngestDocument(store, FakeExtractor())(pdf)
    assert list(store.written) == [result.document_graph_uri]
    assert result.document_graph_uri.startswith(f"{DATA}graph/")
    assert result.contract_uri == f"{DATA}contract/ref/nw_msa_2026_0148"


def test_the_extractor_is_handed_the_snapshot(pdf):
    store, extractor = FakeStore(), FakeExtractor()
    IngestDocument(store, extractor)(pdf)
    assert extractor.seen_snapshot is not None


def test_a_failed_extraction_writes_nothing(pdf):
    store = FakeStore()
    with pytest.raises(RuntimeError):
        IngestDocument(store, FakeExtractor(error=RuntimeError("model refused")))(pdf)
    assert store.written == {}
    assert "put_document" not in store.calls


def test_the_result_carries_the_links_for_the_caller_to_show(pdf):
    store, extractor = FakeStore(), FakeExtractor(source="02")
    result = IngestDocument(store, extractor)(pdf)
    assert result.triples > 0
    assert result.minted > 0
    assert result.links == []          # nothing in the fake store to link to


# --------------------------------------------------------------------------- #
#  QueryGraph
# --------------------------------------------------------------------------- #

def test_documents_are_summarised_from_the_store_rows(queries):
    store = FakeStore({"COUNT": [{
        "g": f"{DATA}graph/abc", "contract": f"{DATA}contract/ref/x",
        "type": "http://example.org/contractgraph#CallOff",
        "number": "NW-CO-1", "title": "Call-Off", "triples": "42"}]})
    document = ListDocuments(store, queries)()[0]
    assert document.document_type == "CallOff"
    assert document.contract_number == "NW-CO-1"
    assert document.triples == 42


def test_a_missing_optional_becomes_none(queries):
    store = FakeStore({"COUNT": [{
        "g": f"{DATA}graph/abc", "contract": f"{DATA}contract/ref/x",
        "type": "http://example.org/contractgraph#Amendment", "triples": "7"}]})
    document = ListDocuments(store, queries)()[0]
    assert document.contract_number is None and document.title is None


def test_an_identity_held_under_several_uris_collapses_into_one_entry(queries):
    """A shared URI and an owl:sameAs are equivalent evidence, so the view must
    show one company rather than three."""
    hub = f"{DATA}agent/reg/hrb_214887"
    store = FakeStore({
        "cg:legalName ?name": [
            {"entity": hub, "name": "Northwind Logistics Group GmbH"},
            {"entity": f"{DATA}contract/ref/a/agent/nw", "name": "Northwind Logistics Group GmbH",
             "target": hub},
            {"entity": f"{DATA}contract/ref/b/agent/nw", "name": "Northwind Logistics Group GmbH",
             "target": hub},
        ],
        "?entity a cg:LegalEntity }": [
            {"entity": hub, "g": f"{DATA}graph/1"},
            {"entity": f"{DATA}contract/ref/a/agent/nw", "g": f"{DATA}graph/2"},
        ],
    })
    entities = ListEntities(store, queries)()
    assert len(entities) == 1
    assert entities[0].canonical_uri == hub
    assert len(entities[0].aliases) == 2
    assert entities[0].documents == [f"{DATA}graph/1", f"{DATA}graph/2"]


def test_unlinked_companies_stay_separate(queries):
    store = FakeStore({"cg:legalName ?name": [
        {"entity": f"{DATA}agent/reg/a", "name": "Northwind Logistics Group GmbH"},
        {"entity": f"{DATA}contract/ref/x/agent/nws", "name": "Northwind Logistics Solutions Ltd."},
    ]})
    assert len(ListEntities(store, queries)()) == 2


# --------------------------------------------------------------------------- #
#  Configuration and wiring
# --------------------------------------------------------------------------- #

def test_settings_are_assembled_from_config_yaml():
    settings = Settings(_env_file=None)
    assert settings.graphdb.repository == "contractgraph"
    assert settings.paths.ontology.name == "contract-ontology.ttl"
    assert settings.server.port > 0


def test_the_environment_wins_over_the_yaml(monkeypatch):
    """Load order is load-bearing: compose points the app at other containers
    with GRAPHDB__BASE_URL, and that has to beat the checked-in default."""
    monkeypatch.setenv("GRAPHDB__BASE_URL", "http://graphdb:7200")
    monkeypatch.setenv("PHOENIX__ENABLED", "false")
    settings = Settings(_env_file=None)
    assert settings.graphdb.base_url == "http://graphdb:7200"
    assert settings.phoenix.enabled is False
    assert settings.graphdb.repository == "contractgraph"   # untouched by the env


def test_a_missing_value_fails_at_startup(tmp_path, monkeypatch):
    """config.py carries no defaults, so an incomplete config.yaml is caught when
    the app boots rather than when the missing value is first read."""
    from pydantic import ValidationError

    incomplete = tmp_path / "config.yaml"
    incomplete.write_text("graphdb:\n  base_url: http://localhost:7200\n")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_every_provider_in_the_container_can_be_built(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-used-here")
    monkeypatch.setenv("PHOENIX__ENABLED", "false")
    from contract_graph.container import Container

    container = Container()
    for name in ("settings", "graph_store", "extractor", "jobs",
                 "ingest_document", "list_documents", "get_document", "list_entities"):
        assert getattr(container, name)() is not None


def test_tracing_is_a_no_op_when_disabled():
    from contract_graph.config import PhoenixSettings
    from contract_graph.observability import setup_tracing

    setup_tracing(PhoenixSettings(enabled=False, project_name="test",
                                  endpoint="http://127.0.0.1:1/v1/traces"))


def test_the_registry_runs_one_extraction_at_a_time():
    """Linking compares against a snapshot taken before the run, so a second
    extraction starting mid-flight would see a stale store."""
    import threading

    from contract_graph.application.jobs import JobRegistry

    registry = JobRegistry()
    overlapping, running = [], threading.Event()

    def work(index: int):
        def run():
            overlapping.append(index)
            assert len(overlapping) == 1, "two extractions ran at once"
            running.set()
            time.sleep(0.05)
            overlapping.remove(index)
        return run

    first = threading.Thread(target=registry.run, args=(registry.create("a"), work(1)))
    first.start()
    running.wait(timeout=2)
    second = threading.Thread(target=registry.run, args=(registry.create("b"), work(2)))
    second.start()
    first.join(timeout=5)
    second.join(timeout=5)

    assert [job.status for job in registry.all()] == ["done", "done"]


# --------------------------------------------------------------------------- #
#  Query catalogue
# --------------------------------------------------------------------------- #

def test_the_shipped_queries_load_and_carry_the_prefixes(queries):
    rendered = queries.render("documents")
    assert rendered.startswith("PREFIX cg:")
    assert "cg:contractNumber" in rendered


def test_a_parameter_is_substituted(queries):
    rendered = queries.render("document_graph", graph_uri="https://example.org/graph/a")
    assert "<https://example.org/graph/a>" in rendered
    assert "${" not in rendered


def test_a_parameter_cannot_break_out_of_the_query(queries):
    """graph_uri arrives from a URL path and lands inside angle brackets."""
    with pytest.raises(ValueError):
        queries.render("document_graph", graph_uri="a> } ; DROP ALL ; #")


def test_a_missing_parameter_is_an_error(queries):
    with pytest.raises(UnknownQuery):
        queries.render("document_graph")


def test_an_unknown_query_name_names_the_ones_that_exist(queries):
    with pytest.raises(UnknownQuery) as error:
        queries.render("nonexistent")
    assert "documents" in str(error.value)


def test_a_queries_file_missing_a_required_name_is_rejected():
    """The names are the contract between the application and the schema, so a
    swapped schema that omits one has to fail on load, not on the first request."""
    with pytest.raises(ValueError) as error:
        QueryCatalogue({"prefixes": {}, "queries": {"documents": "SELECT * WHERE {}"}})
    assert "entities" in str(error.value)
