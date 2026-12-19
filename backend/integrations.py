"""Connects the backend to the modules owned by the other members.

    simulator.run_simulation   simulator/   (Member 2)
    planning.find_bottleneck   planning/    (Member 3)
    planning.plan_followups    planning/    (Member 3)

When one of those modules is present it is used. While it is missing, the
matching stand in from shared/mocks.py answers instead, so the API always
works. GET /health reports which one is in use for each function.
"""

import importlib
from dataclasses import dataclass, field
from typing import Callable, Dict

from shared import mocks

REAL_MODULES = {
    "run_simulation": "simulator",
    "find_bottleneck": "planning",
    "plan_followups": "planning",
}


@dataclass
class Integrations:
    run_simulation: Callable
    find_bottleneck: Callable
    plan_followups: Callable
    sources: Dict[str, str] = field(default_factory=dict)


def _resolve(function: str, module: str):
    """Return (callable, "real" or "mock") for one function."""
    try:
        loaded = importlib.import_module(module)
    except ModuleNotFoundError as err:
        # Only a missing module means "not merged yet". A missing dependency
        # inside a module that exists is a real bug and must be seen.
        if err.name != module:
            raise
        return getattr(mocks, function), "mock"
    real = getattr(loaded, function, None)
    if real is None:
        return getattr(mocks, function), "mock"
    return real, "real"


def load_integrations() -> Integrations:
    resolved = {name: _resolve(name, module) for name, module in REAL_MODULES.items()}
    return Integrations(
        run_simulation=resolved["run_simulation"][0],
        find_bottleneck=resolved["find_bottleneck"][0],
        plan_followups=resolved["plan_followups"][0],
        sources={name: source for name, (_, source) in resolved.items()},
    )
