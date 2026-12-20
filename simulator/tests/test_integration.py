"""The backend should find the real simulator on its own. These tests only
read the backend, they do not change it."""

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings
from backend.integrations import load_integrations
from engine import STRATEGIES
from simulator import run_simulation


def test_backend_uses_the_real_simulator():
    loaded = load_integrations()
    assert loaded.sources["run_simulation"] == "real"
    assert loaded.run_simulation is run_simulation


def test_simulate_endpoint_returns_real_results_for_all_five(tmp_path):
    app = create_app(Settings(db_path=str(tmp_path / "opd.sqlite3")))
    with TestClient(app) as client:
        assert client.get("/health").json()["modules"]["run_simulation"] == "real"
        body = client.post("/simulate", json={"strategy": "all", "num_doctors": 3, "num_patients": 200, "seed": 42}).json()
    assert set(body["results"]) == set(STRATEGIES)
    for name, metrics in body["results"].items():
        assert metrics == run_simulation(name, 3, 200, 42)
