from pydantic import BaseModel, Field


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
