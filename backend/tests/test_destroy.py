from app.services.pipelines import destroy_group
from tests.test_groups_api import payload
from tests.test_pipelines import FakeTerraform


def make_workspace(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "main.tf").write_text("# placeholder\n", encoding="utf-8")
    return source, tmp_path / "work"


def destroy(app, group_id, terraform, source, work):
    destroy_group(
        app.state.session_factory,
        app.state.settings,
        group_id,
        terraform_factory=lambda path: terraform,
        source_dir=source,
        workspace_root=work,
    )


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


def test_destroy_plans_then_applies_and_marks_the_group_gone(app, client, tmp_path):
    source, work = make_workspace(tmp_path)
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")
    terraform = FakeTerraform(source)

    destroy(app, created["id"], terraform, source, work)

    job = client.get(f"/api/jobs/{client.get('/api/jobs').json()[0]['id']}").json()
    assert job["status"] == "succeeded"
    for line in (
        "terraform init: succeeded",
        "terraform destroy plan: succeeded",
        "terraform apply: succeeded",
        "group destroyed",
    ):
        assert line in job["log"]
    assert "-destroy" in terraform.call("plan")
    assert terraform.call("apply")[-1].endswith("destroy.tfplan")

    group = client.get(f"/api/groups/{created['id']}").json()
    assert group["status"] == "destroyed"
    assert [instance["state"] for instance in group["instances"]] == ["terminated", "terminated"]
    assert client.get("/api/groups").json()[0]["status"] == "destroyed"


def test_a_failed_destroy_leaves_the_group_destroyable_again(app, client, tmp_path):
    source, work = make_workspace(tmp_path)
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")
    terraform = FakeTerraform(source, fail_on="apply")

    destroy(app, created["id"], terraform, source, work)

    jobs = client.get("/api/jobs").json()
    assert jobs[0]["status"] == "failed"
    assert client.get(f"/api/groups/{created['id']}").json()["status"] == "active"
