"""QEP Service entry point.

Run locally with `python app.py` (or `make service-local`). See
`src/env.py` for how environment values are resolved.
"""

import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from uvicorn import run

from src.env import load_env

# Load before importing anything that reads os.environ at construction.
load_env()

from core.exceptions import (  # noqa: E402
    PipelineConfigError,
    StepPreconditionError,
)
from service.jobs.job_manager import JobManager  # noqa: E402
from service.routes import router  # noqa: E402
from src.logger import get_logger  # noqa: E402

logger = get_logger("qep_service")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # One JobManager per running app, created inside its event loop.
    app.state.jobs = JobManager.from_env()
    yield
    await app.state.jobs.shutdown()


app = FastAPI(title="QEP Service", docs_url=None, lifespan=lifespan)
app.include_router(router.api_router)


@app.get("/docs", include_in_schema=False)
def swagger_ui():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="QEP Service",
    )


@app.exception_handler(PipelineConfigError)
async def pipeline_config_handler(
    request: Request, exc: PipelineConfigError
) -> JSONResponse:
    """The request asked for an impossible slice — the caller's fault."""
    content: dict = {"error": str(exc)}
    if isinstance(exc, StepPreconditionError):
        content.update(step=exc.step, missing=exc.missing)
    return JSONResponse(status_code=422, content=content)


@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """
    Turn any unhandled error into a JSON body ServiceClient understands.

    The error type and message are returned to the caller on purpose —
    they're what a tester needs to debug a failed flow. The full
    traceback is logged server-side under the same trace_id. If you
    expose the service beyond a trusted network, consider returning
    only the trace_id (see "Running it safely" in the README).
    """
    trace_id = str(uuid.uuid4())
    logger.exception(
        "Unhandled error on %s %s (trace_id=%s)",
        request.method,
        request.url.path,
        trace_id,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": f"{type(exc).__name__}: {exc}",
            "trace_id": trace_id,
        },
    )


def main() -> None:
    port = int(os.environ.get("QEP_SERVICE_PORT", "5000"))
    reload = os.environ.get("RELOAD_APP", "false").lower() == "true"
    log_level = os.environ.get("LOG_LEVEL", "INFO").lower()
    logger.info(
        "QEP starting — env=%s port=%s reload=%s",
        os.environ.get("ENV", "dev"),
        port,
        reload,
    )
    run(
        "app:app",
        host="0.0.0.0",
        port=port,
        log_level=log_level,
        reload=reload,
    )


if __name__ == "__main__":
    main()
