from datetime import datetime, timezone


def as_utc(value: datetime | None) -> datetime | None:
    """SQLite drops the offset; mark the stored UTC time so clients get one back."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)
