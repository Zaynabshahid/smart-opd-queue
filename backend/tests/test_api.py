from backend.tests.conftest import call_next, doctor_id, issue, register, triage

# ----- health ---------------------------------------------------------------


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["strategy"] == "priority_aging"
    assert set(body["modules"]) == {"run_simulation", "find_bottleneck", "plan_followups"}


# ----- token desk -----------------------------------------------------------


def test_tokens_are_numbered_from_one(client):
    tokens = [issue(client, "P%d" % i)["token"] for i in range(4)]
    assert tokens == [1, 2, 3, 4]


def test_new_token_fields_and_defaults(client):
    patient = issue(client, "  Rahim   Khan ", "Medicine")
    assert patient["name"] == "Rahim Khan"  # tidied
    assert patient["department"] == "medicine"
    assert patient["status"] == "awaiting_triage"
    assert patient["priority"] is None
    assert patient["est_consult_mins"] == 10.0  # medicine average
    assert patient["position"] is None


def test_department_average_and_explicit_consult_time(client):
    assert issue(client, "A", "eye")["est_consult_mins"] == 8.0
    assert issue(client, "B", "eye", est_consult_mins=15)["est_consult_mins"] == 15


def test_only_token_name_and_department_are_kept(client):
    patient = issue(client, "Amina", "children")
    # nothing about the person beyond what the desk collected
    assert set(patient) == {
        "id", "token", "name", "department", "priority", "status", "arrival_time",
        "est_consult_mins", "waited_mins", "position", "est_wait_mins", "room",
    }


def test_unknown_department_rejected(client):
    res = client.post("/tokens", json={"name": "A", "department": "dental"})
    assert res.status_code == 422
    assert "medicine" in res.json()["detail"]


def test_token_input_is_validated(client):
    assert client.post("/tokens", json={"name": "", "department": "eye"}).status_code == 422
    assert client.post("/tokens", json={"name": "   ", "department": "eye"}).status_code == 422
    assert client.post("/tokens", json={"department": "eye"}).status_code == 422
    bad = {"name": "A", "department": "eye", "est_consult_mins": -3}
    assert client.post("/tokens", json=bad).status_code == 422


def test_urdu_names_are_stored_correctly(client):
    assert issue(client, "\u0639\u0627\u0626\u0634\u06c1 \u0628\u06cc\u06af\u0645")["name"] == "\u0639\u0627\u0626\u0634\u06c1 \u0628\u06cc\u06af\u0645"


def test_token_status_lookup(client, clock):
    patient = register(client, "Zara", 3)
    clock.advance(12)
    found = client.get("/tokens/%d" % patient["token"]).json()
    assert found["status"] == "waiting"
    assert found["position"] == 1
    assert found["waited_mins"] == 12.0
    assert client.get("/tokens/999").status_code == 404


# ----- triage desk ----------------------------------------------------------


def test_triage_puts_the_patient_in_the_queue(client):
    patient = issue(client, "Zara")
    done = triage(client, patient, 2)
    assert done["status"] == "waiting"
    assert done["priority"] == 2
    assert done["position"] == 1
    state = client.get("/queue").json()
    assert state["totals"]["waiting"] == 1
    assert state["totals"]["awaiting_triage"] == 0


def test_triage_validation(client):
    patient = issue(client, "Zara")
    for bad in (0, 6, -1, "high", None):
        res = client.post("/triage/%d" % patient["id"], json={"priority": bad})
        assert res.status_code == 422
    assert client.post("/triage/%d" % patient["id"], json={}).status_code == 422
    assert client.post("/triage/9999", json={"priority": 2}).status_code == 404
    still = client.get("/tokens/%d" % patient["token"]).json()
    assert still["status"] == "awaiting_triage"


