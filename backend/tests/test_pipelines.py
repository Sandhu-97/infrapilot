import json
from types import SimpleNamespace

from app.services.pipelines import provision_group, rerun_group
from tests.test_groups_api import payload


def completed(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class FakeTerraform:
    def __init__(self, fail_on=None, outputs=None):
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
        if command == "output":
            return completed(0, json.dumps(self.outputs))
        if command == "apply":
            return completed(0, self.plan_text())
        return completed(0, "")

    def init(self, *, state_path):
        return self._do("init", ["init", f"path={state_path}"])

    def apply(self, *, variables):
        return self._do("apply", ["apply", "-auto-approve", "-var-file", "vars.tfvars.json"])

    def destroy(self, *, variables):
        return self._do(
            "apply", ["apply", "-destroy", "-auto-approve", "-var-file", "vars.tfvars.json"]
        )

    def output(self):
        self.calls.append(["output", "-json"])
        if self.fail_on == "output":
            raise RuntimeError("output failed")
        return self.outputs

    def call(self, command):
        return next(call for call in self.calls if call[0] == command)


class FakeAnsible:
    def __init__(
        self,
        exit_code=0,
        raise_timeout=False,
        output="changed: [i-0001]\nchanged: [i-0002]\nPLAY RECAP: ok=6 changed=4 unreachable=0 failed=0",
    ):
        self.exit_code = exit_code
        self.raise_timeout = raise_timeout
        self.output = output
        self.waited_for = None
        self.applied = None
        self.profiles = None
        self.calls = 0

    def wait_ready(self, hosts):
        self.waited_for = list(hosts)
        if self.raise_timeout:
            raise TimeoutError("instances never accepted SSH")

    def apply(self, hosts_by_instance, profiles, secrets=()):
        self.calls += 1
        self.applied = dict(hosts_by_instance)
        self.profiles = profiles
        return completed(self.exit_code, self.output)


def make_provision(app, client, terraform, ansible):
    created = client.post("/api/groups", json=payload()).json()

    provision_group(
        app.state.session_factory,
        app.state.settings,
        created["id"],
        terraform_factory=lambda cwd: terraform,
        ansible=ansible,
    )
    return created


def test_provision_applies_then_runs_ansible_and_logs_every_step(
    app, client
):
    terraform = FakeTerraform()
    ansible = FakeAnsible()
    created = make_provision(app, client, terraform, ansible)

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    log = job["log"]

    assert job["status"] == "succeeded"
    for line in (
        "provisioning group lab",
        "terraform init: succeeded",
        "Plan: 3 to add",
        "terraform apply: succeeded",
        "wait for SSH: succeeded",
        "ansible: succeeded",
    ):
        assert line in log

    init = terraform.call("init")
    assert init[1].startswith("path=")
    assert created["id"] in init[1]

    apply = terraform.call("apply")
    assert "-auto-approve" in apply

    group = client.get(f"/api/groups/{created['id']}").json()
    assert [instance["instance_id"] for instance in group["instances"]] == ["i-0001", "i-0002"]
    assert group["status"] == "active"
    assert ansible.waited_for == ["203.0.113.11", "203.0.113.12"]
    assert ansible.applied == {"i-0001": "203.0.113.11", "i-0002": "203.0.113.12"}
    assert ansible.calls == 1
    assert all("last_result" not in instance for instance in group["instances"])
    assert "changed: [i-0001]" in log
    assert "changed: [i-0002]" in log


def test_a_terraform_failure_stops_the_log_before_the_ssh_step(
    app, client
):
    terraform = FakeTerraform(fail_on="apply")
    ansible = FakeAnsible()

    created = make_provision(app, client, terraform, ansible)

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    assert job["status"] == "failed"
    assert "terraform init: succeeded" in job["log"]
    assert "terraform apply: failed" in job["log"]
    assert "wait for SSH" not in job["log"]
    assert ansible.waited_for is None

    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "failed"


def test_a_failed_ansible_run_keeps_the_group_and_logs_one_combined_result(app, client):
    terraform = FakeTerraform()
    ansible = FakeAnsible(
        exit_code=2,
        output="fatal: [i-0002]: FAILED! => apt could not install nginx",
    )

    created = make_provision(app, client, terraform, ansible)

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    assert job["status"] == "failed"
    assert "ansible: failed" in job["log"]
    assert "fatal: [i-0002]" in job["log"]

    group = client.get(f"/api/groups/{created['id']}").json()
    assert group["status"] == "active"
    assert all("last_result" not in instance for instance in group["instances"])


def test_ansible_exit_code_two_is_a_failure(app, client):
    terraform = FakeTerraform()

    created = make_provision(app, client, terraform, FakeAnsible(exit_code=2))

    assert client.get(f"/api/jobs/{created['job_id']}").json()["status"] == "failed"


def test_waiting_for_ssh_times_out_and_skips_ansible(app, client):
    terraform = FakeTerraform()
    ansible = FakeAnsible(raise_timeout=True)

    created = make_provision(app, client, terraform, ansible)

    job = client.get(f"/api/jobs/{created['job_id']}").json()
    assert job["status"] == "failed"
    assert "wait for SSH: failed" in job["log"]
    assert "ansible: skipped" in job["log"]
    assert ansible.applied is None


def test_rerun_logs_one_combined_ansible_result(app, client):
    terraform = FakeTerraform()
    created = make_provision(app, client, terraform, FakeAnsible(exit_code=2))

    response = client.post(f"/api/groups/{created['id']}/rerun")
    assert response.status_code == 202

    ansible = FakeAnsible()
    rerun_group(
        app.state.session_factory,
        app.state.settings,
        created["id"],
        ansible=ansible,
    )

    group = client.get(f"/api/groups/{created['id']}").json()
    assert ansible.calls == 1
    assert all("last_result" not in instance for instance in group["instances"])
    assert group["status"] == "active"

    job = client.get(f"/api/jobs/{response.json()['job_id']}").json()
    assert job["type"] == "rerun"
    assert job["status"] == "succeeded"
    assert "changed: [i-0001]" in job["log"]
    assert "changed: [i-0002]" in job["log"]
