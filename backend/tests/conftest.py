import os

os.environ["AWS_REGION"] = "eu-central-1"
os.environ["VPC_ID"] = "vpc-0test"
os.environ["SUBNET_ID"] = "subnet-0test"
os.environ["STATE_BUCKET"] = "infrapilot-state-test"
os.environ["KEY_PAIR_NAME"] = "infrapilot-lab"
os.environ["SSH_PRIVATE_KEY"] = "/root/.ssh/lab.pem"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///./test-infrapilot.db"
os.environ["WEB_ORIGIN"] = "http://localhost:3000"

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.config import Settings
from app.main import create_app
from app.models import Base


def _create_schema(database_url: str) -> None:
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    engine.dispose()


@pytest.fixture()
def app(tmp_path, monkeypatch) -> FastAPI:
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'app.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    _create_schema(database_url)

    application = create_app(Settings())
    application.state.enqueued = []
    application.state.enqueue = lambda task, group_id: application.state.enqueued.append(
        (task, group_id)
    )

    def finish_jobs(status: str = "succeeded") -> None:
        from sqlalchemy import update

        from app.models import Job

        with application.state.session_factory() as session:
            session.execute(update(Job).values(status=status))
            session.commit()

    application.state.finish_jobs = finish_jobs
    return application


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app)
