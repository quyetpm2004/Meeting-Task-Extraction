import json
from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class Priority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


def check_iso_date(value: str | None) -> str | None:
    if value is None:
        return None
    if len(value) != 10:
        raise ValueError("Ngày phải có dạng YYYY-MM-DD")
    date.fromisoformat(value)
    return value


class TaskOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=200)
    description: str | None = Field(max_length=20000)
    task_type: str | None
    priority: Priority
    assignee: str | None
    reviewers: list[str] = Field(default_factory=list)
    start_date: str | None
    due_date: str | None
    estimated_minutes: int | None = Field(ge=0, le=1_000_000)
    evidence: str

    @field_validator("start_date", "due_date")
    @classmethod
    def validate_dates(cls, value: str | None) -> str | None:
        return check_iso_date(value)


class ExtractionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tasks: list[TaskOut]


class Member(BaseModel):
    name: str
    role: str


class Sample(BaseModel):
    id: str
    domain: str
    genre: str
    length_bucket: Literal["short", "medium", "long"]
    hard_cases: list[str] = Field(default_factory=list)
    meeting_date: str
    members: list[Member]
    task_types: list[str] | None
    transcript: str
    output: ExtractionOut
    due_phrases: dict[str, str] = Field(default_factory=dict)

    @field_validator("meeting_date")
    @classmethod
    def validate_meeting_date(cls, value: str) -> str:
        return check_iso_date(value)


def is_iso_date(value: str) -> bool:
    try:
        check_iso_date(value)
    except ValueError:
        return False
    return True


def clear_invalid_dates(payload: object) -> None:
    tasks = payload.get("tasks") if isinstance(payload, dict) else None
    for task in tasks if isinstance(tasks, list) else []:
        if not isinstance(task, dict):
            continue
        for field in ("start_date", "due_date"):
            value = task.get(field)
            if isinstance(value, str) and not is_iso_date(value):
                task[field] = None


def parse_output(text: str) -> ExtractionOut:
    try:
        payload = json.loads(text)
        clear_invalid_dates(payload)
        return ExtractionOut.model_validate_json(json.dumps(payload))
    except (ValidationError, json.JSONDecodeError) as error:
        raise ValueError(str(error)) from error