def test_nurse_can_change_the_level_while_waiting(client):
    a = register(client, "A", 3)
    b = register(client, "B", 4)
    assert client.get("/tokens/%d" % b["token"]).json()["position"] == 2
    triage(client, b, 1)
    assert client.get("/tokens/%d" % b["token"]).json()["position"] == 1
    assert client.get("/tokens/%d" % a["token"]).json()["position"] == 2
    assert client.get("/queue").json()["totals"]["waiting"] == 2  # not duplicated


def test_triage_can_adjust_the_consult_time(client):
    patient = register(client, "A", 3, est_consult_mins=25)
    assert patient["est_consult_mins"] == 25


def test_cannot_triage_after_being_called(client):
    patient = register(client, "A", 2)
    call_next(client, doctor_id(client))
    res = client.post("/triage/%d" % patient["id"], json={"priority": 1})
    assert res.status_code == 409


# ----- doctor panel ---------------------------------------------------------


def test_call_next_follows_priority_then_arrival(client):
    register(client, "follow", 5)
    register(client, "routine", 3)
    register(client, "critical", 1)
    register(client, "routine2", 3)
    doc = doctor_id(client, room=1)
    names = [call_next(client, doc)["patient"]["name"] for _ in range(4)]
    assert names == ["critical", "routine", "routine2", "follow"]


def test_called_patient_has_room_and_status(client):
    register(client, "A", 2)
    doc = doctor_id(client, "medicine", room=2)
    result = call_next(client, doc)
    assert result["patient"]["status"] == "in_consult"
    assert result["patient"]["room"] == 2
    assert result["doctor"]["status"] == "busy"
    assert result["doctor"]["current_token"] == result["patient"]["token"]


def test_calling_next_finishes_the_previous_patient(client):
    first = register(client, "A", 2)
    register(client, "B", 2)
    doc = doctor_id(client)
    call_next(client, doc)
    second = call_next(client, doc)
    assert second["finished_token"] == first["token"]
    assert client.get("/tokens/%d" % first["token"]).json()["status"] == "done"
    assert client.get("/queue").json()["totals"]["done"] == 1


def test_empty_queue_returns_no_patient_and_frees_the_doctor(client):
    register(client, "A", 2)
    doc = doctor_id(client)
    call_next(client, doc)
    result = call_next(client, doc)
    assert result["patient"] is None
    assert result["finished_token"] == 1
    assert result["doctor"]["status"] == "idle"
    assert call_next(client, doc)["finished_token"] is None  # nothing left to finish


def test_doctors_only_see_their_own_department(client):
    register(client, "eye patient", 1, "eye")
    assert call_next(client, doctor_id(client, "medicine"))["patient"] is None
    assert call_next(client, doctor_id(client, "eye"))["patient"]["name"] == "eye patient"


def test_two_doctors_in_one_department_share_the_queue(client):
    for i in range(4):
        register(client, "P%d" % i, 3)
    room1 = doctor_id(client, room=1)
    room2 = doctor_id(client, room=2)
    got = [
        call_next(client, room1)["patient"]["name"],
        call_next(client, room2)["patient"]["name"],
        call_next(client, room1)["patient"]["name"],
        call_next(client, room2)["patient"]["name"],
    ]
    assert got == ["P0", "P1", "P2", "P3"]  # nobody twice, nobody missed


def test_unknown_doctor(client):
    assert client.post("/doctors/999/next").status_code == 404


def test_doctors_listing(client):
    docs = client.get("/doctors").json()
    assert [d["room"] for d in docs] == [1, 2, 3, 4, 5]
    assert all(d["status"] == "idle" for d in docs)


# ----- queue ----------------------------------------------------------------


def test_queue_state_lists_waiting_patients_in_call_order(client):
    register(client, "low", 4)
    register(client, "high", 1)
    issue(client, "untriaged")
    state = client.get("/queue").json()
    waiting = state["departments"]["medicine"]["waiting"]
    assert [w["name"] for w in waiting] == ["high", "low"]
    assert [w["position"] for w in waiting] == [1, 2]
    assert [a["name"] for a in state["awaiting_triage"]] == ["untriaged"]
    assert state["strategy"] == "priority_aging"
    assert set(state["departments"]) == {"medicine", "eye", "children", "gynaecology"}


