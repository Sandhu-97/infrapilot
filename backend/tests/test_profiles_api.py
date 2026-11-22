def test_catalog_lists_the_four_profiles(client):
    response = client.get("/api/profiles")

    assert response.status_code == 200
    body = response.json()
    assert [profile["name"] for profile in body] == ["nginx", "python", "java", "docker"]


def test_nginx_profile_has_no_configuration_fields(client):
    profiles = {profile["name"]: profile for profile in client.get("/api/profiles").json()}

    schema = profiles["nginx"]["schema"]

    assert schema["properties"] == {}
    assert schema["additionalProperties"] is False


def test_docker_profile_has_no_configuration_fields(client):
    profiles = {profile["name"]: profile for profile in client.get("/api/profiles").json()}

    assert profiles["docker"]["schema"]["properties"] == {}
    assert profiles["docker"]["schema"]["additionalProperties"] is False
