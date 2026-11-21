from fastapi.testclient import TestClient

from app.main import create_app


def test_config_exposes_the_fixed_catalog(client):
    response = client.get("/api/config")

    assert response.status_code == 200
    assert response.json() == {
        "region": "eu-central-1",
        "allowed_instance_types": ["t3.micro", "t3.small"],
        "instance_count": {"min": 1, "max": 5},
        "volume_gb": {"min": 8, "max": 16},
    }


def test_config_region_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "us-east-2")

    body = TestClient(create_app()).get("/api/config").json()

    assert body["region"] == "us-east-2"
