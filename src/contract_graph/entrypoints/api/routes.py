from pathlib import Path

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse

from contract_graph.application.jobs import JobRegistry
from contract_graph.application.ports import GraphStore
from contract_graph.application.use_cases.get_document import GetDocument
from contract_graph.application.use_cases.ingest_document import IngestDocument
from contract_graph.application.use_cases.list_documents import ListDocuments
from contract_graph.application.use_cases.list_entities import ListEntities
from contract_graph.config import Settings
from contract_graph.container import Container
from contract_graph.entrypoints.api.schemas import DocumentView, EntityView, JobView

router = APIRouter()


@router.get("/health", include_in_schema=False)
@inject
def health(store: GraphStore = Depends(Provide[Container.graph_store])) -> dict[str, str]:
    """Alive either way; the store field says whether it can answer.

    Runs a query rather than reading /size, because an unlicensed GraphDB
    answers /size happily and refuses every query.
    """
    try:
        store.ask("ASK {}")
    except Exception as error:
        return {"status": "ok", "store": "unavailable", "detail": str(error)}
    return {"status": "ok", "store": "ready"}


def _store_upload(filename: str, content: bytes, directory: Path) -> Path:
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(415, "Only PDF files can be extracted.")
    if not content:
        raise HTTPException(400, "The uploaded file is empty.")
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / Path(filename).name
    destination.write_bytes(content)
    return destination


@router.post("/documents", status_code=202, response_model=JobView)
@inject
def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    jobs: JobRegistry = Depends(Provide[Container.jobs]),
    settings: Settings = Depends(Provide[Container.settings]),
    ingest: IngestDocument = Depends(Provide[Container.ingest_document]),
) -> JobView:
    """Accept a PDF and start extracting. Poll /jobs/{id} for the outcome."""
    saved = _store_upload(file.filename or "", file.file.read(), settings.paths.uploads)
    job = jobs.create(saved.name)
    background.add_task(jobs.run, job, lambda: ingest(saved))
    return JobView.of(job)


@router.get("/jobs", response_model=list[JobView])
@inject
def list_jobs(jobs: JobRegistry = Depends(Provide[Container.jobs])) -> list[JobView]:
    return [JobView.of(job) for job in jobs.all()]


@router.get("/jobs/{job_id}", response_model=JobView)
@inject
def get_job(job_id: str, jobs: JobRegistry = Depends(Provide[Container.jobs])) -> JobView:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "No such job.")
    return JobView.of(job)


@router.get("/documents", response_model=list[DocumentView])
@inject
def list_documents(
    documents: ListDocuments = Depends(Provide[Container.list_documents]),
) -> list[DocumentView]:
    return [DocumentView.of(document) for document in documents()]


@router.get("/documents/{graph_uri:path}", response_class=PlainTextResponse)
@inject
def get_document(
    graph_uri: str,
    document: GetDocument = Depends(Provide[Container.get_document]),
) -> PlainTextResponse:
    graph = document(graph_uri)
    if not len(graph):
        raise HTTPException(404, "No such document graph.")
    return PlainTextResponse(graph.serialize(format="turtle"), media_type="text/turtle")


@router.get("/entities", response_model=list[EntityView])
@inject
def list_entities(
    entities: ListEntities = Depends(Provide[Container.list_entities]),
) -> list[EntityView]:
    """Companies, each with every URI the store holds it under."""
    return [EntityView.of(entity) for entity in entities()]
