from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.catalog import router as catalog_router
from app.api.groups import router as groups_router
from app.api.jobs import router as jobs_router
from app.config import (
    ALLOWED_INSTANCE_TYPES,
    INSTANCE_COUNT_MAX,
    INSTANCE_COUNT_MIN,
    VOLUME_GB_MAX,
    VOLUME_GB_MIN,
    Settings,
)
from app.db import make_engine, make_session_factory
from app.models import Base
from app.services.ansible_runner import AnsibleRunner
from app.services.pipelines import destroy_group, provision_group, rerun_group
from app.services.recovery import fail_latest_active
from app.services.runner import TASK_JOB_TYPES, JobRunner


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    ansible = AnsibleRunner(
        playbook_dir=settings.ansible_playbook_dir,
        private_key=settings.ssh_private_key,
        user=settings.ssh_user,
    )

    def on_failure(task_name: str, group_id: str) -> None:
        fail_latest_active(
            session_factory,
            group_id,
            TASK_JOB_TYPES[task_name],
            f"{task_name} failed unexpectedly",
        )

    runner = JobRunner(
        {
            "provision_group": lambda group_id: provision_group(
                session_factory, settings, group_id, ansible=ansible
            ),
            "rerun_ansible": lambda group_id: rerun_group(
                session_factory, settings, group_id, ansible=ansible
            ),
            "destroy_group": lambda group_id: destroy_group(session_factory, settings, group_id),
        },
        on_failure=on_failure,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(engine)
        # shortcut: restart leaves jobs queued/running; restore the startup sweep for recovery.
        runner.start()
        try:
            yield
        finally:
            runner.stop()

    app = FastAPI(title="InfraPilot", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.runner = runner
    app.state.enqueue = runner.submit
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(catalog_router, prefix="/api")
    app.include_router(groups_router, prefix="/api")
    app.include_router(jobs_router, prefix="/api")

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        error = exc.errors()[0]
        location = [str(part) for part in error["loc"] if part != "body"]
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "field": ".".join(location) or "body",
                    "message": error["msg"],
                }
            },
        )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config")
    def config() -> dict:
        return {
            "region": settings.aws_region,
            "allowed_instance_types": list(ALLOWED_INSTANCE_TYPES),
            "instance_count": {"min": INSTANCE_COUNT_MIN, "max": INSTANCE_COUNT_MAX},
            "volume_gb": {"min": VOLUME_GB_MIN, "max": VOLUME_GB_MAX},
        }

    return app


app = create_app()
