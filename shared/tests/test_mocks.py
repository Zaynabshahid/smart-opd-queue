import random

from engine import make_scheduler as real_make_scheduler
from shared import mocks
from shared.models import Doctor, Patient


def make_patients(n=20):
    rng = random.Random(1)
    return [
        Patient(i, i, "P%d" % i, "medicine", rng.randint(1, 5), rng.uniform(0, 100), 10.0)
        for i in range(n)
    ]


def drain(scheduler):
    out = []
    while scheduler.size():
        out.append(scheduler.next_patient(0).id)
    return out


def test_mock_scheduler_behaves_like_the_real_fcfs():
    real, fake = real_make_scheduler("fcfs"), mocks.make_scheduler("fcfs")
    for p in make_patients():
        real.add(p)
        fake.add(p)
    assert drain(fake) == drain(real)
    assert fake.next_patient(0) is None


def test_mock_simulation_has_all_six_metrics():
    result = mocks.run_simulation("fcfs", 3, 100, 1)
    assert {
        "avg_wait", "max_wait", "critical_wait", "left_unseen", "doctor_utilization", "patients_served"
    } <= set(result)


def test_mock_bottleneck_and_followups_have_the_agreed_shape():
    stages = [
        {"name": "Entry", "capacity": 999},
        {"name": "Lab", "capacity": 10},
        {"name": "Triage", "capacity": 40},
        {"name": "Exit", "capacity": 999},
    ]
    edges = [["Entry", "Triage"], ["Triage", "Lab"], ["Lab", "Exit"]]
    result = mocks.find_bottleneck(stages, edges)
    assert result == {"max_flow": 10, "cut_edges": [["Lab", "Exit"]]}

    bookings = mocks.plan_followups(
        [{"id": 1, "duration": 20}, {"id": 2, "duration": 50}], [[0, 60]], "greedy"
    )
    assert bookings == [{"request_id": 1, "start": 0.0, "end": 20.0}]  # the second no longer fits


def test_mock_doctor_picker_returns_one_of_the_doctors():
    doctors = [Doctor(1, "A", "eye", 1, 0.0), Doctor(2, "B", "eye", 2, 0.0)]
    assert mocks.assign_doctor(make_patients(1)[0], doctors, 0.0) in doctors
