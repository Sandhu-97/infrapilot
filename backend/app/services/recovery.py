from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Group, Job
from app.services.joblog import log_line

GROUP_STATUS_AFTER_FAILURE = {
    "provision": "failed",
    "rerun": "active",
    "destroy": "active",
}


def _fail(session: Session, job: Job, message: str) -> None:
    job.status = "failed"
    job.finished_at = datetime.now(timezone.utc)

    group = session.get(Group, job.group_id)
    if group is not None and group.status != "destroyed":
        group.status = GROUP_STATUS_AFTER_FAILURE.get(job.type, "failed")

    log_line(session, job.id, message)


def fail_latest_active(
    session_factory: sessionmaker[Session], group_id: str, job_type: str, message: str
) -> bool:
    with session_factory() as session:
        job = session.scalar(
            select(Job)
            .where(
                Job.group_id == group_id,
                Job.type == job_type,
                Job.status.in_(("queued", "running")),
            )
            .order_by(Job.created_at.desc())
        )
        if job is None:
            return False
        _fail(session, job, message)
        return True


def fail_all_active(
    session_factory: sessionmaker[Session],
    message: str = "job interrupted by an application restart",
) -> int:
    with session_factory() as session:
        jobs = session.scalars(
            select(Job).where(Job.status.in_(("queued", "running")))
        ).all()
        for job in jobs:
            _fail(session, job, message)
        return len(jobs)
