"""What the language model is allowed to return.

The model only reads the user's message and fills in this structure. It never calculates anything:
schedules and numbers come from the IE Toolkit API, which is tested separately.
"""
from enum import Enum

from pydantic import BaseModel, Field


class ProblemType(str, Enum):
    SINGLE_MACHINE = "single_machine"   # every job uses the same one machine/resource
    FLOW_SHOP = "flow_shop"             # every job goes through machine 1, then 2, ... in the same order
    OUT_OF_SCOPE = "out_of_scope"       # not a job sequencing problem


class Objective(str, Enum):
    MEAN_FLOW_TIME = "mean_flow_time"         # finish jobs fast on average / least waiting
    MAX_LATENESS = "max_lateness"             # the latest job should be as little late as possible
    LATE_JOBS = "late_jobs"                   # as few late jobs as possible
    WEIGHTED_FLOW_TIME = "weighted_flow_time" # important jobs first, by weight/priority
    MAKESPAN = "makespan"                     # finish all jobs as early as possible
    UNKNOWN = "unknown"                       # the user didn't say what they want


class Language(str, Enum):
    TR = "tr"
    EN = "en"


class JobIn(BaseModel):
    id: str = Field(description="Job name exactly as the user wrote it, e.g. 'A' or 'Sipariş 3'. Invent J1, J2... only if the user gave none.")
    processing_time: float | None = Field(None, description="Single machine only: time the job needs. Null if not given.")
    due_date: float | None = Field(None, description="When the job is due, in the same unit as the times. Null if not given.")
    weight: float | None = Field(None, description="Priority or importance weight, only if the user gave one. Null otherwise.")
    machine_times: list[float] | None = Field(None, description="Flow shop only: time on machine 1, 2, ... in order. Null if not given.")


class Extraction(BaseModel):
    language: Language = Field(description="Language of the user's latest message.")
    problem_type: ProblemType
    objective: Objective = Field(description="What the user wants to optimize. 'unknown' if they didn't say.")
    jobs: list[JobIn] = Field(default_factory=list)
    time_unit: str | None = Field(None, description="Unit of the times as written by the user, e.g. 'gün', 'hours'. Null if none.")
    notes: str | None = Field(None, description="Anything important that doesn't fit the fields above. Never put calculations here.")
