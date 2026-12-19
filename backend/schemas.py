"""Request bodies for the API. Responses are plain JSON built by the service."""

from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from engine import STRATEGIES


class TokenRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80, description="Patient name")
    department: str = Field(min_length=1, max_length=40, description="medicine, eye, children...")
    est_consult_mins: Optional[float] = Field(
        default=None, gt=0, le=120, description="Leave empty to use the department average"
    )

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("name must not be blank")
        return value

    @field_validator("department")
    @classmethod
    def department_lowercase(cls, value: str) -> str:
        return value.strip().lower()


class TriageRequest(BaseModel):
    priority: int = Field(ge=1, le=5, description="1 critical ... 5 follow up")
    est_consult_mins: Optional[float] = Field(default=None, gt=0, le=120)


class SimulateRequest(BaseModel):
    strategy: Literal[tuple(STRATEGIES) + ("all",)] = "all"
    num_doctors: int = Field(default=3, ge=1, le=50)
    num_patients: int = Field(default=200, ge=1, le=5000)
    seed: int = 42


class FollowupRequest(BaseModel):
    requests: List[Any] = Field(description="Follow up requests to place")
    free_slots: List[Any] = Field(description="Free slots of the doctor, as [start, end] pairs")
    method: Literal["greedy", "dp"] = "greedy"
