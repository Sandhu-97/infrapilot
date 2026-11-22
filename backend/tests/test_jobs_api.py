from datetime import datetime

from tests.test_groups_api import payload


def _run_pipeline(app, client):
    created = client.post("/api/groups", json=payload()).json()
    from tests.demo_pipeline import run_provision_demo

    run_provision_demo(app.state.session_factory, created["id"])
    return created


def test_job_detail_reports_a_final_status_and_the_log(app, client):
    created = _run_pipeline(app, client)

    job = client.get(f"/api/jobs/{created['job_id']}").json()

    assert job["status"] == "succeeded"
    assert job["type"] == "provision"
    assert "terraform apply: succeeded" in job["log"]
    assert job["log"].startswith("provisioning group lab")
    assert "steps" not in job


def test_job_timestamps_carry_a_utc_offset(app, client):
    created = _run_pipeline(app, client)

    job = client.get(f"/api/jobs/{created['job_id']}").json()

    assert datetime.fromisoformat(job["created_at"]).tzinfo is not None
    assert datetime.fromisoformat(job["finished_at"]).tzinfo is not None


def test_a_queued_job_has_an_empty_log(app, client):
    created = client.post("/api/groups", json=payload()).json()

    job = client.get(f"/api/jobs/{created['job_id']}").json()

    assert job["status"] == "queued"
    assert job["log"] == ""


def test_history_lists_jobs(app, client):
    created = _run_pipeline(app, client)

    jobs = client.get("/api/jobs").json()

    assert [job["id"] for job in jobs] == [created["job_id"]]


def test_an_unknown_job_is_404(client):
    assert client.get("/api/jobs/nope").status_code == 404
