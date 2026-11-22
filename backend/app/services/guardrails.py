import ipaddress

from jsonschema import Draft202012Validator

from app.config import (
    ALLOWED_INSTANCE_TYPES,
    INSTANCE_COUNT_MAX,
    INSTANCE_COUNT_MIN,
    VOLUME_GB_MAX,
    VOLUME_GB_MIN,
)
from app.services.profiles import PROFILES


def validate_group(body) -> tuple[str, str] | None:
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
            Draft202012Validator(profile.schema).iter_errors(params),
            key=lambda error: list(error.path),
        )
        if errors:
            error = errors[0]
            suffix = ".".join(str(part) for part in error.path)
            field = f"profiles.{name}.{suffix}" if suffix else f"profiles.{name}"
            return (field, error.message)

    open_ports = {rule.port for rule in body.inbound_rules}
    for name, params in body.profiles.items():
        listen_port = PROFILES[name].schema.get("properties", {}).get("listen_port")
        if listen_port is None:
            continue
        port = params.get("listen_port", listen_port.get("default"))
        if port not in open_ports:
            return (
                "inbound_rules",
                f"no inbound rule opens port {port}, which profile {name} needs",
            )

    return None
