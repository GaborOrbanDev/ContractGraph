from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from contract_graph.application.ports import StoreUnavailable
from contract_graph.container import Container
from contract_graph.entrypoints.api.routes import router
from contract_graph.observability import setup_logging, setup_tracing

STATIC = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    setup_logging()

    container = Container()
    settings = container.settings()
    setup_tracing(settings.phoenix)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.paths.uploads.mkdir(parents=True, exist_ok=True)
        yield

    app = FastAPI(title="ContractGraph", version="0.1.0", lifespan=lifespan)
    app.container = container
    app.include_router(router)

    @app.exception_handler(StoreUnavailable)
    def store_unavailable(request: Request, error: StoreUnavailable) -> JSONResponse:
        # A store that cannot answer is not a bug in the request.
        return JSONResponse(status_code=503, content={"detail": str(error)})

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
