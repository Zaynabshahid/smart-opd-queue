from backend.tests.conftest import call_next, doctor_id, issue, register, triage


def test_screen_gets_a_snapshot_when_it_connects(client):
    register(client, "A", 2)
    with client.websocket_connect("/ws/display") as ws:
        first = ws.receive_json()
    assert first["type"] == "snapshot"
    assert first["state"]["next_up"]["medicine"][0]["token"] == 1
    assert len(first["state"]["rooms"]) == 5


def test_screen_is_updated_the_moment_a_doctor_calls_next(client):
    register(client, "A", 2)
    with client.websocket_connect("/ws/display") as ws:
        ws.receive_json()  # snapshot
        call_next(client, doctor_id(client, room=2))
        message = ws.receive_json()
    assert message["type"] == "called"
    assert message["event"]["token"] == 1
    assert message["event"]["room"] == 2
    assert message["state"]["recent_calls"][0] == {"token": 1, "room": 2}
    room2 = [r for r in message["state"]["rooms"] if r["room"] == 2][0]
    assert room2["status"] == "busy" and room2["token"] == 1


def test_token_and_triage_events_are_pushed_too(client):
    with client.websocket_connect("/ws/display") as ws:
        ws.receive_json()
        patient = issue(client, "A")
        issued = ws.receive_json()
        assert issued["type"] == "token_issued"
        assert issued["state"]["awaiting_triage"] == 1
        triage(client, patient, 3)
        done = ws.receive_json()
        assert done["type"] == "triaged"
        assert done["state"]["awaiting_triage"] == 0
        assert done["state"]["next_up"]["medicine"][0]["token"] == 1


def test_an_idle_room_is_announced(client):
    with client.websocket_connect("/ws/display") as ws:
        ws.receive_json()
        call_next(client, doctor_id(client))
        assert ws.receive_json()["type"] == "room_idle"


def test_every_connected_screen_gets_the_update(client):
    register(client, "A", 2)
    with client.websocket_connect("/ws/display") as one, client.websocket_connect("/ws/display") as two:
        one.receive_json()
        two.receive_json()
        assert client.get("/health").json()["display_clients"] == 2
        call_next(client, doctor_id(client))
        assert one.receive_json()["type"] == "called"
        assert two.receive_json()["type"] == "called"


def test_a_closed_screen_does_not_break_the_others(client):
    register(client, "A", 2)
    register(client, "B", 2)
    with client.websocket_connect("/ws/display") as keep:
        keep.receive_json()
        with client.websocket_connect("/ws/display") as gone:
            gone.receive_json()
        call_next(client, doctor_id(client))
        assert keep.receive_json()["type"] == "called"
    assert client.get("/health").json()["display_clients"] == 0


def test_hall_screen_never_receives_names(client):
    patient = register(client, "Secret Name", 2)
    with client.websocket_connect("/ws/display") as ws:
        snapshot = ws.receive_json()
        call_next(client, doctor_id(client))
        called = ws.receive_json()
    assert "Secret Name" not in str(snapshot)
    assert "Secret Name" not in str(called)
    assert patient["token"] == called["event"]["token"]


def test_ping_gets_a_pong(client):
    with client.websocket_connect("/ws/display") as ws:
        ws.receive_json()
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}


def test_next_up_is_limited_and_shows_estimated_waits(client):
    for i in range(8):
        register(client, "P%d" % i, 3)
    with client.websocket_connect("/ws/display") as ws:
        state = ws.receive_json()["state"]
    next_up = state["next_up"]["medicine"]
    assert [n["token"] for n in next_up] == [1, 2, 3, 4, 5]
    assert next_up[0]["est_wait_mins"] == 0.0
    assert next_up[2]["est_wait_mins"] == 10.0
    assert state["next_up"]["eye"] == []
