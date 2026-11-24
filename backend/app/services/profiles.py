PROFILES: dict[str, dict] = {
    "nginx": {
        "type": "object",
        "properties": {},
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
    "git": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "node": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "redis": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "postgresql": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
}


def catalog() -> list[dict]:
    return [{"name": name, "schema": schema} for name, schema in PROFILES.items()]
