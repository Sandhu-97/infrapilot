import json
from types import SimpleNamespace

import pytest

from app.services.ansible_runner import AnsibleRunner


def completed(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class RecordingRun:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = responses or (lambda args: completed())

    def __call__(self, args):
        self.calls.append(list(args))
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


def test_apply_runs_one_playbook_per_instance():
    run = RecordingRun()

    outcomes = runner(run).apply({"i-0001": "203.0.113.11", "i-0002": "203.0.113.12"}, {"nginx": {}})

    assert set(outcomes) == {"i-0001", "i-0002"}
    assert len(run.calls) == 2
    first = run.calls[0]
    assert "203.0.113.11," in first
    assert "ubuntu" == first[first.index("--user") + 1]
    assert "/root/.ssh/lab.pem" == first[first.index("--private-key") + 1]
    assert "/srv/ansible/site.yml" in first


def test_apply_passes_the_profiles_as_extra_vars():
    run = RecordingRun()

    runner(run).apply({"i-0001": "203.0.113.11"}, {"nginx": {"listen_port": 8081}})

    args = run.calls[0]
    extra = args[args.index("--extra-vars") + 1]
    assert json.loads(extra) == {"profiles": {"nginx": {"listen_port": 8081}}}


def test_zero_is_the_only_success():
    run = RecordingRun(lambda args: completed(0, "ok=5 changed=2 unreachable=0 failed=0"))

    outcomes = runner(run).apply({"i-0001": "203.0.113.11"}, {})

    assert outcomes["i-0001"].status == "succeeded"
    assert outcomes["i-0001"].exit_code == 0


def test_a_non_zero_exit_is_a_failure_even_for_two():
    run = RecordingRun(lambda args: completed(2, "fatal: some task failed"))

    outcomes = runner(run).apply({"i-0001": "203.0.113.11"}, {})

    assert outcomes["i-0001"].status == "failed"
    assert outcomes["i-0001"].exit_code == 2
    assert "fatal" in outcomes["i-0001"].output


def test_an_unreachable_host_records_the_reason():
    run = RecordingRun(lambda args: completed(4, "UNREACHABLE! => ssh: connect to host timed out"))

    outcomes = runner(run).apply({"i-0001": "203.0.113.11"}, {})

    assert outcomes["i-0001"].status == "failed"
    assert outcomes["i-0001"].reason is not None
    assert "unreachable" in outcomes["i-0001"].reason.lower()


def test_an_instance_without_a_public_ip_fails_without_running_anything():
    run = RecordingRun()

    outcomes = runner(run).apply({"i-0001": None}, {})

    assert outcomes["i-0001"].status == "failed"
    assert "no public IP" in outcomes["i-0001"].reason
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

    outcomes = runner(run).apply({"i-0001": "203.0.113.11"}, {}, secrets=["s3cr3t-value"])

    assert "s3cr3t-value" not in outcomes["i-0001"].output
    assert "***" in outcomes["i-0001"].output
