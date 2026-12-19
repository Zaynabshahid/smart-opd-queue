import pytest

from backend.hospital import UNLIMITED, build_hospital_graph
from backend.config import Settings
from backend.integrations import Integrations
from engine import STRATEGIES

# ----- /simulate ------------------------------------------------------------


def test_simulate_runs_all_five_strategies_by_default(client):
    res = client.post("/simulate", json={})
    assert res.status_code == 200
    body = res.json()
    assert set(body["results"]) == set(STRATEGIES)
    assert body["seed"] == 42 and body["num_doctors"] == 3 and body["num_patients"] == 200


def test_simulate_one_strategy_passes_every_parameter_through(make_client):
    calls = []

    def fake(strategy, num_doctors, num_patients, seed):
        calls.append((strategy, num_doctors, num_patients, seed))
        return {"avg_wait": 1.0}

    client = make_client(
        integrations=Integrations(fake, None, None, {"run_simulation": "real"})
    )
    res = client.post(
        "/simulate", json={"strategy": "smith", "num_doctors": 4, "num_patients": 120, "seed": 7}
    )
    assert res.json()["results"] == {"smith": {"avg_wait": 1.0}}
    assert calls == [("smith", 4, 120, 7)]


def test_simulate_validation(client):
    assert client.post("/simulate", json={"strategy": "lifo"}).status_code == 422
    assert client.post("/simulate", json={"num_doctors": 0}).status_code == 422
    assert client.post("/simulate", json={"num_patients": 10**6}).status_code == 422


def test_simulator_value_errors_become_422(make_client):
    def broken(*args):
        raise ValueError("too many doctors")

    client = make_client(integrations=Integrations(broken, None, None))
    res = client.post("/simulate", json={"strategy": "fcfs"})
    assert res.status_code == 422
    assert res.json()["detail"] == "too many doctors"


# ----- /bottleneck ----------------------------------------------------------


def stage_map(body):
    return {s["name"]: s["capacity"] for s in body["stages"]}


def test_bottleneck_returns_result_and_the_graph(client):
    body = client.get("/bottleneck").json()
    assert {"max_flow", "cut_edges", "stages", "edges"} <= set(body)
    caps = stage_map(body)
    assert caps["Lab"] == 30
    assert caps["Entry"] == UNLIMITED
    # five doctors, so five rooms, built from the real doctors
    assert {n for n in caps if n.startswith("Room")} == {"Room %d" % i for i in range(1, 6)}
    assert caps["Room 1"] == 6  # medicine: 60 / 10 minutes
    assert caps["Room 3"] == 7  # eye: 60 // 8


def test_bottleneck_capacities_can_be_changed(client):
    body = client.get("/bottleneck", params={"lab": 12, "parchi": 55}).json()
    caps = stage_map(body)
    assert caps["Lab"] == 12 and caps["Parchi"] == 55
    assert caps["Triage"] == 70  # untouched


def test_bottleneck_rejects_bad_capacities(client):
    assert client.get("/bottleneck", params={"lab": 0}).status_code == 422
    assert client.get("/bottleneck", params={"lab": "many"}).status_code == 422


def test_graph_edges_form_the_patient_journey():
    from backend.database import DEFAULT_DOCTORS

    doctors = [{"department": d, "room": r} for _, d, r in DEFAULT_DOCTORS]
    stages, edges = build_hospital_graph(doctors, Settings(db_path=":memory:"))
    names = {s["name"] for s in stages}
    for a, b in edges:
        assert a in names and b in names
    assert ["Entry", "Parchi"] in edges and ["Pharmacy", "Exit"] in edges
    assert ["Triage", "Room 2"] in edges and ["Room 2", "Lab"] in edges
    # Every stage lies on some path from Entry to Exit.
    forward = {"Entry"}
    for _ in range(len(names)):
        forward |= {b for a, b in edges if a in forward}
    assert forward == names


# ----- /followups -----------------------------------------------------------

REQUESTS = [
    {"id": "r1", "duration": 15},
    {"id": "r2", "duration": 20},
    {"id": "r3", "duration": 30},
]
SLOTS = [[540, 580], [600, 630]]


def test_followups_are_planned_and_saved(client):
    res = client.post("/followups", json={"requests": REQUESTS, "free_slots": SLOTS, "method": "greedy"})
    assert res.status_code == 200
    body = res.json()
    assert body["method"] == "greedy"
    assert len(body["bookings"]) >= 1
    saved = client.get("/followups").json()
    assert len(saved) == 1
    assert saved[0]["id"] == body["id"]
    assert saved[0]["data"] == body["bookings"]


def test_followup_methods_and_validation(client):
    ok = client.post("/followups", json={"requests": REQUESTS, "free_slots": SLOTS, "method": "dp"})
    assert ok.status_code == 200
    assert client.post("/followups", json={"requests": REQUESTS, "free_slots": SLOTS, "method": "x"}).status_code == 422
    assert client.post("/followups", json={"requests": REQUESTS}).status_code == 422


def test_followup_arguments_reach_the_planner(make_client):
    seen = {}

    def planner(requests, free_slots, method):
        seen.update(requests=requests, free_slots=free_slots, method=method)
        return [{"request_id": "r1"}]

    client = make_client(integrations=Integrations(None, None, planner))
    res = client.post("/followups", json={"requests": REQUESTS, "free_slots": SLOTS, "method": "dp"})
    assert res.json()["bookings"] == [{"request_id": "r1"}]
    assert seen == {"requests": REQUESTS, "free_slots": SLOTS, "method": "dp"}


# ----- wiring of the other members' modules ----------------------------------


@pytest.fixture
def fake_module(monkeypatch):
    import sys
    import types

    def install(name, **functions):
        module = types.ModuleType(name)
        for key, fn in functions.items():
            setattr(module, key, fn)
        monkeypatch.setitem(sys.modules, name, module)

    return install


def test_real_modules_are_used_when_present(fake_module):
    from backend.integrations import load_integrations

    fake_module("simulator", run_simulation=lambda *a: "real sim")
    fake_module("planning", find_bottleneck=lambda s, e: "real flow", plan_followups=lambda *a: "real plan")
    loaded = load_integrations()
    assert loaded.sources == {
        "run_simulation": "real", "find_bottleneck": "real", "plan_followups": "real"
    }
    assert loaded.run_simulation() == "real sim"


def test_missing_modules_fall_back_to_the_mocks(monkeypatch):
    import sys

    from backend.integrations import load_integrations

    for name in ("simulator", "planning"):
        monkeypatch.setitem(sys.modules, name, None)  # makes the import fail
    loaded = load_integrations()
    assert set(loaded.sources.values()) == {"mock"}


def test_a_module_without_the_function_falls_back(fake_module):
    from backend.integrations import load_integrations

    fake_module("simulator")  # exists, but run_simulation is not written yet
    fake_module("planning", find_bottleneck=lambda s, e: 1)
    sources = load_integrations().sources
    assert sources["run_simulation"] == "mock"
    assert sources["find_bottleneck"] == "real"
    assert sources["plan_followups"] == "mock"


def test_a_broken_import_inside_a_real_module_is_not_hidden(monkeypatch, tmp_path):
    import sys

    from backend.integrations import load_integrations

    pkg = tmp_path / "planning"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("import a_library_nobody_installed\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "planning", raising=False)
    monkeypatch.setitem(sys.modules, "simulator", None)
    with pytest.raises(ModuleNotFoundError) as err:
        load_integrations()
    assert err.value.name == "a_library_nobody_installed"
