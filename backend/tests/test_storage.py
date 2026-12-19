import pytest

from backend.database import Database
from backend.estimates import estimate_waits
from backend.tests.conftest import OPEN_TIME, call_next, doctor_id, issue, register
from shared.models import Patient

# ----- the database layer ---------------------------------------------------


@pytest.fixture
def db():
    database = Database(":memory:")
    database.seed_doctors()
    yield database
    database.close()


def test_default_doctors_are_seeded_once(db):
    assert len(db.list_doctors()) == 5
    db.seed_doctors()
    assert len(db.list_doctors()) == 5


def test_tokens_count_up_within_a_session(db):
    session = db.open_session(OPEN_TIME)
    tokens = [db.insert_patient(session["id"], "P", "eye", 0.0, 8.0)["token"] for _ in range(3)]
    assert tokens == [1, 2, 3]


def test_a_rolled_back_transaction_leaves_no_trace(db):
    session = db.open_session(OPEN_TIME)
    with pytest.raises(RuntimeError):
        with db.transaction():
            db.insert_patient(session["id"], "P", "eye", 0.0, 8.0)
            raise RuntimeError("boom")
    assert db.count_with_status(session["id"], "awaiting_triage") == 0


def test_nested_transactions_commit_together(db):
    session = db.open_session(OPEN_TIME)
    with db.transaction():
        db.insert_patient(session["id"], "A", "eye", 0.0, 8.0)  # has its own block inside
        db.insert_patient(session["id"], "B", "eye", 0.0, 8.0)
    assert db.count_with_status(session["id"], "awaiting_triage") == 2


def test_database_rejects_bad_values(db):
    import sqlite3

    session = db.open_session(OPEN_TIME)
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_patient(session["id"], "A", "eye", 0.0, -1.0)


# ----- restarts and new days --------------------------------------------------


def test_the_queue_survives_a_restart(make_client, tmp_path):
    path = str(tmp_path / "restart.sqlite3")
    first = make_client(db=path)
    register(first, "A", 3)
    register(first, "B", 1)
    issue(first, "C")  # still at the triage desk
    first.close()

    second = make_client(db=path)
    state = second.get("/queue").json()
    waiting = state["departments"]["medicine"]["waiting"]
    assert [w["name"] for w in waiting] == ["B", "A"]
    assert [a["name"] for a in state["awaiting_triage"]] == ["C"]
    # tokens carry on, they do not start again
    assert issue(second, "D")["token"] == 4


def test_a_doctor_with_a_patient_is_still_busy_after_a_restart(make_client, tmp_path):
    path = str(tmp_path / "busy.sqlite3")
    first = make_client(db=path)
    register(first, "A", 2)
    call_next(first, doctor_id(first))
    first.close()

    second = make_client(db=path)
    doc = [d for d in second.get("/doctors").json() if d["room"] == 1][0]
    assert doc["status"] == "busy" and doc["current_token"] == 1


def test_a_new_day_starts_with_an_empty_queue(make_client, clock, tmp_path):
    path = str(tmp_path / "days.sqlite3")
    first = make_client(db=path)
    register(first, "A", 2)
    call_next(first, doctor_id(first))
    first.close()

    clock.advance(24 * 60)  # next morning
    second = make_client(db=path)
    state = second.get("/queue").json()
    assert state["totals"] == {"waiting": 0, "awaiting_triage": 0, "in_consult": 0, "done": 0}
    assert all(d["status"] == "idle" for d in second.get("/doctors").json())
    assert issue(second, "B")["token"] == 1


# ----- wait estimates -------------------------------------------------------


def patient(pid, consult):
    return Patient(pid, pid, "P", "medicine", 3, 0.0, consult)


def test_estimate_waits_with_one_doctor():
    waits = estimate_waits([patient(1, 10), patient(2, 5), patient(3, 20)], [0.0], now=0.0)
    assert waits == {1: 0.0, 2: 10.0, 3: 15.0}


def test_estimate_waits_picks_the_doctor_who_is_free_first():
    waits = estimate_waits([patient(1, 10), patient(2, 10), patient(3, 10)], [30.0, 5.0], now=0.0)
    assert waits == {1: 5.0, 2: 15.0, 3: 25.0}


def test_a_doctor_running_over_counts_as_free_now():
    waits = estimate_waits([patient(1, 10)], [3.0], now=8.0)
    assert waits == {1: 0.0}


def test_no_doctors_no_estimates():
    assert estimate_waits([patient(1, 10)], [], now=0.0) == {}
    assert estimate_waits([], [0.0], now=0.0) == {}


# ----- misc http ------------------------------------------------------------


def test_cors_allows_the_local_frontend(client):
    res = client.options(
        "/queue",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"
    res = client.get("/queue", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_settings_reject_unknown_strategy():
    from backend.config import Settings

    with pytest.raises(ValueError):
        Settings(strategy="lifo")


def test_settings_read_the_environment(monkeypatch):
    from backend.config import Settings

    monkeypatch.setenv("OPD_STRATEGY", "smith")
    monkeypatch.setenv("OPD_PORT", "9001")
    settings = Settings.from_env()
    assert settings.strategy == "smith" and settings.port == 9001
    assert Settings.from_env(strategy="fcfs").strategy == "fcfs"
