import ipaddress

from jsonschema import Draft202012Validator
from pydantic import BaseModel, Field

from app.config import (
    ALLOWED_INSTANCE_TYPES,
    INSTANCE_COUNT_MAX,
    INSTANCE_COUNT_MIN,
    VOLUME_GB_MAX,
    VOLUME_GB_MIN,
)
from app.services.profiles import PROFILES


class InboundRule(BaseModel):
    port: int
    cidr: str


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    instance_type: str
    instance_count: int
    volume_gb: int
    inbound_rules: list[InboundRule]
    profiles: dict[str, dict] = Field(default_factory=dict)


class DestroyRequest(BaseModel):
    name: str


def validate_group(body: GroupCreate) -> tuple[str, str] | None:
    if body.instance_type not in ALLOWED_INSTANCE_TYPES:
        return ("instance_type", f"unsupported instance type {body.instance_type}")

    if not INSTANCE_COUNT_MIN <= body.instance_count <= INSTANCE_COUNT_MAX:
        return (
            "instance_count",
            f"must be between {INSTANCE_COUNT_MIN} and {INSTANCE_COUNT_MAX}",
        )

    if not VOLUME_GB_MIN <= body.volume_gb <= VOLUME_GB_MAX:
        return ("volume_gb", f"must be between {VOLUME_GB_MIN} and {VOLUME_GB_MAX} GB")

    for index, rule in enumerate(body.inbound_rules):
        if not 1 <= rule.port <= 65535:
            return (f"inbound_rules.{index}.port", "port must be between 1 and 65535")
        try:
            ipaddress.ip_network(rule.cidr, strict=False)
        except ValueError:
            return (f"inbound_rules.{index}.cidr", "not a valid CIDR block")

    for name, params in body.profiles.items():
        profile = PROFILES.get(name)
        if profile is None:
            return (f"profiles.{name}", "unknown profile")

        errors = sorted(
            Draft202012Validator(profile).iter_errors(params),
            key=lambda error: list(error.path),
        )
        if errors:
            error = errors[0]
            suffix = ".".join(str(part) for part in error.path)
            field = f"profiles.{name}.{suffix}" if suffix else f"profiles.{name}"
            return (field, error.message)

    return None
