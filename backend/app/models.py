from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    instance_type: Mapped[str] = mapped_column(String(20))
    instance_count: Mapped[int]
    volume_gb: Mapped[int]
    inbound_rules: Mapped[list] = mapped_column(JSON)
    profiles: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="provisioning")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    instances: Mapped[list["Instance"]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",
        order_by="Instance.ordinal",
    )


class Instance(Base):
    __tablename__ = "instances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    group_id: Mapped[str] = mapped_column(ForeignKey("groups.id"), index=True)
    ordinal: Mapped[int]
    ec2_instance_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    private_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    public_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    state: Mapped[str] = mapped_column(String(20), default="pending")
    # Keep these mapped for existing SQLite volumes; Ansible results are now stored in job logs.
    last_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    last_exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_output: Mapped[str] = mapped_column(Text, default="")
    last_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    group: Mapped[Group] = relationship(back_populates="instances")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    group_id: Mapped[str] = mapped_column(ForeignKey("groups.id"), index=True)
    type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    log: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
