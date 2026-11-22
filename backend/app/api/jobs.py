from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import as_utc
from app.db import get_session
from app.models import Job

router = APIRouter()


def _job_dict(job: Job) -> dict:
    return {
        "id": job.id,
        "group_id": job.group_id,
        "type": job.type,
        "status": job.status,
        "log": job.log,
        "created_at": as_utc(job.created_at),
        "finished_at": as_utc(job.finished_at),
    }


@router.get("/jobs")
def list_jobs(session: Session = Depends(get_session)) -> list[dict]:
    jobs = session.scalars(select(Job).order_by(Job.created_at.desc())).all()
    return [_job_dict(job) for job in jobs]


@router.get("/jobs/{job_id}")
def get_job(job_id: str, session: Session = Depends(get_session)) -> dict:
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return _job_dict(job)
