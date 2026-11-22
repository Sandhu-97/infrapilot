from datetime import datetime

import pytest

BASE = {
    "name": "lab",
    "instance_type": "t3.micro",
    "instance_count": 2,
    "volume_gb": 8,
    "inbound_rules": [{"port": 80, "cidr": "0.0.0.0/0"}],
    "profiles": {"nginx": {"listen_port": 80, "server_name": "lab.local"}},
}


def payload(**overrides):
    body = {**BASE, **overrides}
    return body


def test_create_persists_the_group_its_instances_and_a_queued_job(app, client):
    response = client.post("/api/groups", json=payload())

    assert response.status_code == 201
    body = response.json()
    assert body["job_id"]

    created = client.get(f"/api/groups/{body['id']}").json()
    assert created["name"] == "lab"
    assert created["status"] == "provisioning"
    assert created["latest_job_id"] == body["job_id"]
    assert len(created["instances"]) == 2
    assert [instance["ordinal"] for instance in created["instances"]] == [1, 2]
    assert [task for task, _ in app.state.enqueued] == ["provision_group"]


def test_group_name_must_be_unique(client):
    client.post("/api/groups", json=payload())

    response = client.post("/api/groups", json=payload())

    assert response.status_code == 422
    assert response.json()["detail"]["field"] == "name"


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"instance_type": "t3.medium"}, "instance_type"),
        ({"instance_count": 0}, "instance_count"),
        ({"instance_count": 6}, "instance_count"),
        ({"volume_gb": 7}, "volume_gb"),
        ({"volume_gb": 17}, "volume_gb"),
        ({"inbound_rules": [{"port": 70000, "cidr": "0.0.0.0/0"}]}, "inbound_rules.0.port"),
        ({"inbound_rules": [{"port": 80, "cidr": "not-a-cidr"}]}, "inbound_rules.0.cidr"),
        ({"profiles": {"mysql": {}}}, "profiles.mysql"),
        (
            {"profiles": {"nginx": {"listen_port": 70000, "server_name": "x"}}},
            "profiles.nginx.listen_port",
        ),
        ({"name": ""}, "name"),
    ],
)
def test_invalid_input_names_the_offending_field(client, overrides, field):
    response = client.post("/api/groups", json=payload(**overrides))

    assert response.status_code == 422
    assert response.json()["detail"]["field"] == field


def test_a_selected_profile_port_must_be_reachable_through_a_rule(client):
    response = client.post(
        "/api/groups",
        json=payload(
            inbound_rules=[{"port": 22, "cidr": "0.0.0.0/0"}],
            profiles={"nginx": {"listen_port": 8080, "server_name": "x"}},
        ),
    )

    assert response.status_code == 422
    assert response.json()["detail"]["field"] == "inbound_rules"


def test_profiles_that_do_not_listen_need_no_open_port(client):
    response = client.post(
        "/api/groups",
        json=payload(
            inbound_rules=[{"port": 22, "cidr": "0.0.0.0/0"}],
            profiles={"python": {}, "java": {}, "docker": {}},
        ),
    )

    assert response.status_code == 201


def test_group_timestamps_carry_a_utc_offset(client):
    client.post("/api/groups", json=payload())

    created = client.get("/api/groups").json()[0]

    assert datetime.fromisoformat(created["created_at"]).tzinfo is not None


def test_listing_groups_reports_status_and_instance_count(client):
    client.post("/api/groups", json=payload())

    groups = client.get("/api/groups").json()

    assert len(groups) == 1
    assert groups[0]["name"] == "lab"
    assert groups[0]["status"] == "provisioning"
    assert groups[0]["instance_count"] == 2


def test_a_mutating_request_on_a_busy_group_is_refused(app, client):
    created = client.post("/api/groups", json=payload()).json()

    response = client.post(f"/api/groups/{created['id']}/rerun")

    assert response.status_code == 409
    assert response.json()["detail"]["job_id"] == created["job_id"]


def test_rerun_is_queued_once_the_group_is_idle(app, client):
    created = client.post("/api/groups", json=payload()).json()
    app.state.finish_jobs("succeeded")

    response = client.post(f"/api/groups/{created['id']}/rerun")

    assert response.status_code == 202
    assert response.json()["job_id"]
    assert [task for task, _ in app.state.enqueued] == ["provision_group", "rerun_ansible"]


def test_unknown_group_is_404(client):
    assert client.get("/api/groups/does-not-exist").status_code == 404


def test_intake_makes_no_aws_call(app, client, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("intake must not talk to AWS")

    monkeypatch.setattr("app.services.aws.ec2_client", boom)

    assert client.post("/api/groups", json=payload()).status_code == 201
    client.get("/api/groups")
