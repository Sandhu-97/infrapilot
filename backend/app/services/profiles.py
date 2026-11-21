from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    name: str
    default_port: int
    schema: dict


PROFILES: dict[str, Profile] = {
    "nginx": Profile(
        name="nginx",
        default_port=80,
        schema={
            "type": "object",
            "properties": {
                "listen_port": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 65535,
                    "default": 80,
                },
                "server_name": {"type": "string", "default": "infrapilot.local"},
            },
            "additionalProperties": False,
        },
    ),
    "python": Profile(
        name="python",
        default_port=8000,
        schema={
            "type": "object",
            "properties": {
                "version": {"type": "string", "pattern": "^3[.][0-9]+$", "default": "3.12"},
                "pip_packages": {
                    "type": "array",
                    "items": {"type": "string"},
                    "default": [],
                },
            },
            "additionalProperties": False,
        },
    ),
    "java": Profile(
        name="java",
        default_port=8080,
        schema={
            "type": "object",
            "properties": {
                "version": {"type": "string", "enum": ["17", "21"], "default": "21"},
            },
            "additionalProperties": False,
        },
    ),
    "docker": Profile(
        name="docker",
        default_port=2375,
        schema={
            "type": "object",
            "properties": {
                "channel": {"type": "string", "enum": ["stable", "test"], "default": "stable"},
                "default_user": {"type": "string", "default": "ubuntu"},
            },
            "additionalProperties": False,
        },
    ),
}


def catalog() -> list[dict]:
    return [
        {"name": profile.name, "default_port": profile.default_port, "schema": profile.schema}
        for profile in PROFILES.values()
    ]
