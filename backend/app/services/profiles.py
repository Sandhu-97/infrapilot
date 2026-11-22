from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    name: str
    schema: dict


PROFILES: dict[str, Profile] = {
    "nginx": Profile(
        name="nginx",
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
        {"name": profile.name, "schema": profile.schema}
        for profile in PROFILES.values()
    ]
