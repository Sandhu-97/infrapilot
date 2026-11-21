import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.recovery import fail_latest_active
from app.services.runner import JobRunner
from tests.test_groups_api import payload


def wait_for(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_the_runner_executes_submissions_one_at_a_time_in_order():
    done = []
    active = []
    overlaps = []

    def make_task(name):
        def task(group_id):
            active.append(name)
            if len(active) > 1:
                overlaps.append(tuple(active))
            time.sleep(0.02)
            done.append((name, group_id))
            active.remove(name)

        return task

    runner = JobRunner({"provision_group": make_task("a"), "rerun_ansible": make_task("b")})
    runner.start()
    try:
        runner.submit("provision_group", "g1")
        runner.submit("rerun_ansible", "g2")
        assert wait_for(lambda: len(done) == 2)
    finally:
        runner.stop()

    assert done == [("a", "g1"), ("b", "g2")]
    assert overlaps == []


def test_a_failing_task_does_not_stop_later_jobs():
    done = []

    def boom(group_id):
        raise RuntimeError("terraform vanished")

    runner = JobRunner({"provision_group": boom, "rerun_ansible": done.append})
    runner.start()
    try:
        runner.submit("provision_group", "g1")
        runner.submit("rerun_ansible", "g2")
        assert wait_for(lambda: done == ["g2"])
    finally:
        runner.stop()


def test_the_runner_rejects_an_unknown_task():
    runner = JobRunner({})

    with pytest.raises(KeyError):
        runner.submit("nope", "g1")


def test_a_crashing_task_fails_its_job_and_group(app, client):
    created = client.post("/api/groups", json=payload()).json()

    def boom(group_id):
        raise RuntimeError("pipelines exploded")

    runner = JobRunner(
        {"provision_group": boom},
        on_failure=lambda task, group_id: fail_latest_active(
            app.state.session_factory, group_id, "provision", "pipelines exploded"
        ),
    )
    runner.start()
    try:
        runner.submit("provision_group", created["id"])
        assert wait_for(
            lambda: client.get(f"/api/jobs/{created['job_id']}").json()["status"] == "failed"
        )
    finally:
        runner.stop()

    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "failed"


def test_a_restart_closes_out_jobs_that_were_left_running(app, client, monkeypatch):
    created = client.post("/api/groups", json=payload()).json()

    restarted = create_app(Settings())
    with TestClient(restarted):
        job = client.get(f"/api/jobs/{created['job_id']}").json()

    assert job["status"] == "failed"
    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "failed"
    assert "interrupted" in job["log"]


def test_the_sweep_leaves_finished_jobs_alone(app, client):
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")

    restarted = create_app(Settings())
    with TestClient(restarted):
        pass

    assert client.get(f"/api/jobs/{created['job_id']}").json()["status"] == "succeeded"


def test_an_interrupted_rerun_leaves_the_group_active(app, client):
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")
    rerun = client.post(f"/api/groups/{created['id']}/rerun").json()

    restarted = create_app(Settings())
    with TestClient(restarted):
        pass

    assert client.get(f"/api/jobs/{rerun['job_id']}").json()["status"] == "failed"
    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "active"
