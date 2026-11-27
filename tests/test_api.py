"""The HTTP layer, with the container's providers swapped for fakes."""

import time
from pathlib import Path

import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient

from test_application import DATA, FakeExtractor, FakeStore

CORPUS = Path(__file__).resolve().parents[1] / "data" / "corpus"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-used-here")
    monkeypatch.setenv("PHOENIX__ENABLED", "false")

    from contract_graph.entrypoints.api.app import create_app

    app = create_app()
    store = FakeStore({"cg:legalName ?name": [
        {"entity": f"{DATA}agent/reg/hrb_214887", "name": "Northwind Logistics Group GmbH"},
    ]})
    app.container.graph_store.override(providers.Object(store))
    app.container.extractor.override(providers.Object(FakeExtractor()))

    with TestClient(app) as test_client:
        test_client.store = store
        yield test_client


def wait_for(client, job_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")


def test_index(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "ContractGraph" in response.text


def test_health_reports_that_the_store_can_answer(client):
    assert client.get("/health").json() == {"status": "ok", "store": "ready"}


def test_health_says_so_when_the_store_cannot_answer(client):
    from contract_graph.application.ports import StoreUnavailable

    def refuse(sparql: str) -> bool:
        raise StoreUnavailable("GraphDB has no valid licence")

    client.store.ask = refuse
    body = client.get("/health").json()
    assert body["store"] == "unavailable"
    assert "licence" in body["detail"]


def test_a_store_that_cannot_answer_is_a_503_not_a_500(client):
    from contract_graph.application.ports import StoreUnavailable

    def refuse(sparql: str) -> list[dict]:
        raise StoreUnavailable("GraphDB has no valid licence")

    client.store.select = refuse
    response = client.get("/documents")
    assert response.status_code == 503
    assert "licence" in response.json()["detail"]


def test_uploading_a_pdf_starts_a_job_and_loads_the_graph(client):
    pdf = CORPUS / "01_msa_northwind_brightpath.pdf"
    with pdf.open("rb") as handle:
        response = client.post("/documents", files={"file": (pdf.name, handle, "application/pdf")})

    assert response.status_code == 202
    job = wait_for(client, response.json()["id"])
    assert job["status"] == "done", job.get("error")
    assert job["result"]["contract_uri"] == f"{DATA}contract/ref/nw_msa_2026_0148"
    assert client.store.written, "the document should have reached the store"


def test_a_non_pdf_is_refused(client):
    response = client.post("/documents", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert response.status_code == 415


def test_an_empty_file_is_refused(client):
    response = client.post("/documents", files={"file": ("empty.pdf", b"", "application/pdf")})
    assert response.status_code == 400


def test_a_failing_extraction_surfaces_as_a_failed_job(client):
    client.app.container.extractor.override(
        providers.Object(FakeExtractor(error=RuntimeError("model refused"))))
    pdf = CORPUS / "01_msa_northwind_brightpath.pdf"
    with pdf.open("rb") as handle:
        response = client.post("/documents", files={"file": (pdf.name, handle, "application/pdf")})

    job = wait_for(client, response.json()["id"])
    assert job["status"] == "failed"
    assert "model refused" in job["error"]


def test_an_unknown_job_is_a_404(client):
    assert client.get("/jobs/deadbeef").status_code == 404


def test_entities_endpoint(client):
    entities = client.get("/entities").json()
    assert entities[0]["name"] == "Northwind Logistics Group GmbH"


def test_documents_endpoint(client):
    assert client.get("/documents").json() == []

