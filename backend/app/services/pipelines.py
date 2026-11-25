from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.models import Group, Instance, Job
from app.services.terraform_runner import TerraformRunner


def log_line(session: Session, job_id: str, message: str) -> None:
    """Append one line to the job's log and commit, so a poller sees it immediately."""
    job = session.get(Job, job_id)
    job.log = (job.log or "") + message.rstrip("\n") + "\n"
    session.commit()


GROUP_STATUS_AFTER_FAILURE = {
    "provision": "failed",
    "rerun": "active",
    "destroy": "active",
}


def fail_latest_active(
    session_factory: sessionmaker[Session], group_id: str, job_type: str, message: str
) -> bool:
    """Mark the group's newest queued/running job of this type as failed."""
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

        job.status = "failed"
        group = session.get(Group, job.group_id)
        if group is not None and group.status != "destroyed":
            group.status = GROUP_STATUS_AFTER_FAILURE.get(job.type, "failed")
        log_line(session, job.id, message)
        return True


def _state_path(settings: Settings, group_id: str) -> Path:
    """Terraform state lives on the data volume, one file per group."""
    path = Path(settings.state_dir) / "groups" / group_id / "terraform.tfstate"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _job(session: Session, group_id: str, job_type: str) -> Job:
    job = session.scalar(
        select(Job)
        .where(Job.group_id == group_id, Job.type == job_type)
        .order_by(Job.created_at.desc())
    )
    if job is None:
        raise RuntimeError(f"{job_type} job must be created before starting the pipeline")
    return job


def _log_output(session: Session, job: Job, text: str) -> None:
    for line in (text or "").splitlines():
        if line.strip():
            log_line(session, job.id, line.rstrip())


def _apply_profiles(session: Session, job: Job, ansible, instances, profiles) -> bool:
    result = ansible.apply(
        {instance.ec2_instance_id: instance.public_ip for instance in instances},
        profiles,
    )
    _log_output(session, job, result.stdout)
    _log_output(session, job, result.stderr)
    succeeded = result.returncode == 0
    log_line(session, job.id, f"ansible: {'succeeded' if succeeded else 'failed'}")
    return succeeded


def _variables(group: Group, settings: Settings) -> dict:
    return {
        "region": settings.aws_region,
        "group_id": group.id,
        "group_name": group.name,
        "instance_count": group.instance_count,
        "instance_type": group.instance_type,
        "volume_gb": group.volume_gb,
        "inbound_rules": group.inbound_rules,
        "vpc_id": settings.vpc_id,
        "subnet_id": settings.subnet_id,
        "key_pair_name": settings.key_pair_name,
    }


def _start(session: Session, group_id: str, job_type: str):
    group = session.get(Group, group_id)
    job = _job(session, group_id, job_type)
    job.status = "running"
    session.commit()
    return group, job


def _finish(
    session: Session,
    job: Job,
    group: Group,
    *,
    job_status: str,
    group_status: str,
    message: str,
) -> None:
    log_line(session, job.id, message)
    job.status = job_status
    group.status = group_status
    session.commit()


def _terraform(settings: Settings, group_id: str, factory=None):
    """Terraform runs from the image; state and data dirs are per group on the volume."""
    state_path = _state_path(settings, group_id)
    data_dir = state_path.parent / "tfdata"
    data_dir.mkdir(parents=True, exist_ok=True)
    plugin_cache = Path(settings.state_dir) / "tf-plugins"
    plugin_cache.mkdir(parents=True, exist_ok=True)

    if factory is None:
        factory = lambda cwd: TerraformRunner(
            cwd,
            env={"TF_DATA_DIR": str(data_dir), "TF_PLUGIN_CACHE_DIR": str(plugin_cache)},
            variables_file=state_path.parent / "infrapilot.tfvars.json",
        )

    return factory(Path(settings.terraform_dir)), state_path


