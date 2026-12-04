"""FastAPI application entrypoint for Yubi Voice Agent Safety & Invariant Verification."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from scripts.seed_sample_data import seed_if_empty
from src.api import (
    analytics_router,
    audit_router,
    evaluations_router,
    policies_router,
    reviews_router,
)
from src.config import get_settings
from src.database.session import SessionLocal, init_db
from src.evaluation.pipeline import EvaluationPipeline
from src.policies.repository import PolicyRepository


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    with SessionLocal() as db:
        PolicyRepository.ensure_default_policies(db)
    app.state.pipeline = EvaluationPipeline(settings=settings)
    if settings.seed_sample_data_on_startup:
        await seed_if_empty()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Continuous safety auditing and invariant verification framework for autonomous "
            "voice agents operating at enterprise financial scale."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    def health():
        return {
            "status": "ok",
            "service": settings.app_name,
            "llm_enabled": settings.llm_enabled,
            "llm_configured": bool(settings.llm_api_key.strip()),
            "max_concurrent_evaluations": settings.max_concurrent_evaluations,
        }

    api_prefix = "/api/v1"
    app.include_router(evaluations_router, prefix=api_prefix)
    app.include_router(policies_router, prefix=api_prefix)
    app.include_router(reviews_router, prefix=api_prefix)
    app.include_router(analytics_router, prefix=api_prefix)
    app.include_router(audit_router, prefix=api_prefix)

    # Serve built React SPA if frontend/dist exists
    frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if frontend_dist.exists() and (frontend_dist / "index.html").exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path in {"docs", "redoc", "openapi.json", "health"}:
                raise HTTPException(status_code=404, detail="Not found")
            candidate = frontend_dist / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(frontend_dist / "index.html"))

    return app


app = create_app()
