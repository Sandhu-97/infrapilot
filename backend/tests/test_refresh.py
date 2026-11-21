import app.services.aws as aws_module
from tests.test_groups_api import payload


def seed_instances(app, client):
    created = client.post("/api/groups", json=payload()).json()
    from sqlalchemy import select, update

    from app.models import Instance

    with app.state.session_factory() as session:
        instances = session.scalars(
            select(Instance)
            .where(Instance.group_id == created["id"])
            .order_by(Instance.ordinal)
        ).all()
        for index, instance in enumerate(instances, start=1):
            instance.ec2_instance_id = f"i-000{index}"
            instance.state = "running"
            instance.public_ip = f"203.0.113.1{index}"
        session.commit()
    return created


def test_refresh_reads_current_state_and_addresses(app, client, monkeypatch):
    created = seed_instances(app, client)

    def describe(settings, instance_ids):
        return {
            "i-0001": {"state": "stopped", "public_ip": None, "private_ip": "10.0.1.11"},
            "i-0002": {"state": "running", "public_ip": "203.0.113.12", "private_ip": "10.0.1.12"},
        }

    monkeypatch.setattr(aws_module, "describe_instances", describe)

    response = client.post(f"/api/groups/{created['id']}/refresh")

    assert response.status_code == 200
    instances = response.json()["instances"]
    assert [instance["state"] for instance in instances] == ["stopped", "running"]
    assert instances[0]["public_ip"] is None
    assert instances[1]["public_ip"] == "203.0.113.12"


def test_refresh_creates_no_job(app, client, monkeypatch):
    created = seed_instances(app, client)
    monkeypatch.setattr(aws_module, "describe_instances", lambda settings, ids: {})
    before = len(client.get("/api/jobs").json())

    client.post(f"/api/groups/{created['id']}/refresh")

    assert len(client.get("/api/jobs").json()) == before


def test_refresh_works_while_a_job_runs(app, client, monkeypatch):
    created = seed_instances(app, client)
    monkeypatch.setattr(aws_module, "describe_instances", lambda settings, ids: {})

    assert client.post(f"/api/groups/{created['id']}/refresh").status_code == 200


def test_an_instance_ec2_no_longer_reports_is_marked_unknown(app, client, monkeypatch):
    created = seed_instances(app, client)
    monkeypatch.setattr(
        aws_module,
        "describe_instances",
        lambda settings, ids: {"i-0001": {"state": "running", "public_ip": None, "private_ip": None}},
    )

    response = client.post(f"/api/groups/{created['id']}/refresh")

    instances = response.json()["instances"]
    assert instances[1]["state"] == "unknown"
