import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api import as_utc
from app.db import get_session
from app.models import Group, Instance, Job
from app.schemas import DestroyRequest, GroupCreate
from app.services import aws as aws_module
from app.services.guardrails import validate_group

router = APIRouter()

ACTIVE_STATUSES = ("queued", "running")


def _invalid(field: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail={"field": field, "message": message},
    )


def _instance_dict(instance: Instance) -> dict:
    return {
        "id": instance.id,
        "ordinal": instance.ordinal,
        "state": instance.state,
        "instance_id": instance.ec2_instance_id,
        "private_ip": instance.private_ip,
        "public_ip": instance.public_ip,
        "last_result": None
        if instance.last_status is None
        else {
            "status": instance.last_status,
            "exit_code": instance.last_exit_code,
            "output": instance.last_output,
            "reason": instance.last_reason,
        },
    }


def _group_summary(group: Group) -> dict:
    return {
        "id": group.id,
        "name": group.name,
        "status": group.status,
        "instance_count": group.instance_count,
        "created_at": as_utc(group.created_at),
    }


def _get_group(session: Session, group_id: str) -> Group:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="group not found")
    return group


def _active_job(session: Session, group_id: str) -> Job | None:
    return session.scalar(
        select(Job)
        .where(Job.group_id == group_id, Job.status.in_(ACTIVE_STATUSES))
        .order_by(Job.created_at.desc())
    )


@router.post("/groups", status_code=status.HTTP_201_CREATED)
def create_group(
    body: GroupCreate, request: Request, session: Session = Depends(get_session)
) -> dict:
    problem = validate_group(body)
    if problem is not None:
        raise _invalid(*problem)

    if session.scalar(select(Group).where(Group.name == body.name)) is not None:
        raise _invalid("name", "a group with this name already exists")

    group_id = str(uuid.uuid4())
    group = Group(
        id=group_id,
        name=body.name,
        instance_type=body.instance_type,
        instance_count=body.instance_count,
        volume_gb=body.volume_gb,
        inbound_rules=[rule.model_dump() for rule in body.inbound_rules],
        profiles=body.profiles,
        status="provisioning",
        created_at=datetime.now(timezone.utc),
    )
    session.add(group)

    for ordinal in range(1, body.instance_count + 1):
        session.add(Instance(id=str(uuid.uuid4()), group_id=group_id, ordinal=ordinal))

    job = Job(
        id=str(uuid.uuid4()),
        group_id=group_id,
        type="provision",
        status="queued",
        created_at=datetime.now(timezone.utc),
    )
    session.add(job)
    session.commit()

    request.app.state.enqueue("provision_group", group_id)

    return {"id": group_id, "job_id": job.id}


@router.get("/groups")
def list_groups(session: Session = Depends(get_session)) -> list[dict]:
    groups = session.scalars(select(Group).order_by(Group.created_at.desc())).all()
    return [_group_summary(group) for group in groups]


@router.get("/groups/{group_id}")
def get_group(group_id: str, session: Session = Depends(get_session)) -> dict:
    return _group_detail(session, _get_group(session, group_id))


def _group_detail(session: Session, group: Group) -> dict:
    latest_job = session.scalar(
        select(Job).where(Job.group_id == group.id).order_by(Job.created_at.desc())
    )
    return {
        **_group_summary(group),
        "latest_job_id": latest_job.id if latest_job else None,
        "instance_type": group.instance_type,
        "volume_gb": group.volume_gb,
        "inbound_rules": group.inbound_rules,
        "profiles": group.profiles,
        "instances": [_instance_dict(instance) for instance in group.instances],
    }


@router.post("/groups/{group_id}/rerun", status_code=status.HTTP_202_ACCEPTED)
def rerun_group(
    group_id: str, request: Request, session: Session = Depends(get_session)
) -> dict:
    _get_group(session, group_id)

    active = _active_job(session, group_id)
    if active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"job_id": active.id, "message": "the group already has an active job"},
        )

    job = Job(
        id=str(uuid.uuid4()),
        group_id=group_id,
        type="rerun",
        status="queued",
        created_at=datetime.now(timezone.utc),
    )
    session.add(job)
    session.commit()

    request.app.state.enqueue("rerun_ansible", group_id)

    return {"job_id": job.id}


@router.post("/groups/{group_id}/destroy", status_code=status.HTTP_202_ACCEPTED)
def destroy_group(
    group_id: str,
    body: DestroyRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> dict:
    group = _get_group(session, group_id)

    if body.name != group.name:
        raise _invalid("name", "the typed name does not match the group name")

    active = _active_job(session, group_id)
    if active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"job_id": active.id, "message": "the group already has an active job"},
        )

    group.status = "destroying"
    job = Job(
        id=str(uuid.uuid4()),
        group_id=group_id,
        type="destroy",
        status="queued",
        created_at=datetime.now(timezone.utc),
    )
    session.add(job)
    session.commit()

    request.app.state.enqueue("destroy_group", group_id)

    return {"job_id": job.id}


@router.post("/groups/{group_id}/refresh")
def refresh_group(
    group_id: str, request: Request, session: Session = Depends(get_session)
) -> dict:
    group = _get_group(session, group_id)
    instance_ids = [
        instance.ec2_instance_id for instance in group.instances if instance.ec2_instance_id
    ]
    described = aws_module.describe_instances(request.app.state.settings, instance_ids)

    for instance in group.instances:
        if not instance.ec2_instance_id:
            continue
        current = described.get(instance.ec2_instance_id)
        if current is None:
            instance.state = "unknown"
            instance.public_ip = None
            instance.private_ip = None
            continue
        instance.state = current["state"]
        instance.public_ip = current["public_ip"]
        instance.private_ip = current["private_ip"]

    session.commit()
    return _group_detail(session, group)
