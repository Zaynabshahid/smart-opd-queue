"""Settings, read from environment variables with sensible defaults."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict

from engine import DEFAULT_AGING_MINUTES, STRATEGIES

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Average consult length in minutes, used until the nurse or doctor sets one.
DEFAULT_CONSULT_MINS: Dict[str, float] = {
    "medicine": 10.0,
    "eye": 8.0,
    "children": 8.0,
    "gynaecology": 12.0,
}

# Patients per hour that each shared stage can handle. Used for the hospital
# graph behind GET /bottleneck. Consult rooms are worked out from the doctors.
STAGE_CAPACITY: Dict[str, int] = {
    "entry": 150,
    "parchi": 90,
    "triage": 70,
    "lab": 30,
    "pharmacy": 60,
}


@dataclass(frozen=True)
class Settings:
    db_path: str = str(PROJECT_ROOT / "data" / "opd.sqlite3")
    strategy: str = "priority_aging"
    aging_minutes: float = DEFAULT_AGING_MINUTES
    host: str = "127.0.0.1"
    port: int = 8000
    default_consult_mins: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_CONSULT_MINS))
    stage_capacity: Dict[str, int] = field(default_factory=lambda: dict(STAGE_CAPACITY))
    fallback_consult_mins: float = 10.0
    cors_origin_regex: str = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"

    def __post_init__(self):
        if self.strategy not in STRATEGIES:
            raise ValueError(
                "strategy must be one of %s, got %r" % (", ".join(STRATEGIES), self.strategy)
            )
        if not self.aging_minutes > 0:
            raise ValueError("aging_minutes must be positive")

    @classmethod
    def from_env(cls, **overrides) -> "Settings":
        """OPD_DB, OPD_STRATEGY, OPD_AGING_MINUTES, OPD_HOST and OPD_PORT
        override the defaults. Keyword overrides win over the environment."""
        env = os.environ
        values = {}
        if "OPD_DB" in env:
            values["db_path"] = env["OPD_DB"]
        if "OPD_STRATEGY" in env:
            values["strategy"] = env["OPD_STRATEGY"]
        if "OPD_AGING_MINUTES" in env:
            values["aging_minutes"] = float(env["OPD_AGING_MINUTES"])
        if "OPD_HOST" in env:
            values["host"] = env["OPD_HOST"]
        if "OPD_PORT" in env:
            values["port"] = int(env["OPD_PORT"])
        values.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**values)
