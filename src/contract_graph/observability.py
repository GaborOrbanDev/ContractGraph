"""Process setup for logs and traces. Called once by an entrypoint at startup."""

import logging

from contract_graph.config import PhoenixSettings

FORMAT = "%(asctime)s %(levelname)-7s %(name)s  %(message)s"

log = logging.getLogger(__name__)


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(level=level, format=FORMAT)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def setup_tracing(settings: PhoenixSettings) -> None:
    """Send agent traces to a local Phoenix. A no-op when disabled."""
    if not settings.enabled:
        return

    try:
        from phoenix.otel import register

        register(project_name=settings.project_name, endpoint=settings.endpoint,
                 auto_instrument=True, batch=True)
        log.info("tracing to %s, project %s", settings.endpoint, settings.project_name)
    except Exception as error:
        log.warning("tracing disabled, could not reach Phoenix: %s", error)
