from app.services.pipelines import destroy_group
from tests.test_groups_api import payload
from tests.test_pipelines import FakeTerraform


def destroy(app, client, group_id, terraform):
    response = client.post(f"/api/groups/{group_id}/destroy", json={"name": "lab"})
    assert response.status_code == 202
    destroy_group(
        app.state.session_factory,
        app.state.settings,
        group_id,
        terraform_factory=lambda cwd: terraform,
    )
    return response.json()["job_id"]


def test_destroy_requires_the_typed_name(client):
    created = client.post("/api/groups", json=payload()).json()

    response = client.post(f"/api/groups/{created['id']}/destroy", json={"name": "wrong"})

    assert response.status_code == 422
    assert response.json()["detail"]["field"] == "name"


def test_destroy_is_refused_while_the_group_is_busy(client):
    created = client.post("/api/groups", json=payload()).json()

    response = client.post(f"/api/groups/{created['id']}/destroy", json={"name": "lab"})

    assert response.status_code == 409
    assert response.json()["detail"]["job_id"] == created["job_id"]


def test_destroy_is_queued_once_idle(app, client):
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")

    response = client.post(f"/api/groups/{created['id']}/destroy", json={"name": "lab"})

    assert response.status_code == 202
    assert response.json()["job_id"]
    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "destroying"
    assert [task for task, _ in app.state.enqueued] == ["provision_group", "destroy_group"]


def test_destroy_applies_and_marks_the_group_gone(app, client):
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")
    terraform = FakeTerraform()

    job_id = destroy(app, client, created["id"], terraform)

    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "succeeded"
    for line in (
        "terraform init: succeeded",
        "terraform apply: succeeded",
        "group destroyed",
    ):
        assert line in job["log"]
    assert "-destroy" in terraform.call("apply")
    assert "-auto-approve" in terraform.call("apply")

    group = client.get(f"/api/groups/{created['id']}").json()
    assert group["status"] == "destroyed"
    assert [instance["state"] for instance in group["instances"]] == ["terminated", "terminated"]
    assert client.get("/api/groups").json()[0]["status"] == "destroyed"


def test_a_failed_destroy_leaves_the_group_destroyable_again(app, client):
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")
    terraform = FakeTerraform(fail_on="apply")

    job_id = destroy(app, client, created["id"], terraform)

    assert client.get(f"/api/jobs/{job_id}").json()["status"] == "failed"
    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "active"
