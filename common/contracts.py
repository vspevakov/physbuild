from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints, computed_field

StudentId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
AssignmentId = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[\w-][\w .-]*$"),
]


class Submission(BaseModel, frozen=True):
    submission_id: UUID
    artifact_id: UUID
    student_id: StudentId
    assignment_id: AssignmentId
    filename: str
    created_at: datetime


class AnalysisRequest(BaseModel):
    submission_id: UUID


class BuildReport(BaseModel, frozen=True):
    submission_id: UUID
    assignment_id: AssignmentId
    success: bool
    details: str
    checked_at: datetime

    @computed_field
    @property
    def status(self) -> Literal["passed", "failed"]:
        return "passed" if self.success else "failed"


class SummaryRow(Submission):
    status: Literal["passed", "failed", "not_checked"]
    success: bool | None
    details: str
    checked_at: datetime | None


class AssignmentSummary(BaseModel):
    assignment_id: str
    total: int
    passed: int
    failed: int
    not_checked: int
    reports: list[SummaryRow]
