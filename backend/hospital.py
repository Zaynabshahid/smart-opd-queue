"""The hospital as a graph of stages, for the bottleneck finder.

A patient walks Entry, Parchi, Triage, one consult room, then Lab and or
Pharmacy, then Exit. Every stage has a throughput in patients per hour, and
the stage with the smallest usable throughput limits the whole OPD.

    stages  [{"name": str, "capacity": int}, ...]
    edges   [[from_name, to_name], ...]

Consult rooms are built from the real doctors: a room handles
60 / average consult minutes patients per hour.
"""

from typing import Dict, List, Optional, Tuple

from backend.config import Settings

# Stand in for "no limit" on the entry and exit points.
UNLIMITED = 10_000

SHARED_STAGES = ("parchi", "triage", "lab", "pharmacy")


def room_name(room: int) -> str:
    return "Room %d" % room


def build_hospital_graph(
    doctors: List[dict], settings: Settings, overrides: Optional[Dict[str, int]] = None
) -> Tuple[List[dict], List[List[str]]]:
    """Return (stages, edges). overrides can replace the capacity of the
    shared stages by name, for example {"lab": 20}, to try out a change."""
    cap = dict(settings.stage_capacity)
    cap.update(overrides or {})

    stages = [{"name": "Entry", "capacity": UNLIMITED}]
    stages += [{"name": name.capitalize(), "capacity": cap[name]} for name in ("parchi", "triage")]

    rooms = []
    for doctor in doctors:
        mins = settings.default_consult_mins.get(doctor["department"], settings.fallback_consult_mins)
        rooms.append({"name": room_name(doctor["room"]), "capacity": max(1, int(60 // mins))})
    stages += rooms
    stages += [{"name": name.capitalize(), "capacity": cap[name]} for name in ("lab", "pharmacy")]
    stages.append({"name": "Exit", "capacity": UNLIMITED})

    edges = [["Entry", "Parchi"], ["Parchi", "Triage"]]
    for room in rooms:
        edges += [
            ["Triage", room["name"]],
            [room["name"], "Lab"],
            [room["name"], "Pharmacy"],
            [room["name"], "Exit"],
        ]
    edges += [["Lab", "Pharmacy"], ["Lab", "Exit"], ["Pharmacy", "Exit"]]
    return stages, edges
