import json
from types import SimpleNamespace

import pytest

from app.services.pipelines import provision_group, rerun_group
from tests.test_groups_api import payload


def completed(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class FakeTerraform:
    def __init__(self, workdir, fail_on=None, outputs=None):
        self.workdir = workdir
        self.fail_on = fail_on
        self.calls = []
        self.outputs = outputs or {
            "instance_ids": ["i-0001", "i-0002"],
            "private_ips": ["10.0.1.11", "10.0.1.12"],
            "public_ips": ["203.0.113.11", "203.0.113.12"],
        }

    def plan_text(self):
        return "Plan: 3 to add, 0 to change, 0 to destroy."

    def _do(self, command, args):
        self.calls.append(list(args))
        if self.fail_on == command:
            return completed(1, "", f"{command} exploded")
        if command == "plan":
            return completed(0, self.plan_text())
        if command == "output":
            return completed(0, json.dumps(self.outputs))
        return completed(0, "")

    def init(self, *, bucket, region, key):
        return self._do("init", ["init", f"bucket={bucket}", f"region={region}", f"key={key}"])

    def plan(self, *, plan_file, variables):
        return self._do("plan", ["plan", "-var-file", "vars.tfvars.json", "-out", str(plan_file)])

    def apply(self, plan_file):
        return self._do("apply", ["apply", str(plan_file)])

    def destroy_plan(self, *, plan_file, variables):
        return self._do(
            "plan", ["plan", "-destroy", "-var-file", "vars.tfvars.json", "-out", str(plan_file)]
        )

    def output(self):
        self.calls.append(["output", "-json"])
        if self.fail_on == "output":
            raise RuntimeError("output failed")
        return self.outputs

    def call(self, command):
        return next(call for call in self.calls if call[0] == command)


class FakeAnsible:
    def __init__(self, codes=None, raise_timeout=False, output="ok=6 changed=4 unreachable=0 failed=0"):
        self.codes = codes or {}
        self.raise_timeout = raise_timeout
        self.output = output
        self.waited_for = None
        self.applied = None
        self.profiles = None

    def wait_ready(self, hosts):
        self.waited_for = list(hosts)
        if self.raise_timeout:
            raise TimeoutError("instances never accepted SSH")

    def apply(self, hosts_by_instance, profiles, secrets=()):
        self.applied = dict(hosts_by_instance)
        self.profiles = profiles
        return {
            instance_id: SimpleNamespace(
                status="succeeded" if self.codes.get(instance_id, 0) == 0 else "failed",
                exit_code=self.codes.get(instance_id, 0),
                output=self.output,
                reason=None,
            )
            for instance_id in hosts_by_instance
        }


def make_provision(app, client, terraform, ansible, workspace_root):
    created = client.post("/api/groups", json=payload()).json()

    provision_group(
        app.state.session_factory,
        app.state.settings,
        created["id"],
        terraform_factory=lambda workdir: terraform,
        ansible=ansible,
        source_dir=workspace_root.parent / "source",
        workspace_root=workspace_root,
    )
    return created


@pytest.fixture()
def workspace(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "main.tf").write_text("# placeholder\n", encoding="utf-8")
    return source


def test_provision_runs_a_saved_plan_then_ansible_and_logs_every_step(
    app, client, tmp_path, workspace
):
    terraform = FakeTerraform(workspace)
    ansible = FakeAnsible()
    created = make_provision(app, client, terraform, ansible, tmp_path / "work")

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    log = job["log"]

    assert job["status"] == "succeeded"
    for line in (
        "provisioning group lab",
        "terraform init: succeeded",
        "terraform plan: succeeded",
        "Plan: 3 to add",
        "terraform apply: succeeded",
        "wait for SSH: succeeded",
        "ansible: succeeded",
    ):
        assert line in log

    init = terraform.call("init")
    assert f"key=groups/{created['id']}/terraform.tfstate" in init
    assert "bucket=infrapilot-state-test" in init

    plan = terraform.call("plan")
    plan_file = plan[plan.index("-out") + 1]
    assert terraform.call("apply")[-1] == plan_file

    group = client.get(f"/api/groups/{created['id']}").json()
    assert [instance["instance_id"] for instance in group["instances"]] == ["i-0001", "i-0002"]
    assert group["status"] == "active"
    assert ansible.waited_for == ["203.0.113.11", "203.0.113.12"]
    assert ansible.applied == {"i-0001": "203.0.113.11", "i-0002": "203.0.113.12"}
    assert [instance["last_result"]["status"] for instance in group["instances"]] == [
        "succeeded",
        "succeeded",
    ]


def test_a_terraform_failure_stops_the_log_before_the_ssh_step(
    app, client, tmp_path, workspace
):
    terraform = FakeTerraform(workspace, fail_on="apply")
    ansible = FakeAnsible()

    created = make_provision(app, client, terraform, ansible, tmp_path / "work")

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    assert job["status"] == "failed"
    assert "terraform init: succeeded" in job["log"]
    assert "terraform apply: failed" in job["log"]
    assert "wait for SSH" not in job["log"]
    assert ansible.waited_for is None

    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "failed"


def test_a_failed_ansible_run_keeps_the_group_with_per_instance_results(
    app, client, tmp_path, workspace
):
    terraform = FakeTerraform(workspace)
    ansible = FakeAnsible(codes={"i-0002": 2})

    created = make_provision(app, client, terraform, ansible, tmp_path / "work")

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    assert job["status"] == "failed"
    assert "ansible: failed" in job["log"]

    group = client.get(f"/api/groups/{created['id']}").json()
    assert group["status"] == "active"
    assert [instance["last_result"]["status"] for instance in group["instances"]] == [
        "succeeded",
        "failed",
    ]


def test_ansible_exit_code_two_is_a_failure(app, client, tmp_path, workspace):
    terraform = FakeTerraform(workspace)

    created = make_provision(app, client, terraform, FakeAnsible(codes={"i-0001": 2}), tmp_path / "work")

    assert client.get(f"/api/jobs/{created['job_id']}").json()["status"] == "failed"


def test_waiting_for_ssh_times_out_and_skips_ansible(app, client, tmp_path, workspace):
    terraform = FakeTerraform(workspace)
    ansible = FakeAnsible(raise_timeout=True)

    created = make_provision(app, client, terraform, ansible, tmp_path / "work")

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    assert job["status"] == "failed"
    assert "wait for SSH: failed" in job["log"]
    assert "ansible: skipped" in job["log"]
    assert ansible.applied is None


def test_rerun_records_a_new_result_for_every_instance(app, client, tmp_path, workspace):
    terraform = FakeTerraform(workspace)
    created = make_provision(
        app, client, terraform, FakeAnsible(codes={"i-0002": 2}), tmp_path / "work"
    )

    rerun_group(
        app.state.session_factory,
        app.state.settings,
        created["id"],
        ansible=FakeAnsible(),
    )

    group = client.get(f"/api/groups/{created['id']}").json()
    assert [instance["last_result"]["status"] for instance in group["instances"]] == [
        "succeeded",
        "succeeded",
    ]
    assert group["status"] == "active"

    jobs = client.get("/api/jobs").json()
    assert [job["type"] for job in jobs] == ["rerun", "provision"]
