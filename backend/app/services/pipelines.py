import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.models import Group, Instance, Job
from app.services.ansible_runner import AnsibleRunner
from app.services.joblog import log_line
from app.services.terraform_runner import TerraformRunner


class _StepFailed(Exception):
    def __init__(self, group_status: str):
        super().__init__(group_status)
        self.group_status = group_status


def _now() -> datetime:
    return datetime.now(timezone.utc)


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
        job = Job(
            id=str(uuid.uuid4()),
            group_id=group_id,
            type=job_type,
            status="queued",
            created_at=_now(),
        )
        session.add(job)
        session.commit()
    return job


def _log_output(session: Session, job: Job, text: str) -> None:
    for line in (text or "").splitlines():
        if line.strip():
            log_line(session, job.id, line.rstrip())


def _variables(group: Group, settings: Settings) -> dict:
    return {
        "region": settings.aws_region,
        "group_id": group.id,
        "instance_count": group.instance_count,
        "instance_type": group.instance_type,
        "volume_gb": group.volume_gb,
        "inbound_rules": group.inbound_rules,
        "vpc_id": settings.vpc_id,
        "subnet_id": settings.subnet_id,
        "key_pair_name": settings.key_pair_name,
    }


def _fail(session: Session, job: Job, group: Group, group_status: str) -> None:
    log_line(session, job.id, "job failed")
    job.status = "failed"
    job.finished_at = _now()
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

    return factory(Path(settings.terraform_dir) / "root"), state_path


def provision_group(
    session_factory: sessionmaker[Session],
    settings: Settings,
    group_id: str,
    *,
    terraform_factory=None,
    ansible=None,
    secrets=(),
) -> None:
    ansible = ansible or _default_ansible(settings)
    terraform, state_path = _terraform(settings, group_id, terraform_factory)

    with session_factory() as session:
        group = session.get(Group, group_id)
        job = _job(session, group_id, "provision")
        job.status = "running"
        session.commit()
        log_line(session, job.id, f"provisioning group {group.name}")

        variables = _variables(group, settings)

        try:
            _step(
                session,
                job,
                "terraform init",
                lambda: terraform.init(state_path=str(state_path)),
            )

            _step(
                session,
                job,
                "terraform apply",
                lambda: terraform.apply(variables=variables),
            )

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
                _fail(session, job, group, "active")
                return
            log_line(session, job.id, "wait for SSH: succeeded")

            outcomes = ansible.apply(
                {instance.ec2_instance_id: instance.public_ip for instance in instances},
                group.profiles,
                secrets=secrets,
            )
            succeeded = _store_outcomes(session, job, instances, outcomes)
            log_line(session, job.id, "ansible: succeeded" if succeeded else "ansible: failed")
        except _StepFailed as failure:
            _fail(session, job, group, failure.group_status)
            return

        log_line(
            session, job.id, "provisioning complete" if succeeded else "ansible reported failures"
        )
        job.status = "succeeded" if succeeded else "failed"
        job.finished_at = _now()
        group.status = "active"
        session.commit()


def rerun_group(
    session_factory: sessionmaker[Session],
    settings: Settings,
    group_id: str,
    *,
    ansible=None,
    secrets=(),
) -> None:
    ansible = ansible or _default_ansible(settings)

    with session_factory() as session:
        group = session.get(Group, group_id)
        job = _job(session, group_id, "rerun")
        job.status = "running"
        session.commit()
        log_line(session, job.id, f"re-running ansible for group {group.name}")

        instances = [instance for instance in group.instances if instance.ec2_instance_id]
        if not instances:
            log_line(session, job.id, "no provisioned instances to configure")
            _fail(session, job, group, "active")
            return

        outcomes = ansible.apply(
            {instance.ec2_instance_id: instance.public_ip for instance in instances},
            group.profiles,
            secrets=secrets,
        )
        succeeded = _store_outcomes(session, job, instances, outcomes)
        log_line(session, job.id, "ansible: succeeded" if succeeded else "ansible: failed")

        log_line(session, job.id, "re-run complete" if succeeded else "ansible reported failures")
        job.status = "succeeded" if succeeded else "failed"
        job.finished_at = _now()
        group.status = "active"
        session.commit()


def destroy_group(
    session_factory: sessionmaker[Session],
    settings: Settings,
    group_id: str,
    *,
    terraform_factory=None,
) -> None:
    terraform, state_path = _terraform(settings, group_id, terraform_factory)

    with session_factory() as session:
        group = session.get(Group, group_id)
        job = _job(session, group_id, "destroy")
        job.status = "running"
        group.status = "destroying"
        session.commit()
        log_line(session, job.id, f"destroying group {group.name}")

        variables = _variables(group, settings)

        try:
            _step(
                session,
                job,
                "terraform init",
                lambda: terraform.init(state_path=str(state_path)),
            )

            _step(
                session,
                job,
                "terraform apply",
                lambda: terraform.destroy(variables=variables),
            )
        except _StepFailed:
            log_line(session, job.id, "destroy failed; the group can be destroyed again")
            _fail(session, job, group, "active")
            return

        for instance in group.instances:
            instance.state = "terminated"
        group.status = "destroyed"
        job.status = "succeeded"
        job.finished_at = _now()
        log_line(session, job.id, "group destroyed")
        session.commit()


def _default_ansible(settings: Settings) -> AnsibleRunner:
    return AnsibleRunner(
        playbook_dir=settings.ansible_playbook_dir,
        private_key=settings.ssh_private_key,
        user=settings.ssh_user,
    )


def _step(session: Session, job: Job, name: str, call) -> None:
    result = call()
    _log_output(session, job, getattr(result, "stdout", "") or "")
    _log_output(session, job, getattr(result, "stderr", "") or "")
    if result.returncode != 0:
        log_line(session, job.id, f"{name}: failed")
        raise _StepFailed("failed")
    log_line(session, job.id, f"{name}: succeeded")


def _sync_instances(instances, outputs: dict, session: Session) -> None:
    instance_ids = outputs.get("instance_ids") or []
    private_ips = outputs.get("private_ips") or []
    public_ips = outputs.get("public_ips") or []
    for index, instance in enumerate(instances):
        instance.ec2_instance_id = instance_ids[index] if index < len(instance_ids) else None
        instance.private_ip = private_ips[index] if index < len(private_ips) else None
        instance.public_ip = public_ips[index] if index < len(public_ips) else None
        instance.state = "running"
    session.commit()


def _store_outcomes(session: Session, job: Job, instances, outcomes) -> bool:
    all_succeeded = True
    for instance in instances:
        outcome = outcomes.get(instance.ec2_instance_id)
        if outcome is None:
            all_succeeded = False
            instance.last_status = "failed"
            instance.last_exit_code = None
            instance.last_output = ""
            instance.last_reason = "no result recorded for this instance"
            log_line(session, job.id, f"instance {instance.ordinal}: failed")
            continue

        if outcome.status != "succeeded":
            all_succeeded = False
        instance.last_status = outcome.status
        instance.last_exit_code = outcome.exit_code
        instance.last_output = outcome.output
        instance.last_reason = outcome.reason
        log_line(session, job.id, f"instance {instance.ordinal}: {outcome.status}")
    session.commit()
    return all_succeeded
