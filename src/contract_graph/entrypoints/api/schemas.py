from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from contract_graph.application.jobs import Job, JobStatus
from contract_graph.domain.models import DocumentSummary, EntityIdentity, IngestionResult


class IngestionResultView(BaseModel):
    source: str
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
    def of(cls, result: IngestionResult) -> IngestionResultView:
        return cls(**{**result.__dict__, "source": str(result.source)})


class JobView(BaseModel):
    id: str
    name: str
    status: JobStatus
    detail: str
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    result: IngestionResultView | None = None

    @classmethod
    def of(cls, job: Job) -> JobView:
        return cls(
            id=job.id, name=job.name, status=job.status, detail=job.detail,
            error=job.error, started_at=job.started_at, finished_at=job.finished_at,
            result=IngestionResultView.of(job.result) if job.result else None,
        )


class DocumentView(BaseModel):
    graph_uri: str
    contract_uri: str
    contract_number: str | None
    title: str | None
    document_type: str | None
    triples: int

    @classmethod
    def of(cls, document: DocumentSummary) -> DocumentView:
        return cls(**document.__dict__)


class EntityView(BaseModel):
    name: str
    canonical_uri: str
    aliases: list[str]
    documents: list[str]

    @classmethod
    def of(cls, entity: EntityIdentity) -> EntityView:
        return cls(**entity.__dict__)
