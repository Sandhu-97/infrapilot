PROFILES: dict[str, dict] = {
    "nginx": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "python": {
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
    "java": {
        "type": "object",
        "properties": {
            "version": {"type": "string", "enum": ["17", "21"], "default": "21"},
        },
        "additionalProperties": False,
    },
    "docker": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
}


def catalog() -> list[dict]:
    return [{"name": name, "schema": schema} for name, schema in PROFILES.items()]