def test_estimated_waits_use_both_doctors(client):
    # Two medicine doctors, 10 minute consults: patients 1 and 2 start now,
    # patients 3 and 4 start in 10 minutes, patient 5 in 20.
    for i in range(5):
        register(client, "P%d" % i, 3)
    waits = [w["est_wait_mins"] for w in client.get("/queue").json()["departments"]["medicine"]["waiting"]]
    assert waits == [0.0, 0.0, 10.0, 10.0, 20.0]


def test_estimates_shrink_as_time_passes_and_account_for_a_busy_doctor(client, clock):
    register(client, "A", 3)
    register(client, "B", 3)
    register(client, "C", 3)
    room1 = doctor_id(client, room=1)
    call_next(client, room1)  # A is in with room 1 until minute 10
    clock.advance(4)
    waits = [w["est_wait_mins"] for w in client.get("/queue").json()["departments"]["medicine"]["waiting"]]
    # room 2 is free now, room 1 frees in 6 minutes
    assert waits == [0.0, 6.0]


def test_waited_minutes_follow_the_clock(client, clock):
    register(client, "A", 3)
    clock.advance(25)
    entry = client.get("/queue").json()["departments"]["medicine"]["waiting"][0]
    assert entry["waited_mins"] == 25.0
    assert entry["effective_priority"] == round(3 - 25 / 30, 1)


# ----- strategies in the live queue -----------------------------------------


def run_order(client):
    doc = doctor_id(client, room=1)
    out = []
    while True:
        patient = call_next(client, doc)["patient"]
        if patient is None:
            return out
        out.append(patient["name"])


def fill(client, clock):
    register(client, "follow up", 5, est_consult_mins=5)
    clock.advance(10)
    register(client, "long critical", 1, est_consult_mins=40)
    clock.advance(10)
    register(client, "routine", 3, est_consult_mins=10)


def test_fcfs_strategy_in_the_live_queue(make_client, clock):
    client = make_client("fcfs")
    fill(client, clock)
    assert run_order(client) == ["follow up", "long critical", "routine"]


def test_sjf_strategy_in_the_live_queue(make_client, clock):
    client = make_client("sjf")
    fill(client, clock)
    assert run_order(client) == ["follow up", "routine", "long critical"]


def test_priority_strategy_in_the_live_queue(make_client, clock):
    client = make_client("priority")
    fill(client, clock)
    assert run_order(client) == ["long critical", "routine", "follow up"]


def test_smith_strategy_in_the_live_queue(make_client, clock):
    client = make_client("smith")
    fill(client, clock)
    # ratios: follow up 5/1, long critical 40/16=2.5, routine 10/4=2.5 (tie, level 1 first)
    assert run_order(client) == ["long critical", "routine", "follow up"]


def test_aging_lets_a_follow_up_who_waited_long_go_first(make_client, clock):
    client = make_client("priority_aging")
    register(client, "follow up", 5)
    clock.advance(130)
    register(client, "fresh critical", 1)
    assert run_order(client) == ["follow up", "fresh critical"]


def test_without_aging_the_follow_up_would_wait(make_client, clock):
    client = make_client("priority")
    register(client, "follow up", 5)
    clock.advance(130)
    register(client, "fresh critical", 1)
    assert run_order(client) == ["fresh critical", "follow up"]


def test_aging_minutes_setting_is_applied(make_client, clock):
    client = make_client("priority_aging", aging_minutes=10)
    register(client, "follow up", 5)
    clock.advance(40)
    register(client, "fresh critical", 1)  # gap 40 >= (5 - 1) * 10
    assert run_order(client) == ["follow up", "fresh critical"]
