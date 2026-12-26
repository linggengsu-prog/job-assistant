from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import PROJECT_ROOT, settings
from app.db import init_db
from app.errors import register_exception_handlers
from app.routers import (
    agent,
    analyses,
    auto_collect,
    boss,
    companies,
    data,
    deliveries,
    health,
    jobs,
    overview,
    profile,
    recalibrate,
    resume_versions,
    resumes,
    settings as settings_router,
    tasks,
)
from app.services.auto_collector import auto_collector


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    if settings.demo_mode:
        from app.services.demo_seed import seed_demo_database

        seed_demo_database()
        yield
        return
    auto_collector.start()
    try:
        yield
    finally:
        await auto_collector.stop()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(health.router, prefix="/api")
app.include_router(boss.router, prefix="/api")
app.include_router(overview.router, prefix="/api")
app.include_router(profile.router, prefix="/api")
app.include_router(settings_router.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(resumes.router, prefix="/api")
app.include_router(resume_versions.router, prefix="/api")
app.include_router(deliveries.router, prefix="/api")
app.include_router(companies.router, prefix="/api")
app.include_router(analyses.router, prefix="/api")
app.include_router(agent.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(data.router, prefix="/api")
app.include_router(auto_collect.router, prefix="/api")
app.include_router(recalibrate.router, prefix="/api")

# 单进程托管构建后的前端工作台（供桌面快捷方式直接打开 http://127.0.0.1:8000）
_FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_frontend_root() -> FileResponse:
        return FileResponse(str(_FRONTEND_DIST / "index.html"))

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise StarletteHTTPException(status_code=404, detail="Not Found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if (
            candidate.is_file()
            and _FRONTEND_DIST.resolve() in candidate.parents
        ):
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
