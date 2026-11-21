from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Group, Job
from app.services.joblog import log_line

STEPS = ("terraform init", "terraform plan", "terraform apply")


def run_provision_demo(session_factory: sessionmaker[Session], group_id: str) -> None:
    """Writes log lines for the job tests; the real pipeline writes the same shape."""
    with session_factory() as session:
        job = session.scalar(select(Job).where(Job.group_id == group_id, Job.type == "provision"))
        group = session.get(Group, group_id)
        job.status = "running"
        session.commit()

        log_line(session, job.id, f"provisioning group {group.name}")
        for name in STEPS:
            log_line(session, job.id, f"{name}: succeeded")

        job.status = "succeeded"
        job.finished_at = datetime.now(timezone.utc)
        group.status = "active"
        session.commit()
