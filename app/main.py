from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.datasets import router as datasets_router
from app.core.config import Settings
from app.core.errors import ApplicationError
from app.core.logging import configure_logging
from app.core.middleware import DatasetUploadLimitMiddleware
from app.repositories.datasets import InMemoryDatasetRepository
from app.services.datasets import DatasetService
from app.storage.local import LocalDatasetStorage


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        configure_logging(settings.log_level)
        yield

    app = FastAPI(title="Intelligent Sales Analytics Platform", version="0.2.0", lifespan=lifespan)
    app.state.dataset_service = DatasetService(
        InMemoryDatasetRepository(),
        LocalDatasetStorage(
            settings.storage_dir,
            settings.max_upload_bytes,
            settings.upload_chunk_bytes,
        ),
    )
    app.add_middleware(DatasetUploadLimitMiddleware, max_body_bytes=settings.max_request_bytes)

    @app.exception_handler(ApplicationError)
    async def application_error_handler(_: Request, exc: ApplicationError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": {"code": exc.code, "message": exc.message}},
        )

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(datasets_router, prefix="/api/v1")
    return app


app = create_app()
