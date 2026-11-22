import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.ansible_runner import AnsibleRunner


def completed(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class RecordingRun:
    def __init__(self, responses=None):
        self.calls = []
        self.inventories = []
        self.inventory_paths = []
        self.responses = responses or (lambda args: completed())

    def __call__(self, args):
        self.calls.append(list(args))
        if "--private-key" in args:
            inventory = Path(args[args.index("-i") + 1])
            self.inventory_paths.append(inventory)
            self.inventories.append(inventory.read_text(encoding="utf-8"))
        return self.responses(args)


def runner(run, timeout=0):
    return AnsibleRunner(
        playbook_dir="/srv/ansible",
        private_key="/root/.ssh/lab.pem",
        user="ubuntu",
        timeout=timeout,
        poll_interval=0,
        sleep=lambda _: None,
        run=run,
    )


def test_apply_runs_once_with_all_instances_in_the_inventory():
    run = RecordingRun()

    result = runner(run).apply(
        {"i-0001": "203.0.113.11", "i-0002": "203.0.113.12"}, {"nginx": {}}
    )

    assert result.returncode == 0
    assert len(run.calls) == 1
    first = run.calls[0]
    assert first[first.index("-i") + 1].endswith("inventory.ini")
    assert "ubuntu" == first[first.index("--user") + 1]
    assert "/root/.ssh/lab.pem" == first[first.index("--private-key") + 1]
    assert "/srv/ansible/site.yml" in first
    assert "i-0001 ansible_host=203.0.113.11" in run.inventories[0]
    assert "i-0002 ansible_host=203.0.113.12" in run.inventories[0]
    assert not run.inventory_paths[0].exists()


def test_apply_passes_the_profiles_as_extra_vars():
    run = RecordingRun()

    runner(run).apply({"i-0001": "203.0.113.11"}, {"nginx": {}})

    args = run.calls[0]
    extra = args[args.index("--extra-vars") + 1]
    assert json.loads(extra) == {"profiles": {"nginx": {}}}


def test_zero_is_the_only_success():
    run = RecordingRun(lambda args: completed(0, "ok=5 changed=2 unreachable=0 failed=0"))

    result = runner(run).apply({"i-0001": "203.0.113.11"}, {})

    assert result.returncode == 0


def test_a_non_zero_exit_is_a_group_failure():
    run = RecordingRun(lambda args: completed(2, "fatal: some task failed"))

    result = runner(run).apply({"i-0001": "203.0.113.11"}, {})

    assert result.returncode == 2
    assert "fatal" in result.stdout


def test_an_unreachable_host_is_reported_in_the_combined_output():
    run = RecordingRun(lambda args: completed(4, "UNREACHABLE! => ssh: connect to host timed out"))

    result = runner(run).apply({"i-0001": "203.0.113.11"}, {})

    assert result.returncode == 4
    assert "UNREACHABLE" in result.stdout


def test_a_missing_public_ip_fails_the_group_without_running_anything():
    run = RecordingRun()

    result = runner(run).apply({"i-0001": None}, {})

    assert result.returncode != 0
    assert "missing instance ID or public IP" in result.stderr
    assert run.calls == []


def test_an_empty_inventory_fails_without_running_ansible():
    run = RecordingRun()

    result = runner(run).apply({}, {})

    assert result.returncode != 0
    assert "no instances" in result.stderr
    assert run.calls == []


def test_wait_ready_retries_until_ssh_accepts():
    attempts = []

    def responses(args):
        attempts.append(args)
        if len(attempts) < 3:
            raise OSError("connection refused")
        return completed(0)

    runner(RecordingRun(responses), timeout=5).wait_ready(["203.0.113.11"])

    assert len(attempts) == 3


def test_wait_ready_times_out():
    def responses(args):
        raise OSError("connection refused")

    with pytest.raises(TimeoutError):
        runner(RecordingRun(responses), timeout=0).wait_ready(["203.0.113.11"])


def test_secrets_are_redacted_from_the_stored_output():
    run = RecordingRun(lambda args: completed(0, "using key s3cr3t-value"))

    result = runner(run).apply(
        {"i-0001": "203.0.113.11"}, {}, secrets=["s3cr3t-value"]
    )

    assert "s3cr3t-value" not in result.stdout
    assert "***" in result.stdout
