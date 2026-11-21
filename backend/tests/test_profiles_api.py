def test_catalog_lists_the_four_profiles_with_default_ports(client):
    response = client.get("/api/profiles")

    assert response.status_code == 200
    body = response.json()
    assert [profile["name"] for profile in body] == ["nginx", "python", "java", "docker"]
    assert {profile["name"]: profile["default_port"] for profile in body} == {
        "nginx": 80,
        "python": 8000,
        "java": 8080,
        "docker": 2375,
    }


def test_nginx_schema_describes_the_port_range(client):
    profiles = {profile["name"]: profile for profile in client.get("/api/profiles").json()}

    schema = profiles["nginx"]["schema"]

    assert schema["properties"]["listen_port"]["type"] == "integer"
    assert schema["properties"]["listen_port"]["minimum"] == 1
    assert schema["properties"]["listen_port"]["maximum"] == 65535
    assert schema["additionalProperties"] is False


def test_docker_schema_limits_the_channel(client):
    profiles = {profile["name"]: profile for profile in client.get("/api/profiles").json()}

    assert profiles["docker"]["schema"]["properties"]["channel"]["enum"] == ["stable", "test"]