def provision_group(
    session_factory: sessionmaker[Session],
    settings: Settings,
    group_id: str,
    *,
    terraform_factory=None,
    ansible,
) -> None:
    terraform, state_path = _terraform(settings, group_id, terraform_factory)

    with session_factory() as session:
        group, job = _start(session, group_id, "provision")
        log_line(session, job.id, f"provisioning group {group.name}")

        variables = _variables(group, settings)

        if not _step(
            session, job, "terraform init", lambda: terraform.init(state_path=str(state_path))
        ):
            _finish(
                session, job, group, job_status="failed", group_status="failed", message="job failed"
            )
            return
        if not _step(
            session, job, "terraform apply", lambda: terraform.apply(variables=variables)
        ):
            _finish(
                session, job, group, job_status="failed", group_status="failed", message="job failed"
            )
            return

        instances = session.scalars(
            select(Instance).where(Instance.group_id == group_id).order_by(Instance.ordinal)
        ).all()
        _sync_instances(instances, terraform.output(), session)

        hosts = [instance.public_ip for instance in instances]
        try:
            ansible.wait_ready(hosts)
        except TimeoutError as error:
            log_line(session, job.id, f"wait for SSH: failed: {error}")
            log_line(session, job.id, "ansible: skipped")
            _finish(
                session, job, group, job_status="failed", group_status="active", message="job failed"
            )
            return
        log_line(session, job.id, "wait for SSH: succeeded")

        succeeded = _apply_profiles(session, job, ansible, instances, group.profiles)

        _finish(
            session,
            job,
            group,
            job_status="succeeded" if succeeded else "failed",
            group_status="active",
            message="provisioning complete" if succeeded else "ansible reported failures",
        )


def rerun_group(
    session_factory: sessionmaker[Session],
    settings: Settings,
    group_id: str,
    *,
    ansible,
) -> None:
    with session_factory() as session:
        group, job = _start(session, group_id, "rerun")
        log_line(session, job.id, f"re-running ansible for group {group.name}")

        instances = [instance for instance in group.instances if instance.ec2_instance_id]
        if not instances:
            log_line(session, job.id, "no provisioned instances to configure")
            _finish(
                session, job, group, job_status="failed", group_status="active", message="job failed"
            )
            return

        succeeded = _apply_profiles(session, job, ansible, instances, group.profiles)

        _finish(
            session,
            job,
            group,
            job_status="succeeded" if succeeded else "failed",
            group_status="active",
            message="re-run complete" if succeeded else "ansible reported failures",
        )


def destroy_group(
    session_factory: sessionmaker[Session],
    settings: Settings,
    group_id: str,
    *,
    terraform_factory=None,
) -> None:
    terraform, state_path = _terraform(settings, group_id, terraform_factory)

    with session_factory() as session:
        group, job = _start(session, group_id, "destroy")
        group.status = "destroying"
        log_line(session, job.id, f"destroying group {group.name}")

        variables = _variables(group, settings)

        if not _step(
            session, job, "terraform init", lambda: terraform.init(state_path=str(state_path))
        ):
            log_line(session, job.id, "destroy failed; the group can be destroyed again")
            _finish(
                session, job, group, job_status="failed", group_status="active", message="job failed"
            )
            return
        if not _step(
            session, job, "terraform apply", lambda: terraform.destroy(variables=variables)
        ):
            log_line(session, job.id, "destroy failed; the group can be destroyed again")
            _finish(
                session, job, group, job_status="failed", group_status="active", message="job failed"
            )
            return

        for instance in group.instances:
            instance.state = "terminated"
        _finish(
            session,
            job,
            group,
            job_status="succeeded",
            group_status="destroyed",
            message="group destroyed",
        )


def _step(session: Session, job: Job, name: str, call) -> bool:
    result = call()
    _log_output(session, job, getattr(result, "stdout", "") or "")
    _log_output(session, job, getattr(result, "stderr", "") or "")
    if result.returncode != 0:
        log_line(session, job.id, f"{name}: failed")
        return False
    log_line(session, job.id, f"{name}: succeeded")
    return True


def _sync_instances(instances, outputs: dict, session: Session) -> None:
    instance_ids = outputs.get("instance_ids") or []
    public_ips = outputs.get("public_ips") or []
    for index, instance in enumerate(instances):
        instance.ec2_instance_id = instance_ids[index] if index < len(instance_ids) else None
        instance.public_ip = public_ips[index] if index < len(public_ips) else None
        instance.state = "running"
    session.commit()
