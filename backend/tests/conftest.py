from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings
from shared import mocks
from backend.integrations import Integrations

# 9 o'clock in the morning on a fixed day: the OPD opens here.
OPEN_TIME = datetime(2026, 3, 2, 9, 0).timestamp()


class FakeClock:
    def __init__(self):
        self.t = OPEN_TIME

    def now(self):
        return self.t

    def advance(self, minutes):
        self.t += minutes * 60


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def mock_integrations():
    return Integrations(
        run_simulation=mocks.run_simulation,
        find_bottleneck=mocks.find_bottleneck,
        plan_followups=mocks.plan_followups,
        sources={"run_simulation": "mock", "find_bottleneck": "mock", "plan_followups": "mock"},
    )


@pytest.fixture
def make_client(tmp_path, clock, mock_integrations):
    """Factory: make_client(strategy="priority_aging", db=None, **settings)."""
    clients = []

    def factory(strategy="priority_aging", db=None, integrations=None, **settings):
        path = db or str(tmp_path / "opd.sqlite3")
        cfg = Settings(db_path=path, strategy=strategy, **settings)
        app = create_app(cfg, clock=clock, integrations=integrations or mock_integrations)
        client = TestClient(app)
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.close()


@pytest.fixture
def client(make_client):
    return make_client()


# ----- small helpers used by many tests -----------------------------------


def issue(client, name="Patient", department="medicine", **extra):
    res = client.post("/tokens", json={"name": name, "department": department, **extra})
    assert res.status_code == 201, res.text
    return res.json()


def triage(client, patient, priority, **extra):
    res = client.post("/triage/%d" % patient["id"], json={"priority": priority, **extra})
    assert res.status_code == 200, res.text
    return res.json()


def register(client, name, priority, department="medicine", **extra):
    """Issue a token and triage it in one go."""
    return triage(client, issue(client, name, department), priority, **extra)


def doctor_id(client, department="medicine", room=None):
    for doc in client.get("/doctors").json():
        if doc["department"] == department and (room is None or doc["room"] == room):
            return doc["id"]
    raise AssertionError("no such doctor")


def call_next(client, doc_id):
    res = client.post("/doctors/%d/next" % doc_id)
    assert res.status_code == 200, res.text
    return res.json()
