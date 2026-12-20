import pytest

from planning import find_bottleneck
from planning.examples import hospital_graph


def chain(*caps):
    names = ["Entry"] + ["S%d" % i for i in range(len(caps))] + ["Exit"]
    stages = [{"name": "Entry", "capacity": None}]
    stages += [{"name": "S%d" % i, "capacity": c} for i, c in enumerate(caps)]
    stages.append({"name": "Exit", "capacity": None})
    edges = [[a, b] for a, b in zip(names, names[1:])]
    return stages, edges


def test_default_hospital_is_limited_by_the_consult_rooms():
    stages, edges = hospital_graph()
    result = find_bottleneck(stages, edges)
    assert result["max_flow"] == 6 + 6 + 7 + 7 + 5
    assert result["bottleneck"] == ["Room 1", "Room 2", "Room 3", "Room 4", "Room 5"]
    assert sum(item["capacity"] for item in result["cut"]) == result["max_flow"]


def test_faster_rooms_move_the_bottleneck_to_triage():
    stages, edges = hospital_graph(**{"Room %d" % r: 30 for r in range(1, 6)})
    result = find_bottleneck(stages, edges)
    assert result["max_flow"] == 70
    assert result["bottleneck"] == ["Triage"]
    # the corridors that leave the bottleneck are reported as cut edges
    assert ["Triage", "Room 1"] in result["cut_edges"]


def test_slow_parchi_counter_is_found():
    stages, edges = hospital_graph(Parchi=12)
    result = find_bottleneck(stages, edges)
    assert result["max_flow"] == 12
    assert result["bottleneck"] == ["Parchi"]
    assert result["cut_edges"] == [["Parchi", "Triage"]]


def test_lab_is_not_a_bottleneck_because_patients_can_skip_it():
    stages, edges = hospital_graph(Lab=1)
    assert find_bottleneck(stages, edges)["max_flow"] == 31


def test_chain_is_limited_by_its_narrowest_stage():
    stages, edges = chain(40, 15, 25)
    result = find_bottleneck(stages, edges)
    assert result["max_flow"] == 15 and result["bottleneck"] == ["S1"]
    assert result["source_side"] == ["Entry", "S0", "S1"]


def test_a_mixed_cut_of_stages_and_corridors():
    stages = [
        {"name": "Entry"}, {"name": "A", "capacity": 4}, {"name": "B", "capacity": 50}, {"name": "Exit"},
    ]
    edges = [["Entry", "A"], ["Entry", "B"], ["A", "Exit"], ["B", "Exit", 6]]
    result = find_bottleneck(stages, edges)
    assert result["max_flow"] == 10
    kinds = sorted((c["kind"], c.get("name") or c["from"]) for c in result["cut"])
    assert kinds == [("edge", "B"), ("stage", "A")]


def test_flows_respect_every_capacity_and_add_up():
    stages, edges = hospital_graph(Triage=20)
    result = find_bottleneck(stages, edges)
    caps = {s["name"]: s["capacity"] for s in stages}
    for name, flow in result["stage_flow"].items():
        assert 0 <= flow <= caps[name]
    into_exit = sum(f["flow"] for f in result["flows"] if f["to"] == "Exit")
    assert into_exit == result["max_flow"] == 20


def test_answer_does_not_depend_on_edge_order():
    stages, edges = hospital_graph()
    a = find_bottleneck(stages, edges)
    b = find_bottleneck(list(reversed(stages)), list(reversed(edges)))
    assert a["max_flow"] == b["max_flow"]
    assert sorted(a["bottleneck"]) == sorted(b["bottleneck"])


def test_works_with_the_backend_graph():
    from backend.config import Settings
    from backend.database import DEFAULT_DOCTORS
    from backend.hospital import build_hospital_graph

    doctors = [{"department": d, "room": r} for _, d, r in DEFAULT_DOCTORS]
    stages, edges = build_hospital_graph(doctors, Settings(db_path=":memory:"), {"triage": 10})
    result = find_bottleneck(stages, edges)
    assert result["max_flow"] == 10 and result["bottleneck"] == ["Triage"]


@pytest.mark.parametrize(
    "stages, edges",
    [
        ([], []),
        ([{"name": "A"}, {"name": "A"}], []),
        ([{"name": "Entry"}, {"name": "Exit"}], [["Entry", "Nowhere"]]),
        ([{"name": "Entry", "capacity": -3}, {"name": "Exit"}], [["Entry", "Exit"]]),
        ([{"name": "Entry"}, {"name": "Exit"}], [["Entry"]]),
    ],
)
def test_bad_graphs_raise_value_error(stages, edges):
    with pytest.raises(ValueError):
        find_bottleneck(stages, edges)
