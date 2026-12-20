"""Example inputs used by the demo, the tests and the report.

hospital_graph() builds the same graph as backend/hospital.py does for the
default five doctors, without importing the backend, so planning/ still
depends on nothing but itself.
"""

UNLIMITED = 10_000

# room, department, patients per hour (60 / average consult minutes)
ROOMS = [(1, "medicine", 6), (2, "medicine", 6), (3, "eye", 7), (4, "children", 7), (5, "gynaecology", 5)]

SHARED = {"Parchi": 90, "Triage": 70, "Lab": 30, "Pharmacy": 60}


def hospital_graph(**capacity):
    """(stages, edges) for the default OPD. Keyword arguments change a
    stage's capacity, for example hospital_graph(Lab=10)."""
    caps = dict(SHARED)
    caps.update({"Room %d" % room: per_hour for room, _, per_hour in ROOMS})
    caps.update(capacity)
    rooms = ["Room %d" % room for room, _, _ in ROOMS]
    names = ["Parchi", "Triage"] + rooms + ["Lab", "Pharmacy"]
    stages = [{"name": "Entry", "capacity": UNLIMITED}]
    stages += [{"name": n, "capacity": caps[n]} for n in names]
    stages.append({"name": "Exit", "capacity": UNLIMITED})
    edges = [["Entry", "Parchi"], ["Parchi", "Triage"]]
    for room in rooms:
        edges += [["Triage", room], [room, "Lab"], [room, "Pharmacy"], [room, "Exit"]]
    edges += [["Lab", "Pharmacy"], ["Lab", "Exit"], ["Pharmacy", "Exit"]]
    return stages, edges


# A morning where activity selection and weighted interval scheduling
# disagree. Times are minutes since midnight (540 = 09:00). weight is how
# important the follow up is, for example 5 for an abnormal report.
FREE_SLOTS = [[540, 660], [840, 900]]

FOLLOWUP_REQUESTS = [
    {"id": "A", "name": "Rukhsana", "start": 540, "end": 600, "weight": 5},
    {"id": "B", "name": "Tariq", "start": 540, "end": 560, "weight": 1},
    {"id": "C", "name": "Fatima", "start": 560, "end": 580, "weight": 1},
    {"id": "D", "name": "Usman", "start": 580, "end": 600, "weight": 1},
    {"id": "E", "name": "Zara", "start": 600, "end": 630, "weight": 2},
    {"id": "F", "name": "Kamran", "start": 615, "end": 660, "weight": 4},
    {"id": "G", "name": "Saima", "start": 630, "end": 660, "weight": 1},
    {"id": "H", "name": "Naveed", "duration": 15, "weight": 2},
    {"id": "I", "name": "Amna", "start": 840, "end": 860, "weight": 3},
    {"id": "J", "name": "Asad", "start": 845, "end": 900, "weight": 2},
    {"id": "K", "name": "Mehwish", "start": 700, "end": 720, "weight": 3},
]
