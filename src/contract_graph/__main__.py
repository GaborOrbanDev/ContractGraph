import uvicorn

from contract_graph.config import Settings


def main() -> None:
    settings = Settings()
    uvicorn.run(
        "contract_graph.entrypoints.api.app:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=settings.server.reload,
    )


if __name__ == "__main__":
    main()
