def test_catalog_lists_the_profiles(client):
    response = client.get("/api/profiles")

    assert response.status_code == 200
    body = response.json()
    assert [profile["name"] for profile in body] == [
        "nginx",
        "java",
        "docker",
        "git",
        "node",
        "redis",
        "postgresql",
    ]


def test_profiles_without_settings_expose_no_fields(client):
    profiles = {profile["name"]: profile for profile in client.get("/api/profiles").json()}

    for name in ("nginx", "docker", "git", "node", "redis", "postgresql"):
        assert profiles[name]["schema"]["properties"] == {}
        assert profiles[name]["schema"]["additionalProperties"] is False
