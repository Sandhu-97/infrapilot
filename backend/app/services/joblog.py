from sqlalchemy.orm import Session

from app.models import Job


def log_line(session: Session, job_id: str, message: str) -> None:
    """Append one line to the job's log and commit, so a poller sees it immediately."""
    job = session.get(Job, job_id)
    job.log = (job.log or "") + message.rstrip("\n") + "\n"
    session.commit()
